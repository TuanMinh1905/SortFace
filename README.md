# SortFace

Ứng dụng Desktop (Electron + React + Python OpenCV YuNet/SFace) giúp quét thư mục ảnh & video (bao gồm cả thư mục con), phân tích khuôn mặt và gom nhóm thành các thư mục `Folder 1`, `Folder 2`, ... và `DontSure`.

## Tính năng chính
- **Quét đệ quy ảnh & video**: Dán đường dẫn thư mục hoặc chọn trực tiếp từ Windows.
- **Quy ước phân loại rõ ràng**:
  - Đúng 1 khuôn mặt rõ ràng -> gom theo từng người (`Folder 1`, `Folder 2`, ...).
  - Nhiều người, không có khuôn mặt, hoặc mặt mờ/khó chắc -> gom hết vào `DontSure`.
- **Xem trước & Chỉnh sửa trước khi Di chuyển (Move)**:
  - Xem lưới ảnh/video, phóng to ảnh, phát thử video ngay trong app.
  - Kéo thả file giữa các nhóm, gộp nhóm, đổi tên thư mục, gom lại tức thì theo độ khắt khe.
- **An toàn tuyệt đối**:
  - Mọi thay đổi quan trọng đều có **xác nhận 2 lần**.
  - Lưu lịch sử đầy đủ và hỗ trợ **Hoàn tác (Undo)** trả file về đúng vị trí ban đầu.
- **Giao diện linh hoạt**:
  - 3 khung lớn có thể kéo giãn độ rộng tự do và tự co giãn Responsive.
  - Nút **Quy tắc & Hướng dẫn** nhỏ gọn đặt ngay trên từng Tab và từng Khung.
  - Hỗ trợ đầy đủ phím tắt phổ biến (`Ctrl+O`, `Ctrl+Enter`, `Ctrl+A`, `Ctrl+Z`, `Space`, `F2`, `D`, `Esc`, `?`).

## Cách chạy ứng dụng
1. Mở nhanh bằng cách bấm đúp file `start-sortface.bat`, hoặc chạy lệnh:
   ```bash
   npm start
   ```
2. Nếu muốn chạy chế độ phát triển (Web + Backend tách riêng):
   - Terminal 1: `npm run dev:backend`
   - Terminal 2: `npm run dev:frontend`
   - Mở trình duyệt tại `http://localhost:5173`

