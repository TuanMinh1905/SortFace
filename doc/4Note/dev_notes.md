dev_notes.md : Lưu những thứ linh tinh khi phát hiện ra, như gh auth login

---

## Ghi chú phát triển - SortFace

- **Môi trường Python**: Dùng `.venv\Scripts\python.exe` (Python 3.13) để chạy backend và test (`.\.venv\Scripts\python.exe backend\test_smoke.py`).
- **Cổng mạng local**:
  - Backend FastAPI chạy tại `http://127.0.0.1:8765`.
  - Frontend Vite dev server chạy tại `http://localhost:5173`.
- **Dữ liệu runtime (`backend/data/`)**: Đã được cấu hình trong `.gitignore` (chứa `history.json`, `thumbs/`, `last_session.json`, `last_scan_raw.json`, `last_scan_embeddings.npz`) nên không bị commit nhầm lên GitHub.
- **Lưu file `.npz` bằng NumPy**: Khi dùng `np.savez_compressed` với file tạm để atomic replace (`os.replace`), phải mở file handle nhị phân `with open(tmp_path, "wb") as f:` vì nếu truyền string path không có đuôi `.npz`, NumPy sẽ tự động nối thêm `.npz`.
- **Mô hình AI (`backend/models/`)**: File `.onnx` tự động tải về ở lần chạy đầu tiên thông qua `model_manager.py` và cũng đã nằm trong `.gitignore`.
- **ONNX Runtime GPU (DirectML)**: Dùng `onnxruntime-directml` thay cho `onnxruntime` để chạy tăng tốc GPU DirectML trên Windows (không được cài cả hai gói cùng lúc vì sẽ xung đột DLL).

