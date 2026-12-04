import shutil
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

# Dam bao import duoc package backend khi chay truc tiep
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.services.face_engine import FaceEngine, cluster_items, discover_media_files
from backend.services.file_ops import execute_move, undo_transaction


def main():
    print("1. Loading FaceEngine and downloading ONNX models...")
    eng = FaceEngine()
    eng.load(progress_cb=lambda m: print("  ", m))
    print("   FaceEngine loaded OK!")

    tmp = Path(tempfile.mkdtemp(prefix="sortface_test_"))
    try:
        sub = tmp / "sub_folder"
        sub.mkdir()
        img1 = np.full((300, 300, 3), 120, dtype=np.uint8)
        f1 = tmp / "anh_canh_vat.jpg"
        f2 = sub / "anh_con.jpg"
        cv2.imwrite(str(f1), img1)
        cv2.imwrite(str(f2), img1)

        found = discover_media_files(str(tmp))
        assert len(found) == 2, f"Expected 2 files, got {len(found)}"
        print(f"2. Recursive discovery OK: {len(found)} files")

        r1 = eng.analyze_image(str(f1))
        assert r1["status"] == "dont_sure", f"Expected dont_sure, got {r1}"
        print("3. Image analysis OK (no-face -> DontSure):", r1["reason"])

        eA1 = np.ones(128, dtype=np.float32)
        eA1 /= np.linalg.norm(eA1)
        eB1 = np.ones(128, dtype=np.float32)
        eB1[:64] = -1.0
        eB1 /= np.linalg.norm(eB1)

        mock_items = [
            {**found[0], "status": "ok", "embedding": eA1, "confidence": 0.95, "face_count": 1, "avatar": "", "thumb_id": ""},
            {**found[1], "status": "ok", "embedding": eB1, "confidence": 0.93, "face_count": 1, "avatar": "", "thumb_id": ""},
        ]
        groups = cluster_items(mock_items, similarity_threshold=0.38)
        assert len(groups) == 3, f"Expected 3 groups, got {len(groups)}"
        print("4. Clustering OK:", [g["name"] for g in groups])

        tx = execute_move(groups, str(tmp), None)
        assert tx["moved_count"] == 2
        assert (tmp / "Folder 1").exists() and (tmp / "Folder 2").exists()
        print(f"5. Move OK: moved {tx['moved_count']} files into Folder 1 & Folder 2")

        undone = undo_transaction(tx["id"])
        assert undone["restored_count"] == 2
        assert f1.exists() and f2.exists()
        assert not (tmp / "Folder 1").exists()
        print(f"6. Undo OK: restored {undone['restored_count']} files and cleaned empty folders")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        hist_path = ROOT_DIR / "backend" / "data" / "history.json"
        if hist_path.exists():
            hist_path.unlink()

    print("ALL BACKEND TESTS PASSED!")


if __name__ == "__main__":
    main()

