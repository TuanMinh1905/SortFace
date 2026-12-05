/**
 * Noi dung Quy tac va Huong dan su dung hien thi truc tiep tren giao dien Web/Electron.
 * Moi Tab va moi Container lon deu co mot muc rieng tai day.
 * Khi thay doi logic cua Tab/Container nao, PHAI cap nhat noi dung tuong ung tai file nay.
 */

export const RULES_CONTENT = {
  tab_workspace: {
    title: "Tab: Phân loại & Xem trước",
    purpose:
      "Đây là khu vực làm việc chính của SortFace. Bạn dán đường dẫn thư mục chứa ảnh/video, để AI phân tích khuôn mặt, xem trước kết quả gom nhóm, chỉnh sửa lại nếu cần rồi mới thực hiện Di chuyển (Move) file thật trên ổ cứng.",
    rules: [
      "Hệ thống tự động quét tất cả ảnh và video trong thư mục nguồn, bao gồm cả các thư mục con bên trong.",
      "Hệ thống dùng mô hình AI chuyên dụng SCRFD 10G + ArcFace ResNet50 (512 chiều) kết hợp thuật toán Average-Linkage và theo dõi danh tính xuyên suốt video để nhận diện chính xác cả ảnh/video có makeup, ánh sáng yếu hoặc filter.",
      "Bộ lọc nới lỏng thông minh: mặt hơi nghiêng hoặc hơi mờ vẫn được nhận diện thay vì bị loại oan sang DontSure.",
      "Ảnh/video có đúng 1 danh tính chính rõ ràng sẽ được gom vào Folder 1, Folder 2, Folder 3...",
      "Quy tắc nhiều người trong video: chỉ đẩy vào DontSure khi người thứ 2 xuất hiện thường xuyên (ít nhất 3 khung hình, chiếm từ 25% số khung hình có mặt và kích thước đủ lớn), giúp tránh trường hợp người đi ngang qua hoặc ảnh nền làm hỏng video 1 người.",
      "Mọi trường hợp thực sự có nhiều người, không tìm thấy khuôn mặt nào, hoặc mặt quay ngang hoàn toàn sẽ được gom vào thư mục DontSure.",
      "File gốc CHƯA bị thay đổi gì trong bước Quét và Xem trước. Chỉ khi bạn bấm 'Thực thi Di chuyển (Move)' và xác nhận đủ 2 lần thì file mới được di chuyển thật.",
      "Hệ thống luôn tự động lưu giữ Data Input gần nhất (thư mục nguồn, thư mục đích, độ khắt khe) và toàn bộ phiên làm việc gần nhất. Khi tắt ứng dụng và mở lại, dữ liệu sẽ tự động được khôi phục nguyên vẹn (chỉ xóa danh sách xem trước khi bạn bấm nút Làm mới phiên làm việc).",
    ],
    steps: [
      "Bước 1: Dán đường dẫn thư mục nguồn (hoặc bấm Chọn thư mục / Ctrl+O) ở Khung trái.",
      "Bước 2: Bấm 'Bắt đầu quét' (hoặc Ctrl+Enter) và chờ AI phân tích xong.",
      "Bước 3: Xem từng nhóm ở Khung giữa. Nếu AI tách nhầm 1 người thành 2 nhóm -> tick chọn 2 nhóm ở Khung trái rồi bấm 'Gộp nhóm'. Nếu có ảnh sai -> đẩy sang nhóm khác hoặc bấm phím D để chuyển vào DontSure.",
      "Bước 4: Kiểm tra ảnh/video chi tiết ở Khung phải, đổi tên thư mục nếu muốn (F2), sau đó bấm 'Thực thi Di chuyển (Move)' và xác nhận 2 lần.",
    ],
  },

  tab_history: {
    title: "Tab: Lịch sử & Hoàn tác (Undo)",
    purpose:
      "Lưu lại toàn bộ các lần Di chuyển (Move) đã thực hiện, giúp bạn tra cứu file nào đã đi đâu và có thể Hoàn tác (Undo) trả toàn bộ file về đúng vị trí ban đầu chỉ bằng 1 thao tác.",
    rules: [
      "Mỗi lần thực thi Move thành công đều được lưu thành 1 phiên lịch sử (tối đa 50 phiên gần nhất).",
      "Khi bấm Hoàn tác (Undo), hệ thống sẽ yêu cầu xác nhận 2 lần trước khi trả toàn bộ file về đường dẫn cũ.",
      "Các thư mục rỗng do phiên Move đó tạo ra sẽ tự động được dọn sạch sau khi Hoàn tác.",
      "Mỗi phiên chỉ Hoàn tác được 1 lần để tránh xung đột dữ liệu.",
    ],
    steps: [
      "Bước 1: Mở tab 'Lịch sử & Hoàn tác' trên thanh điều hướng.",
      "Bước 2: Xem danh sách các lần Move (thời gian, số file đã chuyển, đường dẫn đích).",
      "Bước 3: Bấm 'Xem chi tiết' để kiểm tra từng file đã chuyển, hoặc 'Mở thư mục' để mở ngay trên Windows Explorer.",
      "Bước 4: Nếu muốn trả lại như cũ, bấm 'Hoàn tác (Undo)' (hoặc Ctrl+Z) và xác nhận đủ 2 bước.",
    ],
  },

  container_left: {
    title: "Khung trái: Điều khiển & Danh sách nhóm",
    purpose:
      "Nơi nhập đường dẫn thư mục, điều chỉnh độ khắt khe khi gom mặt, theo dõi tiến trình quét và quản lý danh sách các thư mục kết quả (Folder 1, Folder 2..., DontSure).",
    rules: [
      "Thư mục đích (Output): Nếu để trống, các thư mục kết quả sẽ được tạo NGAY BÊN TRONG thư mục nguồn.",
      "Thanh trượt 'Độ khắt khe gom mặt' (mặc định 0.40, dải 0.25 - 0.60): nếu cùng 1 người bị tách thành 2 folder -> kéo xuống 0.33 - 0.37; nếu 2 người khác nhau bị gộp nhầm -> kéo lên 0.45 - 0.50, sau đó bấm 'Gom lại ngay' mà không cần quét lại video.",
      "Gợi ý gộp thông minh: ngay bên dưới các folder gần giống nhau sẽ hiện dòng 'Có thể là cùng người với...' kèm nút Gộp 1 chạm (có xác nhận 2 lần).",
      "Gộp nhóm: Tick vào ô vuông bên cạnh từ 2 nhóm trở lên để bật nút 'Gộp nhóm' (yêu cầu xác nhận 2 lần).",
      "Kéo thanh ngăn bên phải khung này để phóng to hoặc thu nhỏ độ rộng theo ý thích.",
      "Tự động lưu giữ Data Input & Phiên gần nhất: Mọi ô nhập và kết quả xem trước đều được lưu tự động xuống ổ cứng, giúp mở lại app là tiếp tục làm việc ngay mà không phải nhập lại từ đầu.",
    ],
    steps: [
      "Nhập/chọn thư mục nguồn -> (Tùy chọn) nhập thư mục đích.",
      "Bấm 'Bắt đầu quét' (Ctrl+Enter).",
      "Bấm vào từng nhóm trong danh sách để xem các file bên trong ở Khung giữa.",
      "Có thể kéo thả file từ Khung giữa thả trực tiếp vào tên nhóm ở Khung trái để chuyển nhóm nhanh.",
    ],
  },

  container_center: {
    title: "Khung giữa: Lưới xem trước Ảnh & Video",
    purpose:
      "Hiển thị toàn bộ ảnh và video nằm trong nhóm bạn đang chọn, cho phép chọn nhiều file cùng lúc để chuyển nhóm hoặc đẩy nhanh sang DontSure.",
    rules: [
      "Bấm vào 1 file để xem chi tiết ở Khung phải. Giữ Ctrl + Click (hoặc bấm ô chọn góc trên trái) để chọn nhiều file.",
      "Phím tắt Ctrl+A chọn toàn bộ file trong nhóm đang xem; phím Esc bỏ chọn.",
      "Phím D đẩy ngay tất cả file đang chọn vào thư mục DontSure.",
      "Hỗ trợ kéo thả (Drag & Drop) file sang các nhóm ở Khung trái.",
    ],
    steps: [
      "Chọn một nhóm ở Khung trái để nạp danh sách file vào đây.",
      "Dùng thanh công cụ phía trên để Đổi tên nhóm (F2), Chọn tất cả (Ctrl+A), Chuyển file sang nhóm khác hoặc Đẩy sang DontSure (D).",
      "Bấm đúp hoặc bấm Space để xem nhanh ảnh lớn / phát video ở Khung phải.",
    ],
  },

  container_right: {
    title: "Khung phải: Xem chi tiết & Thực thi Move",
    purpose:
      "Phóng to ảnh, phát thử video trực tiếp trong app để kiểm chứng khuôn mặt, xem lý do file rơi vào DontSure, và là nơi bấm nút 'Thực thi Di chuyển (Move)' cuối cùng.",
    rules: [
      "Video hỗ trợ tua, phát/tạm dừng trực tiếp (phím Space) mà không cần mở phần mềm ngoài.",
      "Với các file trong DontSure, khung này sẽ hiển thị rõ lý do (VD: có nhiều người, không thấy mặt, mặt bị mờ...).",
      "Nút 'Thực thi Di chuyển (Move)' sẽ di chuyển trực tiếp file gốc (không copy) để tiết kiệm ổ cứng, và LUÔN yêu cầu xác nhận 2 lần.",
      "Nếu trùng tên file ở thư mục đích, hệ thống tự thêm hậu tố (_1, _2...) chứ không bao giờ ghi đè làm mất file.",
    ],
    steps: [
      "Bấm vào bất kỳ ảnh/video nào ở Khung giữa để xem rõ tại đây.",
      "Kiểm tra thông tin độ tin cậy và lý do phân loại.",
      "Khi đã hài lòng với toàn bộ các nhóm, bấm 'Thực thi Di chuyển (Move)' ở cuối khung và xác nhận 2 lần.",
      "Sau khi Move xong, bạn có thể bấm 'Mở thư mục kết quả' để kiểm tra ngay trên Windows.",
    ],
  },

  container_history: {
    title: "Khung Lịch sử Di chuyển",
    purpose:
      "Hiển thị danh sách chi tiết từng phiên Move đã chạy và cung cấp nút Hoàn tác (Undo) an toàn.",
    rules: [
      "Trạng thái 'Đã di chuyển': có thể bấm Hoàn tác để đưa file về vị trí gốc.",
      "Trạng thái 'Đã hoàn tác': các file của phiên này đã được trả về vị trí cũ.",
      "Mọi thao tác Hoàn tác đều đi qua hộp thoại xác nhận 2 lần.",
    ],
    steps: [
      "Bấm 'Làm mới' nếu cần cập nhật danh sách.",
      "Bấm 'Chi tiết file' trên một phiên để xem đường dẫn cũ -> đường dẫn mới.",
      "Bấm 'Hoàn tác (Undo)' nếu muốn phục hồi lại hiện trạng trước khi Move.",
    ],
  },
};

