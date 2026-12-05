# SortFace

Ứng dụng Desktop (Electron + React + Python OpenCV YuNet + ArcFace ResNet50 512-D) giúp quét thư mục ảnh & video (bao gồm cả thư mục con), phân tích khuôn mặt và gom nhóm thành các thư mục `Folder 1`, `Folder 2`, ... và `DontSure`.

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
- **Lưu giữ phiên làm việc gần nhất**: Tự động lưu lại Data Input (thư mục nguồn, thư mục đích, độ khắt khe) và toàn bộ danh sách nhóm xem trước để khi tắt app và mở lại vẫn tiếp tục làm việc mà không phải nhập lại từ đầu.
- **Tài liệu hệ thống (`doc/`)**: Tổng hợp kiến trúc tại `doc/SUMMARY.md` và ghi chú tại `doc/4Note/`.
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

