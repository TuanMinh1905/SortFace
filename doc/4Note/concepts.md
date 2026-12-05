concepts.md : Lưu những khái niệm của riêng task đó. Ví dụ như v_teamplate là gì, v_shape là gì, middelware ở switch dog/cat là gì ?. Để khi nhìn lại có thể dễ search và hiểu workflow hơn

---

## Khái niệm cốt lõi - SortFace

- **YuNet (`face_detection_yunet_2023mar.onnx`)**: Mô hình phát hiện khuôn mặt của OpenCV, trả về bounding box + 5 điểm landmark (mắt phải, mắt trái, đầu mũi, khóe miệng phải, khóe miệng trái) và độ tin cậy (`score`).
- **ArcFace ResNet50 512-D (`w600k_r50.onnx`)**: Mô hình trích xuất đặc trưng khuôn mặt thành vector chuẩn hóa 512 chiều trên mặt cầu đơn vị (L2-normalized), giúp so sánh danh tính bằng tích vô hướng (cosine similarity).
- **Frontalness (`_frontalness_score`)**: Điểm đánh giá độ nhìn thẳng dựa trên tỷ lệ đối xứng ngang (yaw) và độ nghiêng đầu (roll) từ 5 điểm landmark; mặt quay ngang quá mạnh (`yaw_ratio < 0.22`) hoặc nghiêng quá `40°` sẽ bị đẩy vào `DontSure`.
- **Laplacian Sharpness (`_laplacian_sharpness`)**: Đo độ nét vùng mặt bằng phương sai bộ lọc Laplacian (`cv2.Laplacian(...).var()`) để loại bỏ ảnh/khung hình bị mờ nhòe.
- **Complete-Linkage Clustering (`cluster_items`)**: Thuật toán gom cụm kiểm tra chéo chặt (`min similarity` giữa mọi cặp trong hai cụm phải >= `similarity_threshold`), triệt tiêu hiệu ứng "quả cầu tuyết" hút nhầm người khác nhau vào cùng một thư mục.
- **DontSure**: Thư mục quy ước chứa tất cả ảnh/video có từ 2 khuôn mặt trở lên, không có khuôn mặt, mặt mờ hoặc AI không đủ tự tin để gom nhóm.
- **Session Persistence (`session_store.py`)**: Cơ chế lưu nguyên trạng Data Input (`source_dir`, `output_dir`, `similarity`), danh sách nhóm xem trước (`last_session.json`) và raw embedding (`last_scan_raw.json`, `last_scan_embeddings.npz`) bằng atomic write để khi tắt/mở lại app vẫn tiếp tục phiên làm việc gần nhất và dùng lại được nút "Gom lại ngay theo thanh trượt".

