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
from backend.services import session_store
import backend.main as backend_main


def main():
    print("1. Loading FaceEngine (SCRFD + ArcFace ResNet50 512-D)...")
    eng = FaceEngine()
    eng.load(progress_cb=lambda m: print("  ", m))
    print(f"   FaceEngine (SCRFD + ArcFace 512-D) loaded OK! Provider: {eng.provider}")

    tmp = Path(tempfile.mkdtemp(prefix="sortface_test_"))
    try:
        sub = tmp / "sub_folder"
        sub.mkdir()
        img1 = np.full((300, 300, 3), 120, dtype=np.uint8)
        f1 = tmp / "anh_canh_vat.jpg"
        f2 = sub / "anh_con.jpg"
        f3 = sub / "anh_thu_ba.jpg"
        f4 = sub / "anh_thu_tu.jpg"
        cv2.imwrite(str(f1), img1)
        cv2.imwrite(str(f2), img1)
        cv2.imwrite(str(f3), img1)
        cv2.imwrite(str(f4), img1)

        found = discover_media_files(str(tmp))
        assert len(found) == 4, f"Expected 4 files, got {len(found)}"
        print(f"2. Recursive discovery OK: {len(found)} files")

        r1 = eng.analyze_image(str(f1))
        assert r1["status"] == "dont_sure", f"Expected dont_sure, got {r1}"
        print("3. Image analysis OK (no-face -> DontSure):", r1["reason"])

        # Kiem thu Average-Linkage nguong 0.40: A va D cung nguoi (nhieu nho), C khac nguoi, B o giua
        eA = np.zeros(512, dtype=np.float32); eA[0] = 1.0
        eC = np.zeros(512, dtype=np.float32); eC[1] = 1.0
        eB = np.zeros(512, dtype=np.float32); eB[0] = 0.7071; eB[1] = 0.7071
        eD = eA.copy(); eD[2] = 0.15; eD /= np.linalg.norm(eD)

        mock_items = [
            {**found[0], "status": "ok", "embedding": eA, "frame_embeddings": eA[None, :], "confidence": 0.95, "face_count": 1, "avatar": "", "thumb_id": ""},
            {**found[1], "status": "ok", "embedding": eB, "frame_embeddings": eB[None, :], "confidence": 0.94, "face_count": 1, "avatar": "", "thumb_id": ""},
            {**found[2], "status": "ok", "embedding": eC, "frame_embeddings": eC[None, :], "confidence": 0.93, "face_count": 1, "avatar": "", "thumb_id": ""},
            {**found[3], "status": "ok", "embedding": eD, "frame_embeddings": eD[None, :], "confidence": 0.96, "face_count": 1, "avatar": "", "thumb_id": ""},
        ]
        groups = cluster_items(mock_items, similarity_threshold=0.40)
        person_groups = [g for g in groups if not g["is_dont_sure"]]
        a_group = next(g for g in person_groups if any(it["id"] == found[0]["id"] for it in g["items"]))
        assert any(it["id"] == found[3]["id"] for it in a_group["items"]), "A and D must be clustered together!"
        assert not any(it["id"] == found[2]["id"] for it in a_group["items"]), "A and C must NOT be clustered together!"
        print("4. Average-Linkage clustering OK:", [(g["name"], len(g["items"])) for g in groups])

        tx = execute_move(groups, str(tmp), None)
        assert tx["moved_count"] == 4
        assert (tmp / "Folder 1").exists() and (tmp / "Folder 2").exists()
        print(f"5. Move OK: moved {tx['moved_count']} files")

        undone = undo_transaction(tx["id"])
        assert undone["restored_count"] == 4
        assert f1.exists() and f2.exists() and f3.exists() and f4.exists()
        assert not (tmp / "Folder 1").exists()
        print(f"6. Undo OK: restored {undone['restored_count']} files and cleaned empty folders")

        # 7. Kiem thu luu giu Data Input, phien lam viec gan nhat va recluster sau khi khoi dong lai
        sess_tmp = tmp / "session_data"
        sess_tmp.mkdir()
        orig_paths = (
            session_store.DATA_DIR,
            session_store.SESSION_FILE,
            session_store.RAW_ITEMS_FILE,
            session_store.EMBEDDINGS_FILE,
        )
        orig_jobs = dict(backend_main.SCAN_JOBS)
        try:
            session_store.DATA_DIR = sess_tmp
            session_store.SESSION_FILE = sess_tmp / "last_session.json"
            session_store.RAW_ITEMS_FILE = sess_tmp / "last_scan_raw.json"
            session_store.EMBEDDINGS_FILE = sess_tmp / "last_scan_embeddings.npz"

            saved = session_store.save_session(
                {
                    "source_dir": str(tmp),
                    "output_dir": str(tmp / "out"),
                    "similarity": 0.40,
                    "job_id": "job_test_1",
                    "groups": groups,
                    "active_group_id": "folder_1",
                }
            )
            assert saved["source_dir"] == str(tmp)
            assert saved["similarity"] == 0.40

            loaded = session_store.load_session()
            assert loaded["output_dir"] == str(tmp / "out")
            assert loaded["active_group_id"] == "folder_1"

            session_store.save_raw_scan("job_test_1", str(tmp), mock_items)
            assert session_store.has_raw_scan("job_test_1") is True
            raw_loaded = session_store.load_raw_scan("job_test_1")
            assert raw_loaded is not None and len(raw_loaded["raw_items"]) == 4
            assert np.allclose(raw_loaded["raw_items"][0]["embedding"], eA)
            assert np.allclose(raw_loaded["raw_items"][0]["frame_embeddings"], eA[None, :])

            # Gia lap tat app va mo lai (SCAN_JOBS rong) roi goi /api/session/latest va /api/session/recluster
            backend_main.SCAN_JOBS.clear()
            latest = backend_main.get_latest_session()
            assert latest["source_dir"] == str(tmp)
            assert latest["has_raw_scan"] is True

            post_res = backend_main.update_latest_session(
                backend_main.SessionSaveRequest(
                    source_dir=str(tmp),
                    output_dir=str(tmp / "out_2"),
                    similarity=0.50,
                    job_id="job_test_1",
                )
            )
            assert post_res["ok"] is True
            assert post_res["session"]["output_dir"] == str(tmp / "out_2")

            reclustered = backend_main.recluster(
                backend_main.ReclusterRequest(job_id="job_test_1", similarity_threshold=0.40)
            )
            assert len([g for g in reclustered["groups"] if not g["is_dont_sure"]]) >= 2

            session_store.clear_raw_scan()
            assert session_store.has_raw_scan("job_test_1") is False
            print("7. Session persistence & restart recluster OK!")
        finally:
            (
                session_store.DATA_DIR,
                session_store.SESSION_FILE,
                session_store.RAW_ITEMS_FILE,
                session_store.EMBEDDINGS_FILE,
            ) = orig_paths
            backend_main.SCAN_JOBS.clear()
            backend_main.SCAN_JOBS.update(orig_jobs)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        hist_path = ROOT_DIR / "backend" / "data" / "history.json"
        if hist_path.exists():
            hist_path.unlink()

    print("ALL BACKEND TESTS PASSED!")


if __name__ == "__main__":
    main()
