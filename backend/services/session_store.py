import json
import os
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import numpy as np

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SESSION_FILE = DATA_DIR / "last_session.json"
RAW_ITEMS_FILE = DATA_DIR / "last_scan_raw.json"
EMBEDDINGS_FILE = DATA_DIR / "last_scan_embeddings.npz"

_session_lock = threading.Lock()

_ALLOWED_SESSION_KEYS = {
    "source_dir",
    "output_dir",
    "similarity",
    "job_id",
    "scan_state",
    "groups",
    "active_group_id",
    "preview_file_id",
    "last_move_result",
    "engine_version",
}


def default_session() -> dict[str, Any]:
    """Tra ve cau truc mac dinh cho phien lam viec gan nhat."""
    return {
        "source_dir": "",
        "output_dir": "",
        "similarity": 0.40,
        "engine_version": 3,
        "job_id": None,
        "scan_state": {
            "status": "idle",
            "message": "",
            "total": 0,
            "processed": 0,
            "current_file": "",
        },
        "groups": [],
        "active_group_id": None,
        "preview_file_id": None,
        "last_move_result": None,
        "updated_at": "",
    }


def _write_json_atomic(path: Path, data: Any) -> None:
    """Ghi JSON an toan qua file tam roi replace de tranh hong du lieu khi tat app dot ngot."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp_path, path)


def load_session() -> dict[str, Any]:
    """Doc phien lam viec gan nhat tu o cung, merge len cau truc mac dinh."""
    base = default_session()
    if not SESSION_FILE.exists():
        return base
    try:
        raw = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return base
        for key, val in raw.items():
            if key in base:
                if key == "scan_state" and isinstance(val, dict):
                    base["scan_state"] = {**base["scan_state"], **val}
                else:
                    base[key] = val
        if raw.get("engine_version") != 3:
            base["similarity"] = 0.40
            base["engine_version"] = 3
        return base
    except Exception:
        return base


def save_session(updates: dict[str, Any]) -> dict[str, Any]:
    """Cap nhat va luu phien lam viec gan nhat mot cach dong bo an toan."""
    with _session_lock:
        current = load_session()
        for key, val in updates.items():
            if key not in _ALLOWED_SESSION_KEYS:
                continue
            if key == "scan_state" and isinstance(val, dict):
                current["scan_state"] = {**default_session()["scan_state"], **val}
            else:
                current[key] = val
        current["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        _write_json_atomic(SESSION_FILE, current)
        return current


def save_raw_scan(job_id: str, source_dir: str, raw_items: list[dict[str, Any]]) -> None:
    """Luu metadata va vector embedding cua lan quet gan nhat de ho tro Gom lai sau khi mo lai app."""
    with _session_lock:
        meta_items: list[dict[str, Any]] = []
        emb_map: dict[str, np.ndarray] = {}

        for idx, item in enumerate(raw_items):
            meta = {k: v for k, v in item.items() if k not in ("embedding", "frame_embeddings")}
            meta_items.append(meta)
            emb = item.get("embedding")
            if emb is not None:
                emb_map[f"i_{idx}"] = np.asarray(emb, dtype=np.float32)
            f_embs = item.get("frame_embeddings")
            if f_embs is not None:
                emb_map[f"f_{idx}"] = np.asarray(f_embs, dtype=np.float32)

        _write_json_atomic(
            RAW_ITEMS_FILE,
            {
                "job_id": job_id,
                "source_dir": source_dir,
                "items": meta_items,
            },
        )

        EMBEDDINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp_npz = EMBEDDINGS_FILE.with_suffix(EMBEDDINGS_FILE.suffix + ".tmp")
        # Mo file handle nhi phan de tranh numpy tu dong noi them duoi .npz
        with open(tmp_npz, "wb") as f:
            np.savez_compressed(f, **emb_map)
        os.replace(tmp_npz, EMBEDDINGS_FILE)


def load_raw_scan(expected_job_id: Optional[str] = None) -> Optional[dict[str, Any]]:
    """Nap lai metadata va embedding cua phien quet gan nhat tu o cung."""
    if not RAW_ITEMS_FILE.exists():
        return None
    try:
        data = json.loads(RAW_ITEMS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return None

    if not isinstance(data, dict) or not data.get("job_id"):
        return None
    if expected_job_id is not None and data.get("job_id") != expected_job_id:
        return None

    items = data.get("items", [])
    if not isinstance(items, list):
        return None

    restored_items: list[dict[str, Any]] = []
    if EMBEDDINGS_FILE.exists():
        with np.load(EMBEDDINGS_FILE) as npz:
            npz_keys = set(npz.files)
            for idx, meta in enumerate(items):
                item_copy = dict(meta)
                key = f"i_{idx}"
                if key in npz_keys:
                    item_copy["embedding"] = npz[key].astype(np.float32)
                else:
                    item_copy["embedding"] = None
                fkey = f"f_{idx}"
                if fkey in npz_keys:
                    item_copy["frame_embeddings"] = npz[fkey].astype(np.float32)
                else:
                    item_copy["frame_embeddings"] = None
                restored_items.append(item_copy)
    else:
        for meta in items:
            item_copy = dict(meta)
            item_copy["embedding"] = None
            item_copy["frame_embeddings"] = None
            restored_items.append(item_copy)

    return {
        "job_id": data["job_id"],
        "source_dir": data.get("source_dir", ""),
        "raw_items": restored_items,
    }


def has_raw_scan(expected_job_id: Optional[str]) -> bool:
    """Kiem tra nhanh du lieu raw scan co khop job_id va co it nhat 1 item hay khong."""
    if not expected_job_id or not RAW_ITEMS_FILE.exists():
        return False
    try:
        data = json.loads(RAW_ITEMS_FILE.read_text(encoding="utf-8"))
        return (
            isinstance(data, dict)
            and data.get("job_id") == expected_job_id
            and isinstance(data.get("items"), list)
            and len(data["items"]) > 0
        )
    except Exception:
        return False


def clear_raw_scan() -> None:
    """Xoa du lieu raw scan va embedding da luu khi nguoi dung lam moi phien."""
    with _session_lock:
        for path in (RAW_ITEMS_FILE, EMBEDDINGS_FILE):
            if path.exists():
                try:
                    path.unlink()
                except OSError:
                    pass

