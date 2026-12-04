import React from "react";
import { Keyboard, X } from "lucide-react";

const SHORTCUTS = [
  { keys: "Ctrl + O", desc: "Chọn thư mục nguồn (hoặc nhảy vào ô dán đường dẫn)" },
  { keys: "Ctrl + Enter", desc: "Bắt đầu quét thư mục" },
  { keys: "Ctrl + A", desc: "Chọn tất cả ảnh/video trong nhóm đang xem" },
  { keys: "Ctrl + Z", desc: "Hoàn tác (Undo) lần Di chuyển gần nhất" },
  { keys: "Space", desc: "Phát / Tạm dừng video đang xem ở Khung phải" },
  { keys: "F2", desc: "Đổi tên thư mục của nhóm đang chọn" },
  { keys: "D", desc: "Đẩy nhanh các file đang chọn sang thư mục DontSure" },
  { keys: "Esc", desc: "Bỏ chọn file hoặc đóng hộp thoại hiện tại" },
  { keys: "?", desc: "Mở bảng tra cứu phím tắt này" },
];

export function ShortcutsModal({ open, onClose }) {
  if (!open) return null;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card shortcuts-modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div className="confirm-title-row">
            <Keyboard size={18} className="text-accent" />
            <h3>Phím tắt trong ứng dụng</h3>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Đóng">
            <X size={18} />
          </button>
        </div>

        <div className="modal-body">
          <div className="shortcuts-list">
            {SHORTCUTS.map((s) => (
              <div key={s.keys} className="shortcut-row">
                <kbd>{s.keys}</kbd>
                <span>{s.desc}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="modal-footer">
          <button type="button" className="btn btn-primary" onClick={onClose}>
            Đóng
          </button>
        </div>
      </div>
    </div>
  );
}

