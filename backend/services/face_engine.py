import base64
import hashlib
import math
import os
from pathlib import Path
from typing import Any, Callable, Optional

import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps

from backend.services.model_manager import ensure_models

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tiff", ".tif"}
VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".wmv", ".webm", ".m4v", ".flv"}

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
THUMBS_DIR = DATA_DIR / "thumbs"

# Toa do chuan 5 diem landmark cua InsightFace ArcFace 112x112
ARCFACE_DST = np.array(
    [
        [38.2946, 51.6963],  # mat phai nguoi (ben trai anh)
        [73.5318, 51.5014],  # mat trai nguoi (ben phai anh)
        [56.0252, 71.7366],  # dau mui
        [41.5493, 92.3655],  # khoe mieng phai (ben trai anh)
        [70.7299, 92.2041],  # khoe mieng trai (ben phai anh)
    ],
    dtype=np.float32,
)


def _file_hash(path: str) -> str:
    stat = os.stat(path)
    raw = f"{path}|{stat.st_size}|{stat.st_mtime_ns}".encode("utf-8", errors="ignore")
    return hashlib.sha1(raw).hexdigest()[:16]


def _encode_jpg_b64(bgr_img: np.ndarray, max_size: int = 160) -> str:
    h, w = bgr_img.shape[:2]
    if h == 0 or w == 0:
        return ""
    scale = min(max_size / max(h, w), 1.0)
    if scale < 1.0:
        bgr_img = cv2.resize(bgr_img, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", bgr_img, [int(cv2.IMWRITE_JPEG_QUALITY), 82])
    if not ok:
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


def _crop_face_avatar(bgr_img: np.ndarray, face_row: np.ndarray) -> str:
    h, w = bgr_img.shape[:2]
    x, y, fw, fh = [int(v) for v in face_row[:4]]
    pad = int(max(fw, fh) * 0.25)
    x1 = max(0, x - pad)
    y1 = max(0, y - pad)
    x2 = min(w, x + fw + pad)
    y2 = min(h, y + fh + pad)
    crop = bgr_img[y1:y2, x1:x2]
    if crop.size == 0:
        return ""
    return _encode_jpg_b64(crop, max_size=140)


def _load_image_bgr(path: str) -> Optional[np.ndarray]:
    # Dung Pillow + exif_transpose de ho tro duong dan tieng Viet tren Windows va tu xoay anh dien thoai
    try:
        with Image.open(path) as img:
            img = ImageOps.exif_transpose(img)
            if img.mode != "RGB":
                img = img.convert("RGB")
            rgb = np.array(img)
            return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    except Exception:
        try:
            data = np.fromfile(path, dtype=np.uint8)
            return cv2.imdecode(data, cv2.IMREAD_COLOR)
        except Exception:
            return None


def _resize_for_detection(bgr_img: np.ndarray, max_side: int = 1280) -> np.ndarray:
    h, w = bgr_img.shape[:2]
    longest = max(h, w)
    if longest <= max_side:
        return bgr_img
    scale = max_side / float(longest)
    return cv2.resize(bgr_img, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)


def _laplacian_sharpness(bgr_img: np.ndarray, face_row: np.ndarray) -> float:
    h, w = bgr_img.shape[:2]
    x, y, fw, fh = [int(v) for v in face_row[:4]]
    x1, y1 = max(0, x), max(0, y)
    x2, y2 = min(w, x + fw), min(h, y + fh)
    crop = bgr_img[y1:y2, x1:x2]
    if crop.size == 0:
        return 0.0
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, (96, 96), interpolation=cv2.INTER_AREA)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def _make_session(path: Path) -> ort.InferenceSession:
    avail = ort.get_available_providers()
    opts = ort.SessionOptions()
    provs = ["CPUExecutionProvider"]
    if "DmlExecutionProvider" in avail:
        opts.enable_mem_pattern = False
        opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        provs = ["DmlExecutionProvider", "CPUExecutionProvider"]
    try:
        return ort.InferenceSession(str(path), sess_options=opts, providers=provs)
    except Exception:
        return ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])


class SCRFD:
    def __init__(self, session: ort.InferenceSession):
        self.s = session
        self.inp = session.get_inputs()[0].name
        self.size = 640

    def detect(self, bgr: np.ndarray, thresh: float = 0.5, nms: float = 0.4) -> np.ndarray:
        h0, w0 = bgr.shape[:2]
        scale = self.size / max(h0, w0)
        nh, nw = int(round(h0 * scale)), int(round(w0 * scale))
        canvas = np.zeros((self.size, self.size, 3), np.uint8)
        canvas[:nh, :nw] = cv2.resize(bgr, (nw, nh))
        blob = cv2.dnn.blobFromImage(canvas, 1 / 128.0, (self.size, self.size), (127.5, 127.5, 127.5), swapRB=True)
        raw_outs = self.s.run(None, {self.inp: blob})
        outs = [np.squeeze(o, 0) if o.ndim == 3 else o for o in raw_outs]

        # Gom theo so anchor (N) va so kenh (1/4/10) -> khong phu thuoc thu tu output
        by_n: dict[int, dict[int, np.ndarray]] = {}
        for o in outs:
            by_n.setdefault(o.shape[0], {})[o.shape[1]] = o

        boxes, kpss, scores = [], [], []
        for stride in (8, 16, 32):
            fh = fw = self.size // stride
            n = fh * fw * 2
            if n not in by_n or 1 not in by_n[n] or 4 not in by_n[n] or 10 not in by_n[n]:
                shapes = [tuple(o.shape) for o in raw_outs]
                raise KeyError(f"SCRFD output shape unexpected for stride={stride}, n={n}, shapes={shapes}")
            g = by_n[n]
            sc = g[1][:, 0]
            bb = g[4] * stride
            kp = g[10] * stride
            ys, xs = np.mgrid[:fh, :fw]
            centers = np.stack([xs, ys], -1).reshape(-1, 2).astype(np.float32) * stride
            centers = np.repeat(centers, 2, axis=0)
            keep = np.where(sc >= thresh)[0]
            if not len(keep):
                continue
            c = centers[keep]
            b = bb[keep]
            boxes.append(np.stack([c[:, 0] - b[:, 0], c[:, 1] - b[:, 1], c[:, 0] + b[:, 2], c[:, 1] + b[:, 3]], -1))
            k = kp[keep].reshape(-1, 5, 2) + c[:, None, :]
            kpss.append(k.reshape(-1, 10))
            scores.append(sc[keep])

        if not boxes:
            return np.empty((0, 15), np.float32)

        boxes_arr = np.concatenate(boxes) / scale
        kpss_arr = np.concatenate(kpss) / scale
        scores_arr = np.concatenate(scores)
        xywh = np.stack([boxes_arr[:, 0], boxes_arr[:, 1], boxes_arr[:, 2] - boxes_arr[:, 0], boxes_arr[:, 3] - boxes_arr[:, 1]], -1)
        idx = cv2.dnn.NMSBoxes(xywh.tolist(), scores_arr.tolist(), thresh, nms)
        idx_arr = np.array(idx).flatten() if len(idx) else np.empty((0,), dtype=int)
        if len(idx_arr) == 0:
            return np.empty((0, 15), np.float32)
        return np.array([np.concatenate([xywh[i], kpss_arr[i], [scores_arr[i]]]) for i in idx_arr], np.float32)


def _umeyama(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    n = src.shape[0]
    mu_s = src.mean(0)
    mu_d = dst.mean(0)
    sc = src - mu_s
    dc = dst - mu_d
    A = dc.T @ sc / n
    d = np.ones(2, dtype=np.float64)
    if np.linalg.det(A) < 0:
        d[1] = -1
    U, S, Vt = np.linalg.svd(A)
    R = U @ np.diag(d) @ Vt
    var = sc.var(0).sum()
    s = (S * d).sum() / max(float(var), 1e-8)
    M = np.zeros((2, 3), np.float32)
    M[:, :2] = s * R
    M[:, 2] = mu_d - s * R @ mu_s
    return M


def _yaw_ratio(face_row: np.ndarray) -> float:
    re_x, nose_x, le_x = float(face_row[4]), float(face_row[8]), float(face_row[6])
    d_re = abs(nose_x - re_x)
    d_le = abs(le_x - nose_x)
    return min(d_re, d_le) / max(d_re, d_le, 1.0)


def _filter_significant_faces(faces: np.ndarray, min_confidence: float) -> list[np.ndarray]:
    if len(faces) == 0:
        return []
    # Loc nguong confidence va kich thuoc toi thieu 32px
    cands = [f for f in faces if float(f[14]) >= min_confidence and f[2] >= 32 and f[3] >= 32]
    if not cands:
        return []
    max_area = max(float(f[2] * f[3]) for f in cands)
    sig = []
    for f in cands:
        area = float(f[2] * f[3])
        if area < 0.15 * max_area:
            continue
        if _yaw_ratio(f) < 0.10:
            continue
        sig.append(f)
    sig.sort(key=lambda f: float(f[2] * f[3]), reverse=True)
    return sig


def _face_quality(bgr_img: np.ndarray, face_row: np.ndarray) -> float:
    score = float(face_row[14])
    area = float(max(face_row[2], 1.0) * max(face_row[3], 1.0))
    sharp = _laplacian_sharpness(bgr_img, face_row)
    yr = _yaw_ratio(face_row)
    return score * math.sqrt(area) * (0.5 + 0.5 * min(sharp, 150.0) / 150.0) * (0.5 + 0.5 * yr)


def save_thumbnail(path: str, media_type: str, bgr_frame: Optional[np.ndarray] = None) -> str:
    THUMBS_DIR.mkdir(parents=True, exist_ok=True)
    fid = _file_hash(path)
    out_path = THUMBS_DIR / f"{fid}.jpg"
    if out_path.exists():
        return fid

    img = bgr_frame
    if img is None:
        if media_type == "image":
            img = _load_image_bgr(path)
        else:
            cap = cv2.VideoCapture(path)
            if cap.isOpened():
                total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
                if total > 10:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, min(total // 4, 30))
                ok, frame = cap.read()
                if ok:
                    img = frame
                cap.release()
    if img is None:
        return ""

    h, w = img.shape[:2]
    scale = min(360 / max(h, w, 1), 1.0)
    if scale < 1.0:
        img = cv2.resize(img, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
    if ok:
        buf.tofile(str(out_path))
        return fid
    return ""


def _average_linkage(sim_matrix: np.ndarray, threshold: float) -> list[list[int]]:
    n = sim_matrix.shape[0]
    if n == 0:
        return []
    if n == 1:
        return [[0]]

    sum_sim = sim_matrix.astype(np.float64).copy()
    np.fill_diagonal(sum_sim, 0.0)
    size = np.ones(n, dtype=np.float64)
    active = np.ones(n, dtype=bool)
    members: list[list[int]] = [[i] for i in range(n)]

    while True:
        denom = size[:, None] * size[None, :]
        avg_sim = np.where(denom > 0, sum_sim / np.maximum(denom, 1.0), -np.inf)
        np.fill_diagonal(avg_sim, -np.inf)
        avg_sim[~active, :] = -np.inf
        avg_sim[:, ~active] = -np.inf

        flat_idx = int(np.argmax(avg_sim))
        a, b = divmod(flat_idx, n)
        best_sim = float(avg_sim[a, b])
        if best_sim < threshold or a == b or not active[a] or not active[b]:
            break

        members[a].extend(members[b])
        members[b] = []
        active[b] = False

        sum_sim[a, :] = sum_sim[a, :] + sum_sim[b, :]
        sum_sim[:, a] = sum_sim[a, :]
        sum_sim[a, a] = 0.0
        size[a] = size[a] + size[b]

    return [members[i] for i in range(n) if active[i] and members[i]]


class FaceEngine:
    def __init__(self):
        self._detector: Optional[SCRFD] = None
        self._arcface_session: Optional[ort.InferenceSession] = None
        self._arcface_input_name: str = ""
        self.provider: str = "CPUExecutionProvider"
        self._batch_supported: bool = True
        self._loaded = False

    def load(self, progress_cb: Optional[Callable[[str], None]] = None):
        if self._loaded:
            return
        paths = ensure_models(progress_cb=progress_cb)
        scrfd_sess = _make_session(paths["scrfd"])
        self._detector = SCRFD(scrfd_sess)

        self._arcface_session = _make_session(paths["arcface"])
        self._arcface_input_name = self._arcface_session.get_inputs()[0].name
        provs = self._arcface_session.get_providers()
        self.provider = provs[0] if provs else "CPUExecutionProvider"
        self._loaded = True

    def _extract_embedding(self, bgr_img: np.ndarray, face_row: np.ndarray) -> Optional[np.ndarray]:
        kps = face_row[4:14].reshape(5, 2).astype(np.float32)
        M = _umeyama(kps, ARCFACE_DST)
        aligned = cv2.warpAffine(bgr_img, M, (112, 112), flags=cv2.INTER_LINEAR, borderValue=0)
        flipped = cv2.flip(aligned, 1)

        def _prep(img: np.ndarray) -> np.ndarray:
            rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB).astype(np.float32)
            rgb = (rgb - 127.5) / 127.5
            return np.transpose(rgb, (2, 0, 1))

        batch = np.stack([_prep(aligned), _prep(flipped)], axis=0)
        if self._batch_supported:
            try:
                outs = self._arcface_session.run(None, {self._arcface_input_name: batch})[0]
                vec = (outs[0] + outs[1]).flatten().astype(np.float32)
            except Exception:
                self._batch_supported = False
                out1 = self._arcface_session.run(None, {self._arcface_input_name: batch[:1]})[0]
                out2 = self._arcface_session.run(None, {self._arcface_input_name: batch[1:]})[0]
                vec = (out1[0] + out2[0]).flatten().astype(np.float32)
        else:
            out1 = self._arcface_session.run(None, {self._arcface_input_name: batch[:1]})[0]
            out2 = self._arcface_session.run(None, {self._arcface_input_name: batch[1:]})[0]
            vec = (out1[0] + out2[0]).flatten().astype(np.float32)

        norm = float(np.linalg.norm(vec))
        if norm <= 1e-6:
            return None
        return vec / norm

    def analyze_image(self, path: str, min_confidence: float = 0.5) -> dict[str, Any]:
        bgr = _load_image_bgr(path)
        if bgr is None:
            return {
                "status": "dont_sure",
                "reason": "Khong the doc file anh (file hong hoac dinh dang la)",
                "embedding": None,
                "frame_embeddings": None,
                "confidence": 0.0,
                "face_count": 0,
                "avatar": "",
                "thumb_id": "",
            }

        thumb_id = save_thumbnail(path, "image", bgr)
        resized = _resize_for_detection(bgr, max_side=1280)
        faces = self._detector.detect(resized, thresh=min_confidence)
        sig_faces = _filter_significant_faces(faces, min_confidence)

        if len(sig_faces) == 0:
            return {
                "status": "dont_sure",
                "reason": "Khong tim thay khuon mat",
                "embedding": None,
                "frame_embeddings": None,
                "confidence": 0.0,
                "face_count": 0,
                "avatar": "",
                "thumb_id": thumb_id,
            }

        if len(sig_faces) >= 2:
            a0 = float(sig_faces[0][2] * sig_faces[0][3])
            a1 = float(sig_faces[1][2] * sig_faces[1][3])
            if a1 >= 0.40 * a0:
                return {
                    "status": "dont_sure",
                    "reason": f"Anh co nhieu nguoi ({len(sig_faces)} khuon mat)",
                    "embedding": None,
                    "frame_embeddings": None,
                    "confidence": float(max(f[14] for f in sig_faces)),
                    "face_count": len(sig_faces),
                    "avatar": "",
                    "thumb_id": thumb_id,
                }

        face = sig_faces[0]
        conf = float(face[14])
        emb = self._extract_embedding(resized, face)
        if emb is None:
            return {
                "status": "dont_sure",
                "reason": "Khong the trich xuat dac trung khuon mat",
                "embedding": None,
                "frame_embeddings": None,
                "confidence": conf,
                "face_count": 1,
                "avatar": _crop_face_avatar(resized, face),
                "thumb_id": thumb_id,
            }

        avatar = _crop_face_avatar(resized, face)
        return {
            "status": "ok",
            "reason": "",
            "embedding": emb,
            "frame_embeddings": emb[None, :].astype(np.float32),
            "confidence": conf,
            "face_count": 1,
            "avatar": avatar,
            "thumb_id": thumb_id,
        }

    def analyze_video(
        self,
        path: str,
        min_confidence: float = 0.5,
        max_samples: int = 24,
    ) -> dict[str, Any]:
        cap = cv2.VideoCapture(path)
        if not cap.isOpened():
            return {
                "status": "dont_sure",
                "reason": "Khong the mo file video",
                "embedding": None,
                "frame_embeddings": None,
                "confidence": 0.0,
                "face_count": 0,
                "avatar": "",
                "thumb_id": "",
            }

        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        # Luu tung phat hien: (frame_idx, emb, quality, area, face_row)
        detections: list[tuple[int, np.ndarray, float, float, np.ndarray]] = []
        best_frame = None
        best_frame_q = -1.0
        fallback_frame = None

        if total_frames <= 0:
            # Doc tuan tu, lay moi 10 frame trong 240 frame dau
            f_idx = 0
            while f_idx < 240:
                ok, frame = cap.read()
                if not ok or frame is None:
                    break
                if fallback_frame is None:
                    fallback_frame = frame
                if f_idx % 10 == 0:
                    resized = _resize_for_detection(frame, max_side=1280)
                    faces = self._detector.detect(resized, thresh=min_confidence)
                    sig_faces = _filter_significant_faces(faces, min_confidence)[:3]
                    for face in sig_faces:
                        emb = self._extract_embedding(resized, face)
                        if emb is None:
                            continue
                        q = _face_quality(resized, face)
                        area = float(face[2] * face[3])
                        detections.append((f_idx, emb, q, area, face))
                        if q > best_frame_q:
                            best_frame_q = q
                            best_frame = resized
                f_idx += 1
        else:
            start_f = int(total_frames * 0.03) if total_frames > 20 else 0
            end_f = int(total_frames * 0.97) if total_frames > 20 else max(0, total_frames - 1)
            step_count = min(max_samples, total_frames)
            indices = sorted(set(np.linspace(start_f, max(start_f, end_f), num=step_count, dtype=int).tolist()))
            for f_idx in indices:
                cap.set(cv2.CAP_PROP_POS_FRAMES, f_idx)
                ok, frame = cap.read()
                if not ok or frame is None:
                    continue
                if fallback_frame is None:
                    fallback_frame = frame
                resized = _resize_for_detection(frame, max_side=1280)
                faces = self._detector.detect(resized, thresh=min_confidence)
                sig_faces = _filter_significant_faces(faces, min_confidence)[:3]
                for face in sig_faces:
                    emb = self._extract_embedding(resized, face)
                    if emb is None:
                        continue
                    q = _face_quality(resized, face)
                    area = float(face[2] * face[3])
                    detections.append((f_idx, emb, q, area, face))
                    if q > best_frame_q:
                        best_frame_q = q
                        best_frame = resized

        cap.release()

        if len(detections) == 0:
            thumb_id = save_thumbnail(path, "video", fallback_frame)
            return {
                "status": "dont_sure",
                "reason": "Khong tim thay khuon mat trong video",
                "embedding": None,
                "frame_embeddings": None,
                "confidence": 0.0,
                "face_count": 0,
                "avatar": "",
                "thumb_id": thumb_id,
            }

        # Gom cac phat hien trong cung 1 video bang average-linkage nguong 0.35
        embs = np.stack([d[1] for d in detections], axis=0).astype(np.float32)
        sim_mat = embs @ embs.T
        clusters = _average_linkage(sim_mat, threshold=0.35)

        def _cluster_rank(cl: list[int]) -> tuple[int, float]:
            unique_frames = len({detections[i][0] for i in cl})
            total_q = sum(detections[i][2] for i in cl)
            return (unique_frames, total_q)

        clusters.sort(key=_cluster_rank, reverse=True)
        main_cl = clusters[0]
        total_face_frames = len({d[0] for d in detections})
        main_median_area = float(np.median([detections[i][3] for i in main_cl]))

        # Kiem tra xem co nguoi thu 2 that su hay khong
        multi_person = False
        for other in clusters[1:]:
            other_frames = len({detections[i][0] for i in other})
            other_median_area = float(np.median([detections[i][3] for i in other]))
            if (
                other_frames >= 3
                and other_frames >= 0.25 * total_face_frames
                and other_median_area >= 0.50 * main_median_area
            ):
                multi_person = True
                break

        # Chon avatar va poster tu mat tot nhat cua cum chinh
        main_sorted = sorted(main_cl, key=lambda i: detections[i][2], reverse=True)
        best_det = detections[main_sorted[0]]
        poster_src = best_frame if best_frame is not None else fallback_frame
        thumb_id = save_thumbnail(path, "video", poster_src)
        best_avatar = _crop_face_avatar(best_frame, best_det[4]) if best_frame is not None else ""

        if multi_person:
            return {
                "status": "dont_sure",
                "reason": "Video co nhieu nguoi (2+ danh tinh)",
                "embedding": None,
                "frame_embeddings": None,
                "confidence": float(best_det[4][14]),
                "face_count": len(clusters),
                "avatar": best_avatar,
                "thumb_id": thumb_id,
            }

        top_indices = main_sorted[:8]
        frame_embs = np.stack([detections[i][1] for i in top_indices], axis=0).astype(np.float32)
        mean_emb = np.mean(frame_embs, axis=0)
        norm = float(np.linalg.norm(mean_emb))
        if norm > 1e-6:
            mean_emb = (mean_emb / norm).astype(np.float32)

        return {
            "status": "ok",
            "reason": "",
            "embedding": mean_emb,
            "frame_embeddings": frame_embs,
            "confidence": float(best_det[4][14]),
            "face_count": 1,
            "avatar": best_avatar,
            "thumb_id": thumb_id,
        }


def discover_media_files(source_dir: str) -> list[dict[str, Any]]:
    root = Path(source_dir)
    if not root.exists() or not root.is_dir():
        raise ValueError(f"Thu muc khong ton tai: {source_dir}")

    files: list[dict[str, Any]] = []
    for dirpath, _, filenames in os.walk(root):
        for fname in sorted(filenames):
            ext = Path(fname).suffix.lower()
            if ext in IMAGE_EXTS:
                mtype = "image"
            elif ext in VIDEO_EXTS:
                mtype = "video"
            else:
                continue
            full_path = os.path.join(dirpath, fname)
            try:
                size = os.path.getsize(full_path)
            except OSError:
                size = 0
            files.append(
                {
                    "id": _file_hash(full_path),
                    "path": full_path,
                    "name": fname,
                    "rel_path": os.path.relpath(full_path, root),
                    "media_type": mtype,
                    "size_bytes": size,
                }
            )
    return files


def _compute_item_sim_matrix(valid_items: list[dict[str, Any]]) -> np.ndarray:
    n = len(valid_items)
    if n == 0:
        return np.empty((0, 0), dtype=np.float32)

    protos = np.stack([np.asarray(it["embedding"], dtype=np.float32) for it in valid_items], axis=0)
    proto_sim = protos @ protos.T

    # Ghep tat ca frame_embeddings thanh 1 ma tran F de tinh F @ F.T mot lan
    all_frames: list[np.ndarray] = []
    slices: list[tuple[int, int]] = []
    cursor = 0
    for it in valid_items:
        fe = it.get("frame_embeddings")
        if fe is None or len(fe) == 0:
            arr = np.asarray(it["embedding"], dtype=np.float32)[None, :]
        else:
            arr = np.asarray(fe, dtype=np.float32)
            if arr.ndim == 1:
                arr = arr[None, :]
        all_frames.append(arr)
        slices.append((cursor, cursor + arr.shape[0]))
        cursor += arr.shape[0]

    F = np.concatenate(all_frames, axis=0)
    frame_sim = F @ F.T

    S = np.eye(n, dtype=np.float32)
    for i in range(n):
        s_i, e_i = slices[i]
        for j in range(i + 1, n):
            s_j, e_j = slices[j]
            sub = frame_sim[s_i:e_i, s_j:e_j].ravel()
            k = min(3, sub.size)
            if k == sub.size:
                top_mean = float(sub.mean())
            else:
                top_vals = np.partition(sub, -k)[-k:]
                top_mean = float(top_vals.mean())
            val = 0.6 * float(proto_sim[i, j]) + 0.4 * top_mean
            S[i, j] = val
            S[j, i] = val
    return S


def cluster_items(items: list[dict[str, Any]], similarity_threshold: float = 0.40) -> list[dict[str, Any]]:
    """
    Gom nhom bang Average-Linkage tren vector ArcFace 512-D (ket hop prototype + top-3 frame similarity)
    va tao goi y gop nhom (merge_hints) cho cac cap folder co kha nang la cung 1 nguoi.
    """
    valid_items = [it for it in items if it.get("status") == "ok" and it.get("embedding") is not None]
    dont_sure_items = [it for it in items if it.get("status") != "ok" or it.get("embedding") is None]

    n = len(valid_items)
    sim_matrix = _compute_item_sim_matrix(valid_items)
    clusters_indices = _average_linkage(sim_matrix, threshold=similarity_threshold)

    # Sap xep cum dong nhat len dau
    clusters_indices.sort(key=len, reverse=True)

    result_groups: list[dict[str, Any]] = []
    for idx, idx_list in enumerate(clusters_indices, start=1):
        cl_items = [valid_items[i] for i in idx_list]
        avatar = ""
        for it in cl_items:
            if it.get("avatar"):
                avatar = it["avatar"]
                break
        result_groups.append(
            {
                "id": f"folder_{idx}",
                "name": f"Folder {idx}",
                "is_dont_sure": False,
                "avatar": avatar,
                "merge_hints": [],
                "items": [_serialize_item(it) for it in cl_items],
            }
        )

    # Tinh goi y gop cho cac cap folder co average similarity trong [threshold - 0.12, threshold)
    m = len(clusters_indices)
    if m > 1 and n > 1:
        hint_low = similarity_threshold - 0.12
        pair_hints: list[tuple[float, int, int]] = []
        for i in range(m):
            idx_i = clusters_indices[i]
            for j in range(i + 1, m):
                idx_j = clusters_indices[j]
                avg_pair_sim = float(sim_matrix[np.ix_(idx_i, idx_j)].mean())
                if hint_low <= avg_pair_sim < similarity_threshold:
                    pair_hints.append((avg_pair_sim, i, j))

        pair_hints.sort(key=lambda x: x[0], reverse=True)
        for score, i, j in pair_hints[:20]:
            s_val = round(score, 2)
            gi = result_groups[i]
            gj = result_groups[j]
            gi["merge_hints"].append({"group_id": gj["id"], "name": gj["name"], "score": s_val})
            gj["merge_hints"].append({"group_id": gi["id"], "name": gi["name"], "score": s_val})

    result_groups.append(
        {
            "id": "dont_sure",
            "name": "DontSure",
            "is_dont_sure": True,
            "avatar": "",
            "merge_hints": [],
            "items": [_serialize_item(it) for it in dont_sure_items],
        }
    )

    return result_groups


def _serialize_item(it: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": it["id"],
        "path": it["path"],
        "name": it["name"],
        "rel_path": it["rel_path"],
        "media_type": it["media_type"],
        "size_bytes": it["size_bytes"],
        "status": it.get("status", "dont_sure"),
        "reason": it.get("reason", ""),
        "confidence": round(float(it.get("confidence", 0.0)), 3),
        "face_count": int(it.get("face_count", 0)),
        "avatar": it.get("avatar", ""),
        "thumb_id": it.get("thumb_id", ""),
    }
