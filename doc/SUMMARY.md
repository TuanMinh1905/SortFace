# Tom tat he thong SortFace (SUMMARY)

## 1. Muc tieu & Quy uoc nghiep vu
SortFace la ung dung Desktop (Electron + React + Python FastAPI chay local) dung de quet thu muc chua anh va video (tu dong quet de quy ca thu muc con), phan tich khuon mat va gom nhom thanh `Folder 1`, `Folder 2`, ... va `DontSure`.

- **Phan loai**:
  - Anh/video co dung 1 khuon mat ro rang -> gom theo tung nguoi (`Folder 1`, `Folder 2`, ...).
  - Tat ca truong hop dac biet (co tu 2 nguoi tro len, khong co khuon mat, mat bi mo hoac AI khong chac chan) -> gom het vao `DontSure`.
- **Di chuyen (Move) & An toan**:
  - Mac dinh tao cac thu muc ket qua ngay trong thu muc nguon (co o tuy chon doi thu muc dich).
  - Luon **Di chuyen (Move)** truc tiep de tiet kiem o cung, khong ghi de file trung ten (tu them hau to `_1`, `_2`...).
  - Luon co buoc **Xem truoc & Chinh sua** (keo tha file giua cac nhom, gop nhom, doi ten, gom lai tuc thi theo thanh truot do khat khe).
  - Moi thao tac thay doi quan trong (Move, Gop nhom, Doi ten, Hoan tac, Xoa phien) deu co **xac nhan 2 lan** (`DoubleConfirmModal`).
  - Luu lich su Move tai `backend/data/history.json` va ho tro **Hoan tac (Undo)** tra file ve dung vi tri ban dau, tu don thu muc rong.
- **Luu giu Data Input & Phien lam viec gan nhat**:
  - Tu dong luu va khoi phuc toan bo Data Input (`sourceDir`, `outputDir`, `similarity`) lan phien xem truoc gan nhat (`groups`, `activeGroupId`, `previewFileId`, `lastMoveResult`) va du lieu embedding (`last_scan_raw.json` + `last_scan_embeddings.npz`) qua `backend/services/session_store.py` + `localStorage`.
  - Khi tat app va mo lai, nguoi dung tiep tuc lam viec ngay tren phien cu (bao gom ca nut "Gom lai ngay theo thanh truot") ma khong phai nhap lai hay quet lai tu dau.

## 2. Cau truc thu muc chinh
- `doc/`
  - `SUMMARY.md`: File tom tat he thong nay (da chuyen tu `.agent/SUMMARY.md`).
  - `4Note/`: Noi luu ghi chu kien thuc, kinh nghiem phat trien, pipeline va ban do thu muc:
    - `concepts.md`: Khai niem rieng cua tung task va he thong.
    - `dev_notes.md`: Ghi chu linh tinh khi phat hien trong qua trinh dev.
    - `pipeline-drawio.txt`: Quy uoc va link so do pipeline Draw.io.
    - `project_map.md`: Ban do y nghia tung folder va file quan trong.
- `.agent/`
  - `rules/workflow-rules.md`: 4 quy tac bat buoc sau moi task (Auto Push commit tieng Viet khong icon + bao ve comment, cap nhat `doc/SUMMARY.md`, cap nhat Quy tac tren UI, cap nhat Rule code).
  - `rules/code-rules.md`: Chuan kien truc, UI/UX va xu ly file an toan.
- `backend/`
  - `main.py`: FastAPI server (port `8765`), cung cap API quet nen (`/api/scan/start`, `/api/scan/status/{job_id}`, `/api/scan/cancel/{job_id}`), gom lai tuc thi (`/api/session/recluster`), luu & khoi phuc phien gan nhat (`/api/session/latest` GET/POST), phat media & anh thu nho (`/api/media/file`, `/api/media/thumb/{thumb_id}`), thuc thi Move (`/api/execute/move`), lich su & Undo (`/api/history`, `/api/history/{tx_id}/undo`), mo Windows Explorer (`/api/open-folder`).
  - `services/model_manager.py`: Tu dong tai va kiem tra 2 mo hinh ONNX (`det_10g.onnx` - SCRFD 10G va `w600k_r50.onnx` - ArcFace ResNet50 512 chieu) vao `backend/models/`.
  - `services/face_engine.py`: Engine v3 su dung SCRFD 10G + can chinh Umeyama chuan InsightFace + ArcFace ResNet50 512-D (ket hop lat anh flip TTA, tang toc GPU qua `onnxruntime-directml`), bo loc noi long giu mat nghieng/mo, theo doi danh tinh xuyen suot video (gom nhom 24 frame trong video, chi tinh nhieu nguoi khi nguoi thu 2 xuat hien >= 3 frame, >= 25% so frame co mat va >= 50% dien tich), va gom nhom bang **Average-Linkage** ket hop prototype + top-3 frame similarity (nguong mac dinh `0.40`, dai thanh truot `0.25 - 0.60`), kem tao `merge_hints` (goi y gop folder).
  - `services/file_ops.py`: Thuc thi Move an toan, luu lich su va Undo.
  - `services/session_store.py`: Doc/ghi atomic phien lam viec gan nhat (`backend/data/last_session.json`, `engine_version: 3`) va du lieu raw scan + vector embedding + frame_embeddings (`last_scan_raw.json`, `last_scan_embeddings.npz`).
  - `test_smoke.py`: Bo kiem thu tu dong end-to-end (bao gom Average-Linkage, Move/Undo, luu/khoi phuc phien & recluster sau khoi dong lai).
  - `test_accuracy.py`: Bo kiem thu do chinh xac phan biet khuon mat qua cac bien the (lat ngang, tang sang, xoay 15 do, nen JPEG) va kiem tra toc do tren DirectML/CPU.
- `frontend/`
  - `src/App.jsx`: Giao dien 3 khung co the keo gian do rong (`resizer`) + Responsive (< 980px chuyen thanh thanh chon khung), ho tro keo tha file, xac nhan 2 lan, phim tat, tu dong luu va khoi phuc phien gan nhat.
  - `src/api/client.js`: Client goi FastAPI (`getLatestSession`, `saveLatestSession`, ...).
  - `src/data/rulesContent.js`: Noi dung Quy tac & Huong dan hien thi truc tiep tren tung Tab va tung Container qua nut `RuleButton`.
  - `src/components/DoubleConfirmModal.jsx`: Hop thoai xac nhan 2 buoc.
  - `src/components/RuleButton.jsx`: Nut Quy tac nho gon gan tren tung Tab va Container.
  - `src/components/HistoryTab.jsx`: Tab Lich su & Hoan tac.
  - `src/components/ShortcutsModal.jsx`: Bang tra cuu phim tat.
  - `src/hooks/useKeyboardShortcuts.js`: Quan ly phim tat (`Ctrl+O`, `Ctrl+Enter`, `Ctrl+A`, `Ctrl+Z`, `Space`, `F2`, `D`, `Esc`, `?`).
- `electron/`
  - `main.js` & `preload.js`: Tu dong khoi dong backend Python khi mo app, cung cap hop thoai chon thu muc Windows (`dialog:selectFolder`), va tat backend khi dong cua so.
- `start-sortface.bat`: File mo nhanh ung dung tren Windows.

## 3. Cach chay & Kiem thu
- Chay ung dung Electron: bam dup `start-sortface.bat` hoac chay `npm start`.
- Chay kiem thu Backend: `.\.venv\Scripts\python.exe backend\test_smoke.py` va `.\.venv\Scripts\python.exe backend\test_accuracy.py`.
- Build giao dien: `npm run build:frontend`.

## 4. Trang thai hien tai
- Phien ban 3.0: Da nang cap nhan dien len SCRFD 10G + can chinh Umeyama + ArcFace R50 512-D (flip TTA, chay GPU DirectML), noi long bo loc de giam bo sot video 1 nguoi, theo doi danh tinh trong video, gom nhom Average-Linkage (mac dinh `0.40`), bo sung "Goi y gop" tren giao dien, them `test_accuracy.py`, cap nhat Quy tac UI, build Frontend va kiem thu pass toan bo.

