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
    "arcface": {
        "filename": "w600k_r50.onnx",
        "urls": [
            "https://huggingface.co/immich-app/buffalo_l/resolve/main/recognition/model.onnx",
            "https://huggingface.co/public-data/insightface/resolve/main/models/buffalo_l/w600k_r50.onnx",
        ],
        "min_bytes": 150_000_000,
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


def _download_file(url: str, dest_tmp: Path, min_bytes: int, progress_cb=None, label: str = "") -> bool:
    req = urllib.request.Request(url, headers={"User-Agent": "SortFace/2.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp, open(dest_tmp, "wb") as out:
            total = int(resp.headers.get("Content-Length") or 0)
            downloaded = 0
            last_pct = -1
            while True:
                chunk = resp.read(1024 * 512)
                if not chunk:
                    break
                out.write(chunk)
                downloaded += len(chunk)
                if progress_cb and total > 0:
                    pct = int(downloaded * 100 / total)
                    if pct != last_pct and pct % 5 == 0:
                        last_pct = pct
                        mb_done = downloaded / (1024 * 1024)
                        mb_tot = total / (1024 * 1024)
                        progress_cb(f"Dang tai {label}: {pct}% ({mb_done:.1f}/{mb_tot:.1f} MB)")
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
                if _download_file(url, tmp_path, spec["min_bytes"], progress_cb=progress_cb, label=spec["filename"]):
                    os.replace(tmp_path, path)
                    ok = True
                    break
            if not ok:
                raise RuntimeError(f"Khong the tai mo hinh {spec['filename']}. Vui long kiem tra ket noi mang.")
        paths[key] = path
    return paths
