import json
import os
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
HISTORY_FILE = DATA_DIR / "history.json"


def _load_history() -> list[dict[str, Any]]:
    if not HISTORY_FILE.exists():
        return []
    try:
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save_history(records: list[dict[str, Any]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    HISTORY_FILE.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")


def _safe_folder_name(name: str) -> str:
    invalid = '<>:"/\\|?*'
    cleaned = "".join("_" if ch in invalid else ch for ch in name.strip())
    return cleaned or "Unnamed"


def _unique_dest_path(dest_dir: Path, filename: str) -> Path:
    candidate = dest_dir / filename
    if not candidate.exists():
        return candidate
    stem = candidate.stem
    suffix = candidate.suffix
    counter = 1
    while True:
        candidate = dest_dir / f"{stem}_{counter}{suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def execute_move(
    groups: list[dict[str, Any]],
    source_dir: str,
    output_dir: str | None = None,
) -> dict[str, Any]:
    target_root = Path(output_dir.strip()) if output_dir and output_dir.strip() else Path(source_dir)
    target_root.mkdir(parents=True, exist_ok=True)

    moved_records: list[dict[str, str]] = []
    skipped_records: list[dict[str, str]] = []
    created_folders: set[str] = set()

    for grp in groups:
        items = grp.get("items", [])
        if not items:
            continue
        folder_name = _safe_folder_name(grp.get("name", "Folder"))
        dest_folder = target_root / folder_name
        if not dest_folder.exists():
            dest_folder.mkdir(parents=True, exist_ok=True)
            created_folders.add(str(dest_folder))

        for item in items:
            src_path = Path(item["path"])
            if not src_path.exists():
                skipped_records.append({"path": str(src_path), "reason": "File khong con ton tai"})
                continue

            # Neu file da nam dung thu muc dich roi thi bo qua
            if src_path.parent.resolve() == dest_folder.resolve():
                skipped_records.append({"path": str(src_path), "reason": "Da nam trong thu muc dich"})
                continue

            dest_path = _unique_dest_path(dest_folder, src_path.name)
            shutil.move(str(src_path), str(dest_path))
            moved_records.append(
                {
                    "from": str(src_path),
                    "to": str(dest_path),
                    "group_name": folder_name,
                    "name": src_path.name,
                }
            )

    tx = {
        "id": uuid.uuid4().hex[:10],
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source_dir": source_dir,
        "output_dir": str(target_root),
        "moved_count": len(moved_records),
        "skipped_count": len(skipped_records),
        "created_folders": sorted(created_folders),
        "items": moved_records,
        "skipped": skipped_records,
        "undone": False,
    }

    history = _load_history()
    history.insert(0, tx)
    _save_history(history[:50])
    return tx


def get_history() -> list[dict[str, Any]]:
    return _load_history()


def undo_transaction(tx_id: str) -> dict[str, Any]:
    history = _load_history()
    target = next((h for h in history if h["id"] == tx_id), None)
    if not target:
        raise ValueError("Khong tim thay lich su di chuyen nay")
    if target.get("undone"):
        raise ValueError("Phien di chuyen nay da duoc hoan tac truoc do")

    restored = 0
    errors: list[str] = []

    for rec in reversed(target.get("items", [])):
        cur_path = Path(rec["to"])
        orig_path = Path(rec["from"])
        if not cur_path.exists():
            errors.append(f"Khong tim thay file de tra ve: {cur_path.name}")
            continue
        orig_path.parent.mkdir(parents=True, exist_ok=True)
        final_dest = orig_path if not orig_path.exists() else _unique_dest_path(orig_path.parent, orig_path.name)
        shutil.move(str(cur_path), str(final_dest))
        restored += 1

    # Don dep thu muc rong da tao ra trong phien nay
    for folder_str in target.get("created_folders", []):
        folder = Path(folder_str)
        try:
            if folder.exists() and folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()
        except OSError:
            pass

    target["undone"] = True
    target["undone_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    _save_history(history)

    return {
        "id": tx_id,
        "restored_count": restored,
        "errors": errors,
        "transaction": target,
    }

