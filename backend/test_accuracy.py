import shutil
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import cv2
import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.services.face_engine import FaceEngine

TEST_IMG_URL = "https://raw.githubusercontent.com/deepinsight/insightface/master/python-package/insightface/data/images/t1.jpg"


def _make_variants(crop_bgr: np.ndarray) -> list[np.ndarray]:
    h, w = crop_bgr.shape[:2]
    # 1. Lat ngang
    v_flip = cv2.flip(crop_bgr, 1)
    # 2. Tang sang +40
    v_bright = np.clip(crop_bgr.astype(np.int16) + 40, 0, 255).astype(np.uint8)
    # 3. Xoay 15 do
    M = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), 15.0, 1.0)
    v_rot = cv2.warpAffine(crop_bgr, M, (w, h), borderMode=cv2.BORDER_REPLICATE)
    # 4. Nen JPEG chat luong 30
    ok, buf = cv2.imencode(".jpg", crop_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 30])
    v_jpeg = cv2.imdecode(buf, cv2.IMREAD_COLOR) if ok else crop_bgr.copy()
    return [v_flip, v_bright, v_rot, v_jpeg]


def main():
    eng = FaceEngine()
    eng.load(progress_cb=lambda m: print(" ", m))
    print(f"Engine provider: {eng.provider}")

    tmp = Path(tempfile.mkdtemp(prefix="sortface_acc_"))
    try:
        img_path = tmp / "t1.jpg"
        req = urllib.request.Request(TEST_IMG_URL, headers={"User-Agent": "SortFaceTest/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp, open(img_path, "wb") as out:
            out.write(resp.read())

        bgr = cv2.imread(str(img_path))
        assert bgr is not None, "Khong doc duoc anh t1.jpg"

        # Test analyze_image tren anh nhieu nguoi -> phai ra dont_sure
        multi_res = eng.analyze_image(str(img_path), min_confidence=0.5)
        assert multi_res["status"] == "dont_sure", f"Expected dont_sure for group photo, got {multi_res}"
        print(f"analyze_image(t1.jpg) -> dont_sure OK ({multi_res['reason']})")

        # Test SCRFD detect tren t1.jpg
        t0 = time.perf_counter()
        faces = eng._detector.detect(bgr, thresh=0.5)
        dt_detect = time.perf_counter() - t0
        print(f"SCRFD detected {len(faces)} faces in {dt_detect*1000:.1f} ms")
        assert len(faces) >= 5, f"Expected >= 5 faces in t1.jpg, got {len(faces)}"

        # Sap xep tu trai qua phai cho de doc ma tran
        faces = sorted(faces, key=lambda f: float(f[0]))
        h_img, w_img = bgr.shape[:2]

        person_embs: list[list[np.ndarray]] = []
        total_embed_time = 0.0
        total_embed_calls = 0

        for idx, face in enumerate(faces):
            x, y, fw, fh = [float(v) for v in face[:4]]
            pad_x = fw * 0.60
            pad_y = fh * 0.60
            x1 = max(0, int(x - pad_x))
            y1 = max(0, int(y - pad_y))
            x2 = min(w_img, int(x + fw + pad_x))
            y2 = min(h_img, int(y + fh + pad_y))
            crop = bgr[y1:y2, x1:x2]

            variants = _make_variants(crop)
            embs_for_person: list[np.ndarray] = []
            for v in variants:
                t1 = time.perf_counter()
                det_v = eng._detector.detect(v, thresh=0.45)
                if len(det_v) == 0:
                    continue
                best_f = max(det_v, key=lambda r: float(r[2] * r[3]) * float(r[14]))
                emb = eng._extract_embedding(v, best_f)
                total_embed_time += time.perf_counter() - t1
                total_embed_calls += 1
                if emb is not None:
                    embs_for_person.append(emb)

            print(f"  Person {idx+1}: {len(embs_for_person)}/4 variant embeddings")
            if len(embs_for_person) >= 2:
                person_embs.append(embs_for_person)

        assert len(person_embs) >= 5, f"Expected >= 5 valid persons, got {len(person_embs)}"

        # Tinh trung binh sim cung nguoi va khac nguoi
        same_sims: list[float] = []
        diff_sims: list[float] = []

        num_p = len(person_embs)
        sim_matrix = np.zeros((num_p, num_p), dtype=np.float32)

        for i in range(num_p):
            for j in range(num_p):
                vals = [float(np.dot(a, b)) for ia, a in enumerate(person_embs[i]) for ib, b in enumerate(person_embs[j]) if (i != j or ia != ib)]
                mean_v = float(np.mean(vals)) if vals else 0.0
                sim_matrix[i, j] = mean_v
                if i == j:
                    same_sims.extend(vals)
                elif i < j:
                    diff_sims.extend(vals)

        avg_same = float(np.mean(same_sims))
        avg_diff = float(np.mean(diff_sims))
        avg_frame_ms = (total_embed_time / max(total_embed_calls, 1)) * 1000.0

        print("\nPairwise mean similarity matrix (persons x persons):")
        for row in sim_matrix:
            print("  " + "  ".join(f"{v:6.3f}" for v in row))

        print(f"\nMean same-person similarity : {avg_same:.4f} (target >= 0.55)")
        print(f"Mean diff-person similarity : {avg_diff:.4f} (target <= 0.25)")
        print(f"Average frame processing    : {avg_frame_ms:.1f} ms/frame (provider={eng.provider})")

        assert avg_same >= 0.55, f"Same-person sim too low: {avg_same:.4f}"
        assert avg_diff <= 0.25, f"Diff-person sim too high: {avg_diff:.4f}"
        print("ACCURACY TEST PASSED!")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
