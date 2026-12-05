# Rule Code cua Du an SortFace

## 1. Kien truc tong the
- `backend/`: Python FastAPI server xu ly quet thu muc, tach khung hinh video, nhan dien & gom nhom khuon mat (SCRFD 10G + ArcFace ResNet50 512-D qua ONNX Runtime DirectML + Average-Linkage), xem truoc media, thuc thi Move va luu lich su Undo.
- `frontend/`: Giao dien Web (React + Vite) hien dai, chay doc lap tren trinh duyet hoac ben trong cua so Electron.
- `electron/`: Lop boc Desktop App (Electron) tu dong khoi dong backend Python, mo cua so ung dung va cung cap hop thoai chon thu muc goc cua Windows.
- `doc/`: Noi chua `SUMMARY.md`, cac file tai lieu `.md` va thu muc ghi chu `doc/4Note/` (`concepts.md`, `dev_notes.md`, `pipeline-drawio.txt`, `project_map.md`).
- `.agent/`: Chua quy tac lam viec (`rules/workflow-rules.md`) va quy tac code (`rules/code-rules.md`).

## 2. Quy tac giao dien (UI/UX) bat buoc
- **Kich thuoc Container co the keo gian & Responsive**:
  - Giua cac Container lon (khung trai, khung giua, khung phai) PHAI co thanh keo (resize handle) cho phep keo gian do rong tu do.
  - Giao dien PHAI dap ung (Responsive): khi cua so nho lai, tu dong chuyen sang bo cuc gon gang (tab/xep chong) de khong bi vo khung.
- **Xac nhan 2 lan cho thao tac quan trong**:
  - Moi thao tac thay doi quan trong (Thuc thi Di chuyen file, Gop nhom, Hoan tac Move, Xoa phien lam viec, Doi ten nhom) PHAI di qua hop thoai `DoubleConfirmModal`.
  - Buoc 1: Hien tom tat thay doi va nut "Tiep tuc / OK".
  - Buoc 2: Hoi xac nhan lan nua ("Ban co chac chan muon thuc hien thay doi nay khong?") truoc khi thuc thi that.
- **Nut Quy tac & Huong dan ngay tren giao dien**:
  - Moi Tab va moi Container lon deu phai gan component `RuleButton` (nut nho gon) lien ket voi noi dung trong `frontend/src/data/rulesContent.js`.
- **Phim tat pho bien**:
  - Moi phim tat quan trong duoc quan ly tap trung tai `frontend/src/hooks/useKeyboardShortcuts.js` va khong kich hoat nham khi nguoi dung dang go chu trong o `input`/`textarea`.

## 3. Quy tac xu ly du lieu & An toan file
- **Quy uoc gom nhom**:
  - Anh/video co dung 1 nguoi ro rang va dat nguong tu tin -> gom vao `Folder 1`, `Folder 2`, ...
  - Anh/video co tu 2 nguoi tro len, khong co khuon mat, hoac mat mo/khong chac chan -> gom het vao `DontSure`.
- **Di chuyen (Move) an toan**:
  - Khong ghi de file trung ten: neu trung ten o thu muc dich, tu dong them hau to (`_1`, `_2`...).
  - **Moi lan Move thanh cong PHAI ghi lai ban do duong dan `(source -> destination)` vao lich su (`backend/data/history.json`) de nut Hoan tac (Undo) co the tra file ve dung vi tri cu.**
- **Luu giu Data Input & Phien lam viec gan nhat**:
  - Moi Data Input (`sourceDir`, `outputDir`, `similarity`) va trang thai phien xem truoc gan nhat (`groups`, `activeGroupId`, `previewFileId`, `lastMoveResult`) PHAI duoc luu dong bo qua `backend/services/session_store.py` (ghi file atomic) va `localStorage` de khoi phuc ngay khi mo lai ung dung.
  - Khong ghi de du lieu phien da luu truoc khi Frontend hoan tat nap phien gan nhat (`sessionHydrated`).
- **Bao ve comment**:
  - Giu nguyen moi comment cua nguoi dung; chi them comment giai thich o cac doan logic phuc tap.

## 4. Quy tac ma nguon
- Tach biet ro logic goi API (`frontend/src/api/client.js`), du lieu quy tac (`frontend/src/data/rulesContent.js`), component giao dien (`frontend/src/components/`) va xu ly AI (`backend/services/`).
- Moi thay doi loi nhan dien phai chay pass `test_smoke.py` va `test_accuracy.py`.
- Khong dung thu vien nang ne khong can thiet; uu tien do on dinh tren Windows (Python 3.13 + Node 22).

