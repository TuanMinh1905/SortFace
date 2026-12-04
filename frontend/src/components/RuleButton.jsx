import React, { useState } from "react";
import { HelpCircle, X } from "lucide-react";
import { RULES_CONTENT } from "../data/rulesContent";

export function RuleButton({ ruleKey, compact = false }) {
  const [open, setOpen] = useState(false);
  const content = RULES_CONTENT[ruleKey];
  if (!content) return null;

  return (
    <>
      <button
        type="button"
        className={`rule-btn ${compact ? "rule-btn-compact" : ""}`}
        title={`Xem quy tắc & hướng dẫn: ${content.title}`}
        onClick={(e) => {
          e.stopPropagation();
          setOpen(true);
        }}
      >
        <HelpCircle size={14} />
        {!compact && <span>Quy tắc</span>}
      </button>

      {open && (
        <div className="modal-backdrop" onClick={() => setOpen(false)}>
          <div className="modal-card rule-modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div>
                <span className="badge-info">Quy tắc & Hướng dẫn</span>
                <h3>{content.title}</h3>
              </div>
              <button type="button" className="icon-btn" onClick={() => setOpen(false)} aria-label="Đóng">
                <X size={18} />
              </button>
            </div>

            <div className="modal-body rule-body">
              <section className="rule-section">
                <h4>Mục đích</h4>
                <p>{content.purpose}</p>
              </section>

              <section className="rule-section">
                <h4>Quy tắc & Quy ước hoạt động</h4>
                <ul>
                  {content.rules.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </section>

              <section className="rule-section">
                <h4>Các bước sử dụng chính xác</h4>
                <ol>
                  {content.steps.map((step, idx) => (
                    <li key={idx}>{step}</li>
                  ))}
                </ol>
              </section>
            </div>

            <div className="modal-footer">
              <button type="button" className="btn btn-primary" onClick={() => setOpen(false)}>
                Đã hiểu
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}

