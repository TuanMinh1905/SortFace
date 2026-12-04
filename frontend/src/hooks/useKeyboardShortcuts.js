import { useEffect } from "react";

export function useKeyboardShortcuts(handlers) {
  useEffect(() => {
    const onKeyDown = (e) => {
      const tag = (e.target?.tagName || "").toLowerCase();
      const isInput = tag === "input" || tag === "textarea" || tag === "select" || e.target?.isContentEditable;

      if (e.key === "Escape") {
        handlers.onEscape?.();
        return;
      }

      if (e.ctrlKey && e.key === "Enter") {
        e.preventDefault();
        handlers.onStartScan?.();
        return;
      }

      if (e.ctrlKey && e.key.toLowerCase() === "o") {
        e.preventDefault();
        handlers.onOpenFolder?.();
        return;
      }

      if (isInput) return;

      if (e.ctrlKey && e.key.toLowerCase() === "a") {
        e.preventDefault();
        handlers.onSelectAll?.();
        return;
      }

      if (e.ctrlKey && e.key.toLowerCase() === "z") {
        e.preventDefault();
        handlers.onUndo?.();
        return;
      }

      if (e.key === "F2") {
        e.preventDefault();
        handlers.onRenameGroup?.();
        return;
      }

      if (e.key === " " || e.code === "Space") {
        e.preventDefault();
        handlers.onTogglePreview?.();
        return;
      }

      if (e.key.toLowerCase() === "d" && !e.ctrlKey && !e.altKey) {
        e.preventDefault();
        handlers.onSendToDontSure?.();
        return;
      }

      if (e.key === "?") {
        e.preventDefault();
        handlers.onShowShortcuts?.();
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [handlers]);
}

