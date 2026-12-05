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


def _extract_landmarks(face_row: np.ndarray) -> np.ndarray:
    pts = np.array(
        [
            [face_row[4], face_row[5]],
            [face_row[6], face_row[7]],
            [face_row[8], face_row[9]],
            [face_row[10], face_row[11]],
            [face_row[12], face_row[13]],
        ],
        dtype=np.float32,
    )
    return pts


def _frontalness_score(face_row: np.ndarray) -> float:
    """
    Danh gia muc do nhin thang cua khuon mat dua tren 5 diem landmark (0.0 -> 1.0).
    Tra ve 0.0 neu khuon mat quay ngang qua manh, nghieng dau qua do hoac bi che mat meo mo.
    """
    pts = _extract_landmarks(face_row)
    re, le, nose, rm, lm = pts

    eye_dx = float(le[0] - re[0])
    eye_dy = float(le[1] - re[1])
    eye_dist = math.hypot(eye_dx, eye_dy)
    if eye_dist < 14.0:
        return 0.0

    # Kiem tra goc nghieng dau (roll)
    roll_deg = abs(math.degrees(math.atan2(eye_dy, max(abs(eye_dx), 1e-3))))
    if roll_deg > 40.0:
        return 0.0

    # Kiem tra mui co nam giua mat va mieng theo chieu doc khong
    eye_mid_y = 0.5 * (re[1] + le[1])
    mouth_mid_y = 0.5 * (rm[1] + lm[1])
    if mouth_mid_y <= eye_mid_y + 6.0:
        return 0.0
    if not (eye_mid_y - 4.0 <= nose[1] <= mouth_mid_y + 4.0):
        return 0.0

    # Kiem tra do doi xung ngang (yaw): mat quay ngang thi khoang cach mui -> 2 mat lech rat lon
    d_re = abs(float(nose[0] - re[0]))
    d_le = abs(float(le[0] - nose[0]))
    yaw_ratio = min(d_re, d_le) / max(d_re, d_le, 1.0)

    # Neu quay ngang qua manh (yaw_ratio < 0.22) -> khong tin cay de nhan dien danh tinh
    if yaw_ratio < 0.22:
        return 0.0

    roll_factor = max(0.2, 1.0 - (roll_deg / 50.0))
    return float(min(1.0, yaw_ratio * roll_factor))


def _align_face_112(bgr_img: np.ndarray, face_row: np.ndarray) -> Optional[np.ndarray]:
    src_pts = _extract_landmarks(face_row)
    m, _ = cv2.estimateAffinePartial2D(src_pts, ARCFACE_DST, method=cv2.LMEDS)
    if m is None:
        return None
    aligned = cv2.warpAffine(bgr_img, m, (112, 112), flags=cv2.INTER_LINEAR, borderValue=0.0)
    return aligned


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


class FaceEngine:
    def __init__(self):
        self._detector = None
        self._arcface_session: Optional[ort.InferenceSession] = None
        self._arcface_input_name: str = ""
        self._loaded = False

    def load(self, progress_cb: Optional[Callable[[str], None]] = None):
        if self._loaded:
            return
        paths = ensure_models(progress_cb=progress_cb)
        self._detector = cv2.FaceDetectorYN.create(
            str(paths["yunet"]),
            "",
            (320, 320),
            score_threshold=0.75,
            nms_threshold=0.3,
            top_k=50,
        )
        # Khoi tao ONNX Runtime cho ArcFace ResNet50 (512 chieu)
        providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
        avail = ort.get_available_providers()
        use_providers = [p for p in providers if p in avail] or ["CPUExecutionProvider"]
        sess_opts = ort.SessionOptions()
        sess_opts.intra_op_num_threads = max(1, (os.cpu_count() or 4) // 2)
        self._arcface_session = ort.InferenceSession(
            str(paths["arcface"]),
            sess_options=sess_opts,
            providers=use_providers,
        )
        self._arcface_input_name = self._arcface_session.get_inputs()[0].name
        self._loaded = True

    def _detect_faces(self, bgr_img: np.ndarray, score_threshold: float = 0.80) -> np.ndarray:
        h, w = bgr_img.shape[:2]
        self._detector.setInputSize((w, h))
        self._detector.setScoreThreshold(score_threshold)
        _, faces = self._detector.detect(bgr_img)
        if faces is None or len(faces) == 0:
            return np.empty((0, 15), dtype=np.float32)
        return faces

    def _extract_embedding(self, bgr_img: np.ndarray, face_row: np.ndarray) -> Optional[np.ndarray]:
        aligned = _align_face_112(bgr_img, face_row)
        if aligned is None:
            return None
        # Chuan hoa theo chuan InsightFace ArcFace: RGB, (pixel - 127.5) / 127.5, NCHW float32
        rgb = cv2.cvtColor(aligned, cv2.COLOR_BGR2RGB).astype(np.float32)
        rgb = (rgb - 127.5) / 127.5
        blob = np.transpose(rgb, (2, 0, 1))[np.newaxis, :, :, :]
        outputs = self._arcface_session.run(None, {self._arcface_input_name: blob})
        vec = outputs[0].flatten().astype(np.float32)
        norm = float(np.linalg.norm(vec))
        if norm <= 1e-6:
            return None
        return vec / norm

    def analyze_image(self, path: str, min_confidence: float = 0.80, min_sharpness: float = 28.0) -> dict[str, Any]:
        bgr = _load_image_bgr(path)
        if bgr is None:
            return {
                "status": "dont_sure",
                "reason": "Khong the doc file anh (file hong hoac dinh dang la)",
                "embedding": None,
                "confidence": 0.0,
                "face_count": 0,
                "avatar": "",
                "thumb_id": "",
            }

        thumb_id = save_thumbnail(path, "image", bgr)
        resized = _resize_for_detection(bgr, max_side=1280)
        faces = self._detect_faces(resized, score_threshold=min_confidence)

        # Loc bo cac face qua nho (nhieu nen) duoi 36px
        valid_faces = [f for f in faces if f[2] >= 36 and f[3] >= 36]

        if len(valid_faces) == 0:
            return {
                "status": "dont_sure",
                "reason": "Khong tim thay khuon mat ro rang trong anh",
                "embedding": None,
                "confidence": 0.0,
                "face_count": 0,
                "avatar": "",
                "thumb_id": thumb_id,
            }

        if len(valid_faces) >= 2:
            return {
                "status": "dont_sure",
                "reason": f"Anh co nhieu nguoi ({len(valid_faces)} khuon mat)",
                "embedding": None,
                "confidence": float(max(f[14] for f in valid_faces)),
                "face_count": len(valid_faces),
                "avatar": "",
                "thumb_id": thumb_id,
            }

        face = valid_faces[0]
        conf = float(face[14])
        frontal = _frontalness_score(face)
        if frontal <= 0.0:
            return {
                "status": "dont_sure",
                "reason": "Khuon mat quay ngang qua manh hoac bi che khuat",
                "embedding": None,
                "confidence": conf,
                "face_count": 1,
                "avatar": _crop_face_avatar(resized, face),
                "thumb_id": thumb_id,
            }

        sharpness = _laplacian_sharpness(resized, face)
        if sharpness < min_sharpness:
            return {
                "status": "dont_sure",
                "reason": f"Khuon mat bi mo (do net {sharpness:.0f} < {min_sharpness:.0f})",
                "embedding": None,
                "confidence": conf,
                "face_count": 1,
                "avatar": _crop_face_avatar(resized, face),
                "thumb_id": thumb_id,
            }

        emb = self._extract_embedding(resized, face)
        if emb is None:
            return {
                "status": "dont_sure",
                "reason": "Khong the trich xuat dac trung khuon mat",
                "embedding": None,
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
            "confidence": conf,
            "face_count": 1,
            "avatar": avatar,
            "thumb_id": thumb_id,
        }

    def analyze_video(
        self,
        path: str,
        min_confidence: float = 0.80,
        min_sharpness: float = 22.0,
        max_samples: int = 16,
    ) -> dict[str, Any]:
        cap = cv2.VideoCapture(path)
        if not cap.isOpened():
            return {
                "status": "dont_sure",
                "reason": "Khong the mo file video",
                "embedding": None,
                "confidence": 0.0,
                "face_count": 0,
                "avatar": "",
                "thumb_id": "",
            }

        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
        if total_frames <= 0:
            indices = list(range(0, 180, 12))
        else:
            duration = total_frames / max(fps, 1.0)
            step_count = min(max_samples, max(6, int(duration / 1.0) + 2))
            step_count = min(step_count, max_samples, total_frames)
            # Bo qua 5% dau va cuoi video (thuong mo hoac chuyen canh)
            start_f = int(total_frames * 0.05) if total_frames > 20 else 0
            end_f = int(total_frames * 0.95) if total_frames > 20 else max(0, total_frames - 1)
            indices = sorted(set(np.linspace(start_f, max(start_f, end_f), num=step_count, dtype=int).tolist()))

        # Luu cac ung vien khung hinh tot nhat: (quality_score, emb, conf, avatar, frame)
        candidates: list[tuple[float, np.ndarray, float, str, np.ndarray]] = []
        poster_frame = None
        multi_face_detected = False
        max_faces_in_frame = 0

        for idx in indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            if poster_frame is None:
                poster_frame = frame

            resized = _resize_for_detection(frame, max_side=960)
            faces = self._detect_faces(resized, score_threshold=min_confidence)
            valid_faces = [f for f in faces if f[2] >= 36 and f[3] >= 36]
            max_faces_in_frame = max(max_faces_in_frame, len(valid_faces))

            if len(valid_faces) >= 2:
                multi_face_detected = True
                break

            if len(valid_faces) == 1:
                face = valid_faces[0]
                frontal = _frontalness_score(face)
                if frontal <= 0.0:
                    continue
                sharp = _laplacian_sharpness(resized, face)
                if sharp < min_sharpness:
                    continue
                emb = self._extract_embedding(resized, face)
                if emb is None:
                    continue
                face_area = float(face[2] * face[3])
                quality = float(face[14]) * frontal * min(sharp, 180.0) * math.sqrt(min(face_area, 90000.0))
                avatar = _crop_face_avatar(resized, face)
                candidates.append((quality, emb, float(face[14]), avatar, frame))

        cap.release()

        if candidates:
            candidates.sort(key=lambda x: x[0], reverse=True)
            poster_frame = candidates[0][4]

        thumb_id = save_thumbnail(path, "video", poster_frame)

        if multi_face_detected:
            return {
                "status": "dont_sure",
                "reason": f"Video co nhieu nguoi trong cung khung hinh ({max_faces_in_frame} khuon mat)",
                "embedding": None,
                "confidence": 0.0,
                "face_count": max_faces_in_frame,
                "avatar": "",
                "thumb_id": thumb_id,
            }

        if len(candidates) == 0:
            return {
                "status": "dont_sure",
                "reason": "Khong tim thay khuon mat nhin thang va ro net trong video",
                "embedding": None,
                "confidence": 0.0,
                "face_count": 0,
                "avatar": "",
                "thumb_id": thumb_id,
            }

        # Chi lay toi da 5 khung hinh ro va nhin thang nhat cua video
        top_cands = candidates[:5]
        top_embs = [c[1] for c in top_cands]
        best_avatar = top_cands[0][3]
        best_conf = top_cands[0][2]

        # Kiem tra tinh dong nhat trong cung video (neu co 2 nguoi o 2 canh khac nhau -> DontSure)
        if len(top_embs) >= 2:
            mat = np.stack(top_embs, axis=0)
            sim_mat = mat @ mat.T
            if float(sim_mat.min()) < 0.30:
                return {
                    "status": "dont_sure",
                    "reason": "Video co dau hieu xuat hien nhieu nguoi o cac canh khac nhau",
                    "embedding": None,
                    "confidence": float(sim_mat.min()),
                    "face_count": 2,
                    "avatar": best_avatar,
                    "thumb_id": thumb_id,
                }

        mean_emb = np.mean(np.stack(top_embs, axis=0), axis=0)
        norm = float(np.linalg.norm(mean_emb))
        if norm > 0:
            mean_emb = mean_emb / norm

        return {
            "status": "ok",
            "reason": "",
            "embedding": mean_emb,
            "confidence": best_conf,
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


def cluster_items(items: list[dict[str, Any]], similarity_threshold: float = 0.46) -> list[dict[str, Any]]:
    """
    Gom nhom bang thuat toan Complete-Linkage (Kiem tra cheo chat) tren vector ArcFace 512 chieu.
    Hai nhom chi duoc gop khi MOI cap anh/video giua chung deu co do tuong dong >= similarity_threshold.
    Triet tieu hoan toan hieu ung 'qua cau tuyet' hut nhieu nguoi khac nhau vao 1 folder.
    """
    valid_items = [it for it in items if it.get("status") == "ok" and it.get("embedding") is not None]
    dont_sure_items = [it for it in items if it.get("status") != "ok" or it.get("embedding") is None]

    n = len(valid_items)
    clusters_indices: list[list[int]] = []

    if n == 1:
        clusters_indices = [[0]]
    elif n > 1:
        emb_mat = np.stack([it["embedding"] for it in valid_items], axis=0).astype(np.float32)
        sim_mat = emb_mat @ emb_mat.T
        np.fill_diagonal(sim_mat, -np.inf)

        active = [True] * n
        members: list[list[int]] = [[i] for i in range(n)]

        # Complete-Linkage agglomerative clustering (O(N^2) vectorized)
        while True:
            flat_idx = int(np.argmax(sim_mat))
            a, b = divmod(flat_idx, n)
            best_sim = float(sim_mat[a, b])
            if best_sim < similarity_threshold or a == b or not active[a] or not active[b]:
                break

            # Gop cum b vao cum a
            members[a].extend(members[b])
            members[b] = []
            active[b] = False

            # Cap nhat do tuong dong min giua cum a moi va tat ca cac cum con lai
            new_row = np.minimum(sim_mat[a, :], sim_mat[b, :])
            sim_mat[a, :] = new_row
            sim_mat[:, a] = new_row
            sim_mat[a, a] = -np.inf

            # Vo hieu hoa hang/cot b
            sim_mat[b, :] = -np.inf
            sim_mat[:, b] = -np.inf

        clusters_indices = [m for i, m in enumerate(members) if active[i] and m]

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
                "items": [_serialize_item(it) for it in cl_items],
            }
        )

    result_groups.append(
        {
            "id": "dont_sure",
            "name": "DontSure",
            "is_dont_sure": True,
            "avatar": "",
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
