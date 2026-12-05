project_map.md : Ý nghĩa của structure và từng folder. Ví dụ như folder middelware này chứa những file gì, có tác dụng gì. Folder public này chứa gì có file gì. Hoặc cùng lắm là note luôn file nào trong folder đó nhưng nó quan trọng -> Sau này khỏi cần bấm vô từng file để hiểu

---

## Bản đồ thư mục - SortFace

- **`doc/`**: Nơi tập trung tài liệu hệ thống, file tóm tắt và ghi chú dự án.
  - `SUMMARY.md`: Tóm tắt kiến trúc, quy ước nghiệp vụ, luồng dữ liệu và trạng thái hiện tại của toàn hệ thống.
  - `4Note/`: Chứa 4 file ghi chú (`concepts.md`, `dev_notes.md`, `pipeline-drawio.txt`, `project_map.md`).
- **`.agent/`**: Quy chuẩn làm việc cho AI/Developer.
  - `rules/workflow-rules.md`: 4 quy tắc bắt buộc sau mỗi task (Auto Push commit tiếng Việt, cập nhật `doc/SUMMARY.md`, cập nhật UI Rules, cập nhật Code Rules).
  - `rules/code-rules.md`: Quy chuẩn kiến trúc, UI/UX, an toàn dữ liệu và lưu phiên.
- **`backend/`**: Python FastAPI local server xử lý AI nhận diện khuôn mặt và thao tác file.
  - `main.py`: Khai báo các endpoint FastAPI (`/api/scan/*`, `/api/session/latest`, `/api/session/recluster`, `/api/execute/move`, `/api/history*`, `/api/media/*`, `/api/open-folder`).
  - `services/face_engine.py`: Pipeline YuNet + ArcFace ResNet50 512-D, lọc góc mặt/độ nét, trích xuất top frame video và gom nhóm Complete-Linkage.
  - `services/model_manager.py`: Tự động tải và xác thực các file model `.onnx` vào `backend/models/`.
  - `services/file_ops.py`: Thực thi Di chuyển (Move) an toàn không ghi đè, lưu lịch sử `history.json` và Hoàn tác (Undo).
  - `services/session_store.py`: Lưu trữ & khôi phục Data Input và phiên làm việc gần nhất (`last_session.json`, `last_scan_raw.json`, `last_scan_embeddings.npz`).
  - `test_smoke.py`: Script kiểm thử tự động end-to-end cho Backend.
- **`frontend/`**: Giao diện Web (React + Vite) chạy độc lập hoặc bên trong Electron.
  - `src/App.jsx`: Giao diện 3 khung kéo giãn + Responsive, quản lý luồng quét, kéo thả, xem chi tiết, xác nhận 2 bước, tự động lưu/khôi phục phiên.
  - `src/api/client.js`: Tập trung toàn bộ hàm gọi HTTP tới FastAPI backend.
  - `src/data/rulesContent.js`: Nội dung Quy tắc & Hướng dẫn hiển thị qua `RuleButton` trên từng Tab và Container.
  - `src/components/`: Các UI component (`DoubleConfirmModal.jsx`, `HistoryTab.jsx`, `RuleButton.jsx`, `ShortcutsModal.jsx`).
  - `src/hooks/useKeyboardShortcuts.js`: Xử lý phím tắt toàn ứng dụng.
- **`electron/`**: Vỏ ứng dụng Desktop Windows.
  - `main.js` & `preload.js`: Tự động khởi chạy FastAPI backend, mở hộp thoại chọn thư mục Windows (`dialog:selectFolder`), và tắt backend khi đóng app.

