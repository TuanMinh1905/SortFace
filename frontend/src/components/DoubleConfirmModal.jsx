import React, { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, X } from "lucide-react";

/**
 * Hop thoai xac nhan 2 lan cho moi thay doi quan trong:
 * - Buoc 1: Hien tom tat thay doi va nut OK.
 * - Buoc 2: Hoi lai lan nua "Ban co chac chan muon thay doi khong?" de tranh bam nham.
 */
export function DoubleConfirmModal({
  open,
  title,
  description,
  details = [],
  confirmLabel = "OK, Tiếp tục",
  finalLabel = "Xác nhận thực hiện",
  danger = false,
  onConfirm,
  onCancel,
}) {
  const [step, setStep] = useState(1);

  useEffect(() => {
    if (open) setStep(1);
  }, [open]);

  if (!open) return null;

  return (
    <div className="modal-backdrop" onClick={onCancel}>
      <div className="modal-card confirm-modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div className="confirm-title-row">
            {step === 2 || danger ? (
              <AlertTriangle size={20} className="text-warning" />
            ) : (
              <CheckCircle2 size={20} className="text-accent" />
            )}
            <h3>{step === 1 ? title : "Xác nhận lần 2"}</h3>
          </div>
          <button type="button" className="icon-btn" onClick={onCancel} aria-label="Đóng">
            <X size={18} />
          </button>
        </div>

        <div className="modal-body">
          {step === 1 ? (
            <>
              <p className="confirm-desc">{description}</p>
              {details.length > 0 && (
                <ul className="confirm-details">
                  {details.map((line, i) => (
                    <li key={i}>{line}</li>
                  ))}
                </ul>
              )}
            </>
          ) : (
            <div className="confirm-step2-box">
              <p className="confirm-step2-question">
                Bạn có chắc chắn muốn thực hiện thay đổi này không?
              </p>
              <p className="confirm-step2-sub">{description}</p>
            </div>
          )}
        </div>

        <div className="modal-footer">
          {step === 1 ? (
            <>
              <button type="button" className="btn btn-ghost" onClick={onCancel}>
                Hủy
              </button>
              <button
                type="button"
                className={`btn ${danger ? "btn-warning" : "btn-primary"}`}
                onClick={() => setStep(2)}
              >
                {confirmLabel}
              </button>
            </>
          ) : (
            <>
              <button type="button" className="btn btn-ghost" onClick={() => setStep(1)}>
                Quay lại
              </button>
              <button
                type="button"
                className={`btn ${danger ? "btn-danger" : "btn-primary"}`}
                onClick={() => {
                  onConfirm?.();
                }}
              >
                {finalLabel}
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

