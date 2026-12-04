import os
import urllib.request
from pathlib import Path

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"

MODEL_SPECS = {
    "yunet": {
        "filename": "face_detection_yunet_2023mar.onnx",
        "urls": [
            "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
            "https://huggingface.co/opencv/face_detection_yunet/resolve/main/face_detection_yunet_2023mar.onnx",
        ],
        "min_bytes": 100_000,
    },
    "sface": {
        "filename": "face_recognition_sface_2021dec.onnx",
        "urls": [
            "https://huggingface.co/opencv/face_recognition_sface/resolve/main/face_recognition_sface_2021dec.onnx",
            "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
            "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
        ],
        "min_bytes": 10_000_000,
    },
}


def get_model_path(key: str) -> Path:
    return MODELS_DIR / MODEL_SPECS[key]["filename"]


def models_ready() -> bool:
    for key, spec in MODEL_SPECS.items():
        path = get_model_path(key)
        if not path.exists() or path.stat().st_size < spec["min_bytes"]:
            return False
    return True


def _download_file(url: str, dest_tmp: Path, min_bytes: int) -> bool:
    req = urllib.request.Request(url, headers={"User-Agent": "SortFace/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp, open(dest_tmp, "wb") as out:
            while True:
                chunk = resp.read(1024 * 256)
                if not chunk:
                    break
                out.write(chunk)
        return dest_tmp.exists() and dest_tmp.stat().st_size >= min_bytes
    except Exception:
        if dest_tmp.exists():
            try:
                dest_tmp.unlink()
            except OSError:
                pass
        return False


def ensure_models(progress_cb=None) -> dict[str, Path]:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    for key, spec in MODEL_SPECS.items():
        path = get_model_path(key)
        if not path.exists() or path.stat().st_size < spec["min_bytes"]:
            if progress_cb:
                progress_cb(f"Dang tai mo hinh AI ({spec['filename']})...")
            tmp_path = path.with_suffix(".tmp")
            ok = False
            for url in spec["urls"]:
                if _download_file(url, tmp_path, spec["min_bytes"]):
                    os.replace(tmp_path, path)
                    ok = True
                    break
            if not ok:
                raise RuntimeError(f"Khong the tai mo hinh {spec['filename']}. Vui long kiem tra ket noi mang.")
        paths[key] = path
    return paths
