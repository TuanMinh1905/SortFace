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

## 2. Cau truc thu muc chinh
- `.agent/`
  - `SUMMARY.md`: File tom tat nay.
  - `rules/workflow-rules.md`: 4 quy tac bat buoc sau moi task (Auto Push commit tieng Viet khong icon + bao ve comment, cap nhat Summary, cap nhat Quy tac tren UI, cap nhat Rule code).
  - `rules/code-rules.md`: Chuan kien truc, UI/UX va xu ly file an toan.
- `backend/`
  - `main.py`: FastAPI server (port `8765`), cung cap API quet nen (`/api/scan/start`, `/api/scan/status/{job_id}`, `/api/scan/cancel/{job_id}`), gom lai tuc thi (`/api/session/recluster`), phat media & anh thu nho (`/api/media/file`, `/api/media/thumb/{thumb_id}`), thuc thi Move (`/api/execute/move`), lich su & Undo (`/api/history`, `/api/history/{tx_id}/undo`), mo Windows Explorer (`/api/open-folder`).
  - `services/model_manager.py`: Tu dong tai va kiem tra 2 mo hinh ONNX (`face_detection_yunet_2023mar.onnx` va `w600k_r50.onnx` - ArcFace ResNet50 512 chieu) vao `backend/models/`.
  - `services/face_engine.py`: Nhan dien khuon mat (OpenCV YuNet 5-point landmarks + ArcFace ResNet50 512-D qua ONNX Runtime), loc goc mat nhin thang (frontalness), loc mo bang Laplacian, chon top 5 khung hinh sach nhat trong video, va gom nhom bang **Complete-Linkage (Kiem tra cheo chat)** triet tieu hieu ung qua cau tuyet (nguong mac dinh `0.46`, dai thanh truot `0.34 - 0.68`).
  - `services/file_ops.py`: Thuc thi Move an toan, luu lich su va Undo.
  - `test_smoke.py`: Bo kiem thu tu dong end-to-end.
- `frontend/`
  - `src/App.jsx`: Giao dien 3 khung co the keo gian do rong (`resizer`) + Responsive (< 980px chuyen thanh thanh chon khung), ho tro keo tha file, xac nhan 2 lan, phim tat.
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
- Chay kiem thu Backend: `.\.venv\Scripts\python.exe backend\test_smoke.py`.
- Build giao dien: `npm run build:frontend`.

## 4. Trang thai hien tai
- Phien ban 2.0: Da nang cap len ArcFace ResNet50 (512-D) + loc goc mat nhin thang + gom nhom Complete-Linkage chong gop nham; da cap nhat Quy tac tren giao dien, build Frontend, kiem thu pass toan bo Backend va push len `https://github.com/TuanMinh1905/SortFace.git` (nhanh `main`).
