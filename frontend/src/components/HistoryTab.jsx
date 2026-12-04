import React, { useState } from "react";
import { ChevronDown, ChevronRight, FolderOpen, RefreshCw, RotateCcw } from "lucide-react";
import { RuleButton } from "./RuleButton";

export function HistoryTab({ history, loading, onRefresh, onRequestUndo, onOpenFolder }) {
  const [expandedId, setExpandedId] = useState(null);

  return (
    <div className="history-page">
      <div className="panel-header">
        <div className="panel-title-group">
          <h2>Lịch sử Di chuyển & Hoàn tác</h2>
          <RuleButton ruleKey="container_history" />
        </div>
        <button type="button" className="btn btn-ghost btn-sm" onClick={onRefresh} disabled={loading}>
          <RefreshCw size={14} className={loading ? "spin" : ""} />
          <span>Làm mới</span>
        </button>
      </div>

      <div className="history-content">
        {history.length === 0 ? (
          <div className="empty-state">
            <p>Chưa có phiên Di chuyển (Move) nào được thực hiện.</p>
            <span className="muted">
              Sau khi bạn quét và bấm &quot;Thực thi Di chuyển&quot; ở tab Phân loại, lịch sử sẽ hiển thị tại đây để bạn có thể Hoàn tác bất kỳ lúc nào.
            </span>
          </div>
        ) : (
          <div className="history-list">
            {history.map((tx) => {
              const isExpanded = expandedId === tx.id;
              return (
                <div key={tx.id} className={`history-card ${tx.undone ? "is-undone" : ""}`}>
                  <div className="history-card-top">
                    <div className="history-meta">
                      <div className="history-badges">
                        <span className={`status-pill ${tx.undone ? "pill-muted" : "pill-success"}`}>
                          {tx.undone ? "Đã hoàn tác" : "Đã di chuyển"}
                        </span>
                        <span className="muted">{tx.timestamp}</span>
                        <span className="muted">Mã phiên: {tx.id}</span>
                      </div>
                      <div className="history-paths">
                        <div>
                          <strong>Nguồn:</strong> <span>{tx.source_dir}</span>
                        </div>
                        <div>
                          <strong>Đích:</strong> <span>{tx.output_dir}</span>
                        </div>
                      </div>
                      <div className="history-stats">
                        Đã di chuyển <strong>{tx.moved_count}</strong> file
                        {tx.skipped_count > 0 ? ` (bỏ qua ${tx.skipped_count} file)` : ""}
                        {tx.undone_at ? ` — Hoàn tác lúc ${tx.undone_at}` : ""}
                      </div>
                    </div>

                    <div className="history-actions">
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        onClick={() => setExpandedId(isExpanded ? null : tx.id)}
                      >
                        {isExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                        <span>Chi tiết ({tx.items?.length || 0})</span>
                      </button>

                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        onClick={() => onOpenFolder(tx.output_dir)}
                      >
                        <FolderOpen size={14} />
                        <span>Mở thư mục</span>
                      </button>

                      {!tx.undone && tx.moved_count > 0 && (
                        <button
                          type="button"
                          className="btn btn-warning btn-sm"
                          onClick={() => onRequestUndo(tx)}
                        >
                          <RotateCcw size={14} />
                          <span>Hoàn tác (Undo)</span>
                        </button>
                      )}
                    </div>
                  </div>

                  {isExpanded && tx.items?.length > 0 && (
                    <div className="history-items-table">
                      {tx.items.map((item, idx) => (
                        <div key={idx} className="history-item-row">
                          <span className="badge-folder">{item.group_name}</span>
                          <span className="history-file-name">{item.name}</span>
                          <span className="muted history-file-dest" title={item.to}>
                            {item.to}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}

