import base64
import hashlib
import os
from pathlib import Path
from typing import Any, Callable, Optional

import cv2
import numpy as np
from PIL import Image, ImageOps

from backend.services.model_manager import ensure_models

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tiff", ".tif"}
VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".wmv", ".webm", ".m4v", ".flv"}

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
THUMBS_DIR = DATA_DIR / "thumbs"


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
        self._recognizer = None
        self._loaded = False

    def load(self, progress_cb: Optional[Callable[[str], None]] = None):
        if self._loaded:
            return
        paths = ensure_models(progress_cb=progress_cb)
        self._detector = cv2.FaceDetectorYN.create(
            str(paths["yunet"]),
            "",
            (320, 320),
            score_threshold=0.72,
            nms_threshold=0.3,
            top_k=50,
        )
        self._recognizer = cv2.FaceRecognizerSF.create(str(paths["sface"]), "")
        self._loaded = True

    def _detect_faces(self, bgr_img: np.ndarray, score_threshold: float = 0.78) -> np.ndarray:
        h, w = bgr_img.shape[:2]
        self._detector.setInputSize((w, h))
        self._detector.setScoreThreshold(score_threshold)
        _, faces = self._detector.detect(bgr_img)
        if faces is None or len(faces) == 0:
            return np.empty((0, 15), dtype=np.float32)
        return faces

    def _extract_embedding(self, bgr_img: np.ndarray, face_row: np.ndarray) -> np.ndarray:
        aligned = self._recognizer.alignCrop(bgr_img, face_row)
        feat = self._recognizer.feature(aligned)
        vec = feat.flatten().astype(np.float32)
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec = vec / norm
        return vec

    def analyze_image(self, path: str, min_confidence: float = 0.78, min_sharpness: float = 28.0) -> dict[str, Any]:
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

        # Loc bo cac face qua nho (nhieu nen) duoi 28px
        valid_faces = [f for f in faces if f[2] >= 28 and f[3] >= 28]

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
        min_confidence: float = 0.78,
        min_sharpness: float = 24.0,
        max_samples: int = 12,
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
            # Fallback: doc tuan tu toi da 150 frame
            indices = list(range(0, 150, 15))
        else:
            step_count = min(max_samples, max(4, int((total_frames / max(fps, 1.0)) / 1.5) + 2))
            step_count = min(step_count, max_samples, total_frames)
            indices = sorted(set(np.linspace(0, max(0, total_frames - 1), num=step_count, dtype=int).tolist()))

        embeddings: list[np.ndarray] = []
        best_avatar = ""
        best_score = -1.0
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
            valid_faces = [f for f in faces if f[2] >= 28 and f[3] >= 28]
            max_faces_in_frame = max(max_faces_in_frame, len(valid_faces))

            if len(valid_faces) >= 2:
                multi_face_detected = True
                break

            if len(valid_faces) == 1:
                face = valid_faces[0]
                sharp = _laplacian_sharpness(resized, face)
                if sharp >= min_sharpness:
                    emb = self._extract_embedding(resized, face)
                    embeddings.append(emb)
                    score = float(face[14]) * min(sharp, 200.0)
                    if score > best_score:
                        best_score = score
                        best_avatar = _crop_face_avatar(resized, face)
                        poster_frame = frame

        cap.release()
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

        if len(embeddings) == 0:
            return {
                "status": "dont_sure",
                "reason": "Khong tim thay khuon mat ro rang trong video",
                "embedding": None,
                "confidence": 0.0,
                "face_count": 0,
                "avatar": "",
                "thumb_id": thumb_id,
            }

        # Kiem tra xem cac khung hinh trong video co thuoc cung 1 nguoi khong
        if len(embeddings) >= 2:
            mat = np.stack(embeddings, axis=0)
            sim_matrix = mat @ mat.T
            # Neu ton tai cap khung hinh qua khac nhau (< 0.25) -> kha nang video quay 2 nguoi o 2 canh khac nhau
            if float(sim_matrix.min()) < 0.24:
                return {
                    "status": "dont_sure",
                    "reason": "Video co dau hieu xuat hien nhieu nguoi o cac canh khac nhau",
                    "embedding": None,
                    "confidence": float(sim_matrix.min()),
                    "face_count": 2,
                    "avatar": best_avatar,
                    "thumb_id": thumb_id,
                }

        mean_emb = np.mean(np.stack(embeddings, axis=0), axis=0)
        norm = np.linalg.norm(mean_emb)
        if norm > 0:
            mean_emb = mean_emb / norm

        return {
            "status": "ok",
            "reason": "",
            "embedding": mean_emb,
            "confidence": 0.9,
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


def cluster_items(items: list[dict[str, Any]], similarity_threshold: float = 0.38) -> list[dict[str, Any]]:
    """
    Gom nhom cac file co embedding hop le bang phuong phap so sanh do tuong dong cosine voi tam cum (centroid).
    Tat ca file status == 'dont_sure' duoc gom vao nhom DontSure.
    """
    valid_items = [it for it in items if it.get("status") == "ok" and it.get("embedding") is not None]
    dont_sure_items = [it for it in items if it.get("status") != "ok" or it.get("embedding") is None]

    # Moi cum luu: list indices va centroid chuan hoa L2
    clusters: list[dict[str, Any]] = []

    for item in valid_items:
        emb: np.ndarray = item["embedding"]
        best_idx = -1
        best_sim = -1.0

        for idx, cl in enumerate(clusters):
            sim = float(np.dot(emb, cl["centroid"]))
            if sim > best_sim:
                best_sim = sim
                best_idx = idx

        if best_idx >= 0 and best_sim >= similarity_threshold:
            cl = clusters[best_idx]
            cl["items"].append(item)
            cl["sum_vec"] = cl["sum_vec"] + emb
            norm = np.linalg.norm(cl["sum_vec"])
            cl["centroid"] = cl["sum_vec"] / norm if norm > 0 else cl["centroid"]
        else:
            clusters.append(
                {
                    "items": [item],
                    "sum_vec": emb.copy(),
                    "centroid": emb.copy(),
                }
            )

    # Gop vong 2: kiem tra neu co 2 cum nao co centroid rat giong nhau sau khi cap nhat
    merged = True
    while merged and len(clusters) > 1:
        merged = False
        for i in range(len(clusters)):
            for j in range(i + 1, len(clusters)):
                sim = float(np.dot(clusters[i]["centroid"], clusters[j]["centroid"]))
                if sim >= similarity_threshold + 0.02:
                    clusters[i]["items"].extend(clusters[j]["items"])
                    clusters[i]["sum_vec"] = clusters[i]["sum_vec"] + clusters[j]["sum_vec"]
                    norm = np.linalg.norm(clusters[i]["sum_vec"])
                    clusters[i]["centroid"] = clusters[i]["sum_vec"] / norm if norm > 0 else clusters[i]["centroid"]
                    clusters.pop(j)
                    merged = True
                    break
            if merged:
                break

    # Sap xep cum dong nhat len dau
    clusters.sort(key=lambda c: len(c["items"]), reverse=True)

    result_groups: list[dict[str, Any]] = []
    for idx, cl in enumerate(clusters, start=1):
        avatar = ""
        for it in cl["items"]:
            if it.get("avatar"):
                avatar = it["avatar"]
                break
        result_groups.append(
            {
                "id": f"folder_{idx}",
                "name": f"Folder {idx}",
                "is_dont_sure": False,
                "avatar": avatar,
                "items": [_serialize_item(it) for it in cl["items"]],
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

