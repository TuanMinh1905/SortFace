import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  Check,
  CheckSquare,
  Edit3,
  Film,
  FolderInput,
  FolderOpen,
  FolderOutput,
  GitMerge,
  History,
  Image as ImageIcon,
  Keyboard,
  Layers,
  Play,
  RefreshCw,
  RotateCcw,
  Send,
  Sliders,
  Square,
  Trash2,
  User,
  XCircle,
} from "lucide-react";
import { api } from "./api/client";
import { DoubleConfirmModal } from "./components/DoubleConfirmModal";
import { HistoryTab } from "./components/HistoryTab";
import { RuleButton } from "./components/RuleButton";
import { ShortcutsModal } from "./components/ShortcutsModal";
import { useKeyboardShortcuts } from "./hooks/useKeyboardShortcuts";

const LAST_INPUTS_KEY = "sf_last_inputs";

function readLocalInputs() {
  try {
    const raw = localStorage.getItem(LAST_INPUTS_KEY);
    if (!raw) return { sourceDir: "", outputDir: "", similarity: 0.40 };
    const parsed = JSON.parse(raw);
    const sim = Number(parsed?.similarity);
    return {
      sourceDir: typeof parsed?.sourceDir === "string" ? parsed.sourceDir : "",
      outputDir: typeof parsed?.outputDir === "string" ? parsed.outputDir : "",
      similarity: Number.isFinite(sim) && sim >= 0.25 && sim <= 0.60 ? sim : 0.40,
    };
  } catch {
    return { sourceDir: "", outputDir: "", similarity: 0.40 };
  }
}

function formatBytes(bytes) {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  let val = bytes;
  let i = 0;
  while (val >= 1024 && i < units.length - 1) {
    val /= 1024;
    i += 1;
  }
  return `${val.toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
}

export default function App() {
  const [activeTab, setActiveTab] = useState("workspace");
  const [mobilePane, setMobilePane] = useState("left");

  // Ket noi backend
  const [backendReady, setBackendReady] = useState(false);
  const [modelsReady, setModelsReady] = useState(false);

  // Thong so quet (khoi tao tu Data Input gan nhat)
  const [sourceDir, setSourceDir] = useState(() => readLocalInputs().sourceDir);
  const [outputDir, setOutputDir] = useState(() => readLocalInputs().outputDir);
  const [similarity, setSimilarity] = useState(() => readLocalInputs().similarity);
  const [jobId, setJobId] = useState(null);
  const [hasRawScan, setHasRawScan] = useState(false);
  const [sessionHydrated, setSessionHydrated] = useState(false);
  const sessionLoadedRef = useRef(false);
  const latestPayloadRef = useRef(null);
  const saveTimerRef = useRef(null);
  const [scanState, setScanState] = useState({
    status: "idle",
    message: "",
    total: 0,
    processed: 0,
    current_file: "",
  });

  // Du lieu nhom & chon file
  const [groups, setGroups] = useState([]);
  const [activeGroupId, setActiveGroupId] = useState(null);
  const [selectedFileIds, setSelectedFileIds] = useState(new Set());
  const [previewFileId, setPreviewFileId] = useState(null);
  const [mergeGroupIds, setMergeGroupIds] = useState(new Set());
  const [dragOverGroupId, setDragOverGroupId] = useState(null);

  // Doi ten nhom
  const [renamingGroupId, setRenamingGroupId] = useState(null);
  const [renameDraft, setRenameDraft] = useState("");

  // Lich su & Undo
  const [history, setHistory] = useState([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [lastMoveResult, setLastMoveResult] = useState(null);

  // Modal & thong bao
  const [shortcutsOpen, setShortcutsOpen] = useState(false);
  const [confirmState, setConfirmState] = useState({ open: false });
  const [toast, setToast] = useState(null);

  // Kich thuoc 3 container co the keo gian
  const [leftWidth, setLeftWidth] = useState(() => Number(localStorage.getItem("sf_left_w")) || 320);
  const [rightWidth, setRightWidth] = useState(() => Number(localStorage.getItem("sf_right_w")) || 340);
  const draggingRef = useRef(null);

  const sourceInputRef = useRef(null);
  const videoRef = useRef(null);

  const showToast = useCallback((text, type = "info") => {
    setToast({ text, type, id: Date.now() });
  }, []);

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 4000);
    return () => clearTimeout(t);
  }, [toast]);

  // Kiem tra suc khoe backend
  useEffect(() => {
    let active = true;
    const check = async () => {
      try {
        const res = await api.health();
        if (active) {
          setBackendReady(true);
          setModelsReady(Boolean(res.models_ready));
        }
      } catch {
        if (active) setBackendReady(false);
      }
    };
    check();
    const timer = setInterval(check, 4000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);

  const loadHistory = useCallback(async () => {
    setHistoryLoading(true);
    try {
      const res = await api.getHistory();
      setHistory(res.history || []);
    } catch {
      // bo qua neu backend chua san sang
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  useEffect(() => {
    if (backendReady) loadHistory();
  }, [backendReady, loadHistory]);

  // Khoi phuc Data Input & phien lam viec gan nhat khi mo lai ung dung
  useEffect(() => {
    if (!backendReady || sessionLoadedRef.current) return;
    sessionLoadedRef.current = true;
    let cancelled = false;

    const hydrateSession = async () => {
      try {
        const res = await api.getLatestSession();
        if (cancelled) return;
        if (res && res.updated_at) {
          const nextSource = typeof res.source_dir === "string" ? res.source_dir : "";
          const nextOutput = typeof res.output_dir === "string" ? res.output_dir : "";
          const simVal = Number(res.similarity);
          const nextSim = Number.isFinite(simVal) && simVal >= 0.25 && simVal <= 0.60 ? simVal : 0.40;

          setSourceDir(nextSource);
          setOutputDir(nextOutput);
          setSimilarity(nextSim);
          setJobId(res.job_id || null);
          setHasRawScan(Boolean(res.has_raw_scan));

          const restoredGroups = Array.isArray(res.groups) ? res.groups : [];
          setGroups(restoredGroups);

          const validActiveGroup =
            restoredGroups.find((g) => g.id === res.active_group_id) ||
            restoredGroups.find((g) => Array.isArray(g.items) && g.items.length > 0) ||
            restoredGroups[0] ||
            null;
          setActiveGroupId(validActiveGroup?.id || null);

          let validPreviewId = null;
          if (res.preview_file_id) {
            for (const g of restoredGroups) {
              if (Array.isArray(g.items) && g.items.some((it) => it.id === res.preview_file_id)) {
                validPreviewId = res.preview_file_id;
                break;
              }
            }
          }
          if (!validPreviewId) {
            validPreviewId = validActiveGroup?.items?.[0]?.id || null;
          }
          setPreviewFileId(validPreviewId);

          if (res.scan_state && typeof res.scan_state === "object") {
            setScanState({
              status: res.scan_state.status || "idle",
              message: res.scan_state.message || "",
              total: res.scan_state.total || 0,
              processed: res.scan_state.processed || 0,
              current_file: res.scan_state.current_file || "",
            });
          }
          setLastMoveResult(res.last_move_result || null);

          try {
            localStorage.setItem(
              LAST_INPUTS_KEY,
              JSON.stringify({ sourceDir: nextSource, outputDir: nextOutput, similarity: nextSim })
            );
          } catch {
            // bo qua loi localStorage
          }

          if (restoredGroups.length > 0) {
            showToast("Đã khôi phục phiên làm việc gần nhất.", "info");
          }
        }
      } catch {
        // bo qua neu khong doc duoc phien gan nhat
      } finally {
        if (!cancelled) {
          setSessionHydrated(true);
        }
      }
    };

    hydrateSession();
    return () => {
      cancelled = true;
    };
  }, [backendReady, showToast]);

  // Luu tuc thi Data Input vao localStorage
  useEffect(() => {
    if (!sessionHydrated) return;
    try {
      localStorage.setItem(
        LAST_INPUTS_KEY,
        JSON.stringify({ sourceDir, outputDir, similarity })
      );
    } catch {
      // bo qua loi localStorage
    }
  }, [sessionHydrated, sourceDir, outputDir, similarity]);

  // Xu ly keo gian container
  useEffect(() => {
    const onMouseMove = (e) => {
      if (!draggingRef.current) return;
      const { side, startX, startWidth } = draggingRef.current;
      const delta = e.clientX - startX;
      if (side === "left") {
        const next = Math.max(240, Math.min(520, startWidth + delta));
        setLeftWidth(next);
        localStorage.setItem("sf_left_w", String(next));
      } else if (side === "right") {
        const next = Math.max(260, Math.min(560, startWidth - delta));
        setRightWidth(next);
        localStorage.setItem("sf_right_w", String(next));
      }
    };
    const onMouseUp = () => {
      if (draggingRef.current) {
        draggingRef.current = null;
        document.body.style.cursor = "";
        document.body.style.userSelect = "";
      }
    };
    window.addEventListener("mousemove", onMouseMove);
    window.addEventListener("mouseup", onMouseUp);
    return () => {
      window.removeEventListener("mousemove", onMouseMove);
      window.removeEventListener("mouseup", onMouseUp);
    };
  }, []);

  const startResize = (side, e) => {
    e.preventDefault();
    draggingRef.current = {
      side,
      startX: e.clientX,
      startWidth: side === "left" ? leftWidth : rightWidth,
    };
    document.body.style.cursor = "col-resize";
    document.body.style.userSelect = "none";
  };

  const resetPaneWidths = () => {
    setLeftWidth(320);
    setRightWidth(340);
    localStorage.setItem("sf_left_w", "320");
    localStorage.setItem("sf_right_w", "340");
  };

  // Poll tien trinh quet
  useEffect(() => {
    if (!jobId) return;
    if (!["queued", "preparing", "discovering", "scanning", "clustering"].includes(scanState.status)) {
      return;
    }

    const timer = setInterval(async () => {
      try {
        const data = await api.scanStatus(jobId);
        setScanState({
          status: data.status,
          message: data.message,
          total: data.total,
          processed: data.processed,
          current_file: data.current_file,
        });

        if (data.status === "done") {
          setGroups(data.groups || []);
          const firstNonEmpty = (data.groups || []).find((g) => g.items.length > 0) || data.groups?.[0];
          setActiveGroupId(firstNonEmpty?.id || null);
          setSelectedFileIds(new Set());
          setPreviewFileId(firstNonEmpty?.items?.[0]?.id || null);
          setMergeGroupIds(new Set());
          setLastMoveResult(null);
          setHasRawScan(true);
          setModelsReady(true);
          showToast(data.message, "success");
        } else if (data.status === "error") {
          showToast(data.message, "error");
        }
      } catch (err) {
        setScanState((prev) => ({ ...prev, status: "error", message: err.message }));
      }
    }, 500);

    return () => clearInterval(timer);
  }, [jobId, scanState.status, showToast]);

  const activeGroup = useMemo(
    () => groups.find((g) => g.id === activeGroupId) || null,
    [groups, activeGroupId]
  );

  const allItemsMap = useMemo(() => {
    const map = new Map();
    for (const g of groups) {
      for (const it of g.items) {
        map.set(it.id, { ...it, groupId: g.id, groupName: g.name });
      }
    }
    return map;
  }, [groups]);

  const previewItem = useMemo(
    () => (previewFileId ? allItemsMap.get(previewFileId) || null : null),
    [previewFileId, allItemsMap]
  );

  const totalFilesCount = useMemo(
    () => groups.reduce((acc, g) => acc + g.items.length, 0),
    [groups]
  );

  const isScanning = ["queued", "preparing", "discovering", "scanning", "clustering"].includes(scanState.status);

  // Tu dong luu phien lam viec gan nhat ve Backend (debounced 400ms)
  useEffect(() => {
    const safeScanState = isScanning
      ? { status: "idle", message: "", total: 0, processed: 0, current_file: "" }
      : scanState;
    const payload = {
      source_dir: sourceDir,
      output_dir: outputDir,
      similarity,
      job_id: jobId,
      scan_state: safeScanState,
      groups,
      active_group_id: activeGroupId,
      preview_file_id: previewFileId,
      last_move_result: lastMoveResult,
    };
    latestPayloadRef.current = payload;

    if (!sessionHydrated || !backendReady || isScanning) return;

    if (saveTimerRef.current) {
      clearTimeout(saveTimerRef.current);
    }
    saveTimerRef.current = setTimeout(() => {
      api.saveLatestSession(payload).catch(() => { });
    }, 400);

    return () => {
      if (saveTimerRef.current) {
        clearTimeout(saveTimerRef.current);
      }
    };
  }, [
    sessionHydrated,
    backendReady,
    isScanning,
    sourceDir,
    outputDir,
    similarity,
    jobId,
    groups,
    activeGroupId,
    previewFileId,
    scanState,
    lastMoveResult,
  ]);

  // Flush du lieu phien ngay truoc khi dong cua so
  useEffect(() => {
    const handleBeforeUnload = () => {
      try {
        localStorage.setItem(
          LAST_INPUTS_KEY,
          JSON.stringify({ sourceDir, outputDir, similarity })
        );
      } catch {
        // bo qua
      }
      if (sessionHydrated && latestPayloadRef.current && navigator.sendBeacon) {
        try {
          const blob = new Blob([JSON.stringify(latestPayloadRef.current)], {
            type: "application/json",
          });
          navigator.sendBeacon(`${api.baseUrl}/api/session/latest`, blob);
        } catch {
          // bo qua
        }
      }
    };
    window.addEventListener("beforeunload", handleBeforeUnload);
    return () => window.removeEventListener("beforeunload", handleBeforeUnload);
  }, [sessionHydrated, sourceDir, outputDir, similarity]);

  // Chon thu muc (Electron hoac focus input tren trinh duyet)
  const handlePickFolder = useCallback(
    async (target = "source") => {
      if (window.electronAPI?.selectFolder) {
        const picked = await window.electronAPI.selectFolder();
        if (picked) {
          if (target === "source") setSourceDir(picked);
          else setOutputDir(picked);
        }
      } else {
        sourceInputRef.current?.focus();
        showToast("Hãy dán đường dẫn thư mục vào ô nhập (chọn trực tiếp khả dụng trong ứng dụng Electron).", "info");
      }
    },
    [showToast]
  );

  // Bat dau quet
  const handleStartScan = useCallback(async () => {
    if (isScanning) return;
    const trimmed = sourceDir.trim();
    if (!trimmed) {
      showToast("Vui lòng dán đường dẫn thư mục nguồn trước khi quét.", "error");
      sourceInputRef.current?.focus();
      return;
    }
    try {
      setLastMoveResult(null);
      setScanState({
        status: "queued",
        message: "Đang khởi tạo phiên quét...",
        total: 0,
        processed: 0,
        current_file: "",
      });
      const res = await api.startScan({
        source_dir: trimmed,
        similarity_threshold: similarity,
        min_confidence: 0.5,
      });
      setJobId(res.job_id);
    } catch (err) {
      setScanState({ status: "error", message: err.message, total: 0, processed: 0, current_file: "" });
      showToast(err.message, "error");
    }
  }, [isScanning, sourceDir, similarity, showToast]);

  const handleCancelScan = async () => {
    if (!jobId) return;
    try {
      await api.cancelScan(jobId);
      showToast("Đang dừng phiên quét...", "info");
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  // Gom nhom lai tuc thi theo thanh truot moi (khong can quet lai o cung)
  const handleRecluster = async () => {
    if (!jobId || isScanning) return;
    try {
      const res = await api.recluster(jobId, similarity);
      setGroups(res.groups || []);
      const first = (res.groups || []).find((g) => g.items.length > 0) || res.groups?.[0];
      setActiveGroupId(first?.id || null);
      setSelectedFileIds(new Set());
      setPreviewFileId(first?.items?.[0]?.id || null);
      setMergeGroupIds(new Set());
      showToast(`Đã gom nhóm lại theo độ khắt khe ${similarity.toFixed(2)}.`, "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  // Chuyen cac file da chon sang nhom khac
  const moveFilesToGroup = useCallback(
    (fileIdsArray, targetGroupId) => {
      if (!fileIdsArray.length || !targetGroupId) return;
      const idSet = new Set(fileIdsArray);
      let movedItems = [];
      let targetName = "";

      setGroups((prev) => {
        const stripped = prev.map((g) => {
          if (g.id === targetGroupId) targetName = g.name;
          const keep = [];
          for (const it of g.items) {
            if (idSet.has(it.id) && g.id !== targetGroupId) {
              movedItems.push(it);
            } else {
              keep.push(it);
            }
          }
          return { ...g, items: keep };
        });

        return stripped.map((g) => {
          if (g.id === targetGroupId) {
            return { ...g, items: [...g.items, ...movedItems] };
          }
          return g;
        });
      });

      setSelectedFileIds(new Set());
      if (movedItems.length > 0) {
        showToast(`Đã chuyển ${movedItems.length} file sang ${targetName || "nhóm đích"}.`, "success");
      }
    },
    [showToast]
  );

  // Gop cac nhom (co xac nhan 2 lan)
  const requestMergeGroups = useCallback(
    (ids) => {
      if (!ids || ids.length < 2) return;
      const selectedGroups = groups.filter((g) => ids.includes(g.id));
      if (selectedGroups.length < 2) return;
      const target = selectedGroups.find((g) => !g.is_dont_sure) || selectedGroups[0];
      const others = selectedGroups.filter((g) => g.id !== target.id);
      const totalCount = selectedGroups.reduce((s, g) => s + g.items.length, 0);

      setConfirmState({
        open: true,
        title: "Gộp các nhóm đã chọn",
        description: `Gộp ${selectedGroups.length} nhóm vào "${target.name}" (tổng cộng ${totalCount} file).`,
        details: [
          `Nhóm giữ lại: ${target.name}`,
          `Các nhóm sẽ gộp vào: ${others.map((o) => `${o.name} (${o.items.length} file)`).join(", ")}`,
        ],
        confirmLabel: "OK, Gộp nhóm",
        finalLabel: "Xác nhận gộp",
        danger: false,
        onConfirm: () => {
          const mergedItems = selectedGroups.flatMap((g) => g.items);
          const removeIds = new Set(others.map((o) => o.id));
          setGroups((prev) =>
            prev
              .filter((g) => !removeIds.has(g.id))
              .map((g) => (g.id === target.id ? { ...g, items: mergedItems } : g))
          );
          setActiveGroupId(target.id);
          setMergeGroupIds(new Set());
          setConfirmState({ open: false });
          showToast(`Đã gộp thành công vào ${target.name}.`, "success");
        },
      });
    },
    [groups, showToast]
  );

  const handleRequestMerge = () => {
    requestMergeGroups(Array.from(mergeGroupIds));
  };

  // Doi ten nhom (co xac nhan 2 lan)
  const beginRenameGroup = useCallback(
    (group) => {
      if (!group || group.is_dont_sure) {
        showToast("Không nên đổi tên thư mục quy ước DontSure.", "info");
        return;
      }
      setRenamingGroupId(group.id);
      setRenameDraft(group.name);
    },
    [showToast]
  );

  const commitRenameGroup = () => {
    const trimmed = renameDraft.trim();
    const target = groups.find((g) => g.id === renamingGroupId);
    if (!target || !trimmed || trimmed === target.name) {
      setRenamingGroupId(null);
      return;
    }
    setConfirmState({
      open: true,
      title: "Đổi tên thư mục nhóm",
      description: `Đổi tên "${target.name}" thành "${trimmed}".`,
      details: [`Thư mục khi thực thi Di chuyển sẽ mang tên: ${trimmed}`],
      confirmLabel: "OK, Đổi tên",
      finalLabel: "Xác nhận đổi tên",
      danger: false,
      onConfirm: () => {
        setGroups((prev) => prev.map((g) => (g.id === target.id ? { ...g, name: trimmed } : g)));
        setRenamingGroupId(null);
        setConfirmState({ open: false });
        showToast(`Đã đổi tên nhóm thành "${trimmed}".`, "success");
      },
    });
  };

  // Thuc thi Di chuyen (Move) that tren o cung - Xac nhan 2 lan
  const handleRequestExecuteMove = () => {
    const nonEmptyGroups = groups.filter((g) => g.items.length > 0);
    if (nonEmptyGroups.length === 0) {
      showToast("Không có file nào để di chuyển.", "error");
      return;
    }
    const destDisplay = outputDir.trim() || sourceDir.trim();
    setConfirmState({
      open: true,
      title: "Thực thi Di chuyển (Move) file",
      description: `Hệ thống sẽ DI CHUYỂN TRỰC TIẾP ${totalFilesCount} file vào ${nonEmptyGroups.length} thư mục bên trong: ${destDisplay}`,
      details: [
        ...nonEmptyGroups.slice(0, 6).map((g) => `${g.name}: ${g.items.length} file`),
        ...(nonEmptyGroups.length > 6 ? [`...và ${nonEmptyGroups.length - 6} thư mục khác`] : []),
        "Bạn vẫn có thể Hoàn tác (Undo) tại tab Lịch sử nếu muốn trả file về vị trí cũ.",
      ],
      confirmLabel: "OK, Tiếp tục Di chuyển",
      finalLabel: "Xác nhận Di chuyển ngay",
      danger: true,
      onConfirm: async () => {
        setConfirmState({ open: false });
        try {
          const tx = await api.executeMove({
            source_dir: sourceDir.trim(),
            output_dir: outputDir.trim() || null,
            groups: nonEmptyGroups,
          });
          setLastMoveResult(tx);
          await loadHistory();
          showToast(`Hoàn tất! Đã di chuyển ${tx.moved_count} file vào thư mục đích.`, "success");
        } catch (err) {
          showToast(`Lỗi khi di chuyển: ${err.message}`, "error");
        }
      },
    });
  };

  // Hoan tac (Undo) - Xac nhan 2 lan
  const handleRequestUndo = useCallback(
    (tx) => {
      if (!tx || tx.undone) return;
      setConfirmState({
        open: true,
        title: "Hoàn tác (Undo) phiên Di chuyển",
        description: `Trả lại ${tx.moved_count} file của phiên ${tx.id} (${tx.timestamp}) về đúng vị trí ban đầu.`,
        details: [
          `Thư mục đích hiện tại: ${tx.output_dir}`,
          "Các thư mục rỗng tạo ra bởi phiên này sẽ tự động được dọn sạch.",
        ],
        confirmLabel: "OK, Hoàn tác",
        finalLabel: "Xác nhận Hoàn tác ngay",
        danger: true,
        onConfirm: async () => {
          setConfirmState({ open: false });
          try {
            const res = await api.undoHistory(tx.id);
            if (lastMoveResult && lastMoveResult.id === tx.id) {
              setLastMoveResult(null);
            }
            await loadHistory();
            showToast(`Đã hoàn tác và khôi phục ${res.restored_count} file về vị trí cũ.`, "success");
          } catch (err) {
            showToast(`Lỗi khi hoàn tác: ${err.message}`, "error");
          }
        },
      });
    },
    [loadHistory, showToast, lastMoveResult]
  );

  // Lam moi phien lam viec - Xac nhan 2 lan
  const handleRequestResetSession = () => {
    if (!groups.length) return;
    setConfirmState({
      open: true,
      title: "Xóa danh sách xem trước hiện tại",
      description: "Xóa kết quả xem trước trên giao diện để bắt đầu quét thư mục mới (không xóa file trên ổ cứng).",
      confirmLabel: "OK, Xóa danh sách",
      finalLabel: "Xác nhận xóa",
      danger: false,
      onConfirm: () => {
        const idleState = { status: "idle", message: "", total: 0, processed: 0, current_file: "" };
        if (saveTimerRef.current) {
          clearTimeout(saveTimerRef.current);
        }
        setGroups([]);
        setActiveGroupId(null);
        setSelectedFileIds(new Set());
        setPreviewFileId(null);
        setMergeGroupIds(new Set());
        setJobId(null);
        setHasRawScan(false);
        setLastMoveResult(null);
        setScanState(idleState);
        setConfirmState({ open: false });
        api
          .saveLatestSession({
            source_dir: sourceDir,
            output_dir: outputDir,
            similarity,
            job_id: null,
            groups: [],
            active_group_id: null,
            preview_file_id: null,
            last_move_result: null,
            scan_state: idleState,
            clear_raw: true,
          })
          .catch(() => { });
        showToast("Đã làm mới phiên làm việc.", "info");
      },
    });
  };

  const handleOpenFolder = async (folderPath) => {
    try {
      await api.openFolder(folderPath);
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  // Phim tat toan ung dung
  useKeyboardShortcuts({
    onOpenFolder: () => handlePickFolder("source"),
    onStartScan: () => {
      if (activeTab === "workspace") handleStartScan();
    },
    onSelectAll: () => {
      if (activeTab === "workspace" && activeGroup) {
        setSelectedFileIds(new Set(activeGroup.items.map((it) => it.id)));
      }
    },
    onUndo: () => {
      const latestUndoable = history.find((h) => !h.undone && h.moved_count > 0);
      if (latestUndoable) {
        handleRequestUndo(latestUndoable);
      } else {
        showToast("Không có phiên Di chuyển nào để Hoàn tác.", "info");
      }
    },
    onRenameGroup: () => {
      if (activeTab === "workspace" && activeGroup) {
        beginRenameGroup(activeGroup);
      }
    },
    onTogglePreview: () => {
      if (videoRef.current) {
        if (videoRef.current.paused) videoRef.current.play();
        else videoRef.current.pause();
      }
    },
    onSendToDontSure: () => {
      if (activeTab !== "workspace" || !selectedFileIds.size) return;
      moveFilesToGroup(Array.from(selectedFileIds), "dont_sure");
    },
    onEscape: () => {
      if (confirmState.open) setConfirmState({ open: false });
      else if (shortcutsOpen) setShortcutsOpen(false);
      else if (renamingGroupId) setRenamingGroupId(null);
      else setSelectedFileIds(new Set());
    },
    onShowShortcuts: () => setShortcutsOpen((v) => !v),
  });

  const toggleSelectFile = (fileId, multi) => {
    setPreviewFileId(fileId);
    setSelectedFileIds((prev) => {
      const next = new Set(multi ? prev : []);
      if (multi && prev.has(fileId)) next.delete(fileId);
      else next.add(fileId);
      return next;
    });
  };

  const toggleMergeCheck = (groupId) => {
    setMergeGroupIds((prev) => {
      const next = new Set(prev);
      if (next.has(groupId)) next.delete(groupId);
      else next.add(groupId);
      return next;
    });
  };

  const progressPct = scanState.total > 0 ? Math.round((scanState.processed / scanState.total) * 100) : 0;

  return (
    <div className="app-shell">
      {/* Thanh dieu huong tren cung */}
      <header className="topbar">
        <div className="topbar-left">
          <div className="brand">
            <Layers size={20} className="text-accent" />
            <span>SortFace</span>
          </div>

          <nav className="nav-tabs">
            <div className={`nav-tab-wrap ${activeTab === "workspace" ? "active" : ""}`}>
              <button type="button" className="nav-tab-btn" onClick={() => setActiveTab("workspace")}>
                <FolderInput size={15} />
                <span>Phân loại & Xem trước</span>
              </button>
              <RuleButton ruleKey="tab_workspace" compact />
            </div>

            <div className={`nav-tab-wrap ${activeTab === "history" ? "active" : ""}`}>
              <button
                type="button"
                className="nav-tab-btn"
                onClick={() => {
                  setActiveTab("history");
                  loadHistory();
                }}
              >
                <History size={15} />
                <span>Lịch sử & Hoàn tác</span>
                {history.filter((h) => !h.undone).length > 0 && (
                  <span className="nav-count">{history.filter((h) => !h.undone).length}</span>
                )}
              </button>
              <RuleButton ruleKey="tab_history" compact />
            </div>
          </nav>
        </div>

        <div className="topbar-right">
          <span className={`status-dot ${backendReady ? "online" : "offline"}`}>
            {backendReady ? (modelsReady ? "SCRFD + ArcFace Sẵn sàng" : "Backend Sẵn sàng") : "Đang kết nối Backend..."}
          </span>

          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={() => setShortcutsOpen(true)}
            title="Xem danh sách phím tắt (?)"
          >
            <Keyboard size={15} />
            <span className="hide-sm">Phím tắt</span>
          </button>
        </div>
      </header>

      {/* Thanh chuyen khung nhanh khi man hinh nho (Responsive) */}
      {activeTab === "workspace" && (
        <div className="mobile-pane-bar">
          <button
            type="button"
            className={mobilePane === "left" ? "active" : ""}
            onClick={() => setMobilePane("left")}
          >
            1. Nhóm ({groups.length})
          </button>
          <button
            type="button"
            className={mobilePane === "center" ? "active" : ""}
            onClick={() => setMobilePane("center")}
          >
            2. Lưới ảnh ({activeGroup?.items.length || 0})
          </button>
          <button
            type="button"
            className={mobilePane === "right" ? "active" : ""}
            onClick={() => setMobilePane("right")}
          >
            3. Chi tiết & Move
          </button>
        </div>
      )}

      {/* Noi dung chinh */}
      <main className="main-area">
        {activeTab === "history" ? (
          <HistoryTab
            history={history}
            loading={historyLoading}
            onRefresh={loadHistory}
            onRequestUndo={handleRequestUndo}
            onOpenFolder={handleOpenFolder}
          />
        ) : (
          <div className="workspace-split">
            {/* KHUNG TRAI: Dieu khien & Danh sach nhom */}
            <aside
              className={`pane pane-left ${mobilePane === "left" ? "mobile-visible" : ""}`}
              style={{ width: `${leftWidth}px` }}
            >
              <div className="panel-header">
                <div className="panel-title-group">
                  <h2>Điều khiển & Nhóm</h2>
                  <RuleButton ruleKey="container_left" />
                </div>
                {groups.length > 0 && (
                  <button
                    type="button"
                    className="icon-btn"
                    title="Làm mới phiên quét"
                    onClick={handleRequestResetSession}
                  >
                    <Trash2 size={15} />
                  </button>
                )}
              </div>

              <div className="pane-scroll">
                <div className="control-card">
                  <label className="field-label">Thư mục nguồn (quét cả thư mục con)</label>
                  <div className="input-row">
                    <input
                      ref={sourceInputRef}
                      type="text"
                      className="text-input"
                      placeholder="Dán đường dẫn thư mục, VD: D:\AnhGiaDinh"
                      value={sourceDir}
                      onChange={(e) => setSourceDir(e.target.value)}
                    />
                    <button
                      type="button"
                      className="btn btn-ghost btn-icon"
                      title="Chọn thư mục (Ctrl+O)"
                      onClick={() => handlePickFolder("source")}
                    >
                      <FolderOpen size={16} />
                    </button>
                  </div>

                  <label className="field-label" style={{ marginTop: 10 }}>
                    Thư mục đích (tùy chọn — để trống sẽ tạo ngay trong thư mục nguồn)
                  </label>
                  <div className="input-row">
                    <input
                      type="text"
                      className="text-input"
                      placeholder="Mặc định: tạo ngay trong thư mục nguồn"
                      value={outputDir}
                      onChange={(e) => setOutputDir(e.target.value)}
                    />
                    <button
                      type="button"
                      className="btn btn-ghost btn-icon"
                      title="Chọn thư mục đích"
                      onClick={() => handlePickFolder("output")}
                    >
                      <FolderOutput size={16} />
                    </button>
                  </div>

                  <div className="slider-box">
                    <div className="slider-header">
                      <span className="field-label">
                        <Sliders size={12} style={{ verticalAlign: "middle", marginRight: 4 }} />
                        Độ khắt khe gom mặt
                      </span>
                      <strong>{similarity.toFixed(2)}</strong>
                    </div>
                    <input
                      type="range"
                      min="0.25"
                      max="0.60"
                      step="0.01"
                      value={similarity}
                      onChange={(e) => setSimilarity(parseFloat(e.target.value))}
                    />
                    <div className="slider-hints">
                      <span>Dễ gộp hơn</span>
                      <span>Khắt khe hơn</span>
                    </div>
                  </div>

                  <div className="scan-actions">
                    {!isScanning ? (
                      <button
                        type="button"
                        className="btn btn-primary btn-full"
                        onClick={handleStartScan}
                        disabled={!backendReady}
                      >
                        <Play size={15} />
                        <span>Bắt đầu quét (Ctrl+Enter)</span>
                      </button>
                    ) : (
                      <button type="button" className="btn btn-danger btn-full" onClick={handleCancelScan}>
                        <XCircle size={15} />
                        <span>Dừng quét</span>
                      </button>
                    )}

                    {jobId && hasRawScan && !isScanning && groups.length > 0 && (
                      <button
                        type="button"
                        className="btn btn-ghost btn-full btn-sm"
                        onClick={handleRecluster}
                        title="Áp dụng mức độ khắt khe mới mà không cần quét lại video"
                      >
                        <RefreshCw size={14} />
                        <span>Gom lại ngay theo thanh trượt</span>
                      </button>
                    )}
                  </div>

                  {(isScanning || scanState.status === "error" || scanState.status === "done") && (
                    <div className="progress-box">
                      <div className="progress-text">{scanState.message}</div>
                      {isScanning && (
                        <div className="progress-track">
                          <div
                            className="progress-fill"
                            style={{ width: `${Math.max(6, progressPct)}%` }}
                          />
                        </div>
                      )}
                    </div>
                  )}
                </div>

                {/* Danh sach cac nhom */}
                <div className="groups-header">
                  <span>Danh sách thư mục ({groups.length})</span>
                  {mergeGroupIds.size >= 2 && (
                    <button type="button" className="btn btn-accent btn-xs" onClick={handleRequestMerge}>
                      <GitMerge size={13} />
                      <span>Gộp ({mergeGroupIds.size})</span>
                    </button>
                  )}
                </div>

                <div className="group-list">
                  {groups.length === 0 ? (
                    <div className="empty-mini">
                      Chưa có nhóm nào. Hãy dán đường dẫn thư mục và bấm &quot;Bắt đầu quét&quot;.
                    </div>
                  ) : (
                    groups.map((grp) => {
                      const isActive = grp.id === activeGroupId;
                      const isChecked = mergeGroupIds.has(grp.id);
                      const isDragTarget = dragOverGroupId === grp.id;

                      const validHints = !grp.is_dont_sure && Array.isArray(grp.merge_hints)
                        ? grp.merge_hints.filter((h) => groups.some((x) => x.id === h.group_id))
                        : [];

                      return (
                        <div key={grp.id} className="group-item-wrap">
                          <div
                            className={`group-item ${isActive ? "active" : ""} ${grp.is_dont_sure ? "is-dontsure" : ""} ${isDragTarget ? "drag-over" : ""
                              }`}
                            onClick={() => {
                              setActiveGroupId(grp.id);
                              setSelectedFileIds(new Set());
                              if (grp.items[0]) setPreviewFileId(grp.items[0].id);
                              setMobilePane("center");
                            }}
                            onDragOver={(e) => {
                              e.preventDefault();
                              setDragOverGroupId(grp.id);
                            }}
                            onDragLeave={() => setDragOverGroupId(null)}
                            onDrop={(e) => {
                              e.preventDefault();
                              setDragOverGroupId(null);
                              try {
                                const raw = e.dataTransfer.getData("application/json");
                                const ids = JSON.parse(raw);
                                if (Array.isArray(ids)) moveFilesToGroup(ids, grp.id);
                              } catch {
                                // bo qua
                              }
                            }}
                          >
                            <button
                              type="button"
                              className="group-check-btn"
                              title="Chọn để gộp nhóm"
                              onClick={(e) => {
                                e.stopPropagation();
                                toggleMergeCheck(grp.id);
                              }}
                            >
                              {isChecked ? <CheckSquare size={15} className="text-accent" /> : <Square size={15} />}
                            </button>

                            <div className="group-avatar">
                              {grp.avatar ? (
                                <img src={grp.avatar} alt={grp.name} />
                              ) : grp.is_dont_sure ? (
                                <AlertCircle size={18} className="text-warning" />
                              ) : (
                                <User size={18} />
                              )}
                            </div>

                            <div className="group-info">
                              <div className="group-name">{grp.name}</div>
                              <div className="group-sub">
                                {grp.items.length} file
                                {grp.is_dont_sure ? " (Nhiều người / Mờ / Không mặt)" : ""}
                              </div>
                            </div>
                          </div>

                          {validHints.length > 0 && (
                            <div className="merge-hint">
                              <span>
                                Có thể là cùng người với: <strong>{validHints[0].name}</strong> ({validHints[0].score.toFixed(2)})
                              </span>
                              <button
                                type="button"
                                className="btn btn-accent btn-xs"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  requestMergeGroups([grp.id, validHints[0].group_id]);
                                }}
                              >
                                Gộp
                              </button>
                            </div>
                          )}
                        </div>
                      );
                    })
                  )}
                </div>
              </div>
            </aside>

            {/* Thanh keo giua Khung Trai va Khung Giua */}
            <div
              className="resizer"
              onMouseDown={(e) => startResize("left", e)}
              onDoubleClick={resetPaneWidths}
              title="Kéo để chỉnh độ rộng (bấm đúp để đặt lại mặc định)"
            />

            {/* KHUNG GIUA: Luoi xem truoc anh & video */}
            <section className={`pane pane-center ${mobilePane === "center" ? "mobile-visible" : ""}`}>
              <div className="panel-header">
                <div className="panel-title-group">
                  {renamingGroupId && activeGroup && renamingGroupId === activeGroup.id ? (
                    <div className="rename-inline">
                      <input
                        type="text"
                        className="text-input rename-input"
                        value={renameDraft}
                        autoFocus
                        onChange={(e) => setRenameDraft(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter") commitRenameGroup();
                          if (e.key === "Escape") setRenamingGroupId(null);
                        }}
                      />
                      <button type="button" className="btn btn-primary btn-xs" onClick={commitRenameGroup}>
                        <Check size={13} />
                      </button>
                    </div>
                  ) : (
                    <h2>
                      {activeGroup ? `${activeGroup.name} (${activeGroup.items.length} file)` : "Lưới xem trước"}
                    </h2>
                  )}
                  <RuleButton ruleKey="container_center" />
                </div>

                {activeGroup && (
                  <div className="center-toolbar">
                    {!activeGroup.is_dont_sure && (
                      <button
                        type="button"
                        className="btn btn-ghost btn-xs"
                        title="Đổi tên thư mục (F2)"
                        onClick={() => beginRenameGroup(activeGroup)}
                      >
                        <Edit3 size={13} />
                        <span>Đổi tên</span>
                      </button>
                    )}

                    <button
                      type="button"
                      className="btn btn-ghost btn-xs"
                      onClick={() => setSelectedFileIds(new Set(activeGroup.items.map((i) => i.id)))}
                    >
                      Chọn hết
                    </button>

                    {selectedFileIds.size > 0 && (
                      <>
                        <select
                          className="move-select"
                          defaultValue=""
                          onChange={(e) => {
                            if (e.target.value) {
                              moveFilesToGroup(Array.from(selectedFileIds), e.target.value);
                              e.target.value = "";
                            }
                          }}
                        >
                          <option value="" disabled>
                            Chuyển {selectedFileIds.size} file sang...
                          </option>
                          {groups
                            .filter((g) => g.id !== activeGroup.id)
                            .map((g) => (
                              <option key={g.id} value={g.id}>
                                {g.name}
                              </option>
                            ))}
                        </select>

                        {!activeGroup.is_dont_sure && (
                          <button
                            type="button"
                            className="btn btn-warning btn-xs"
                            title="Phím tắt: D"
                            onClick={() => moveFilesToGroup(Array.from(selectedFileIds), "dont_sure")}
                          >
                            Đẩy vào DontSure (D)
                          </button>
                        )}
                      </>
                    )}
                  </div>
                )}
              </div>

              <div className="pane-scroll">
                {!activeGroup ? (
                  <div className="empty-state">
                    <p>Chọn một thư mục nhóm ở Khung trái để xem ảnh & video.</p>
                    <span className="muted">
                      Bạn có thể kéo thả từng file sang các nhóm ở Khung trái hoặc dùng phím D để đẩy nhanh vào DontSure.
                    </span>
                  </div>
                ) : activeGroup.items.length === 0 ? (
                  <div className="empty-state">
                    <p>Nhóm &quot;{activeGroup.name}&quot; hiện không có file nào.</p>
                  </div>
                ) : (
                  <div className="media-grid">
                    {activeGroup.items.map((item) => {
                      const isSelected = selectedFileIds.has(item.id);
                      const isPreviewed = previewFileId === item.id;
                      return (
                        <div
                          key={item.id}
                          draggable
                          onDragStart={(e) => {
                            const ids = selectedFileIds.has(item.id)
                              ? Array.from(selectedFileIds)
                              : [item.id];
                            e.dataTransfer.setData("application/json", JSON.stringify(ids));
                          }}
                          className={`media-card ${isSelected ? "selected" : ""} ${isPreviewed ? "previewed" : ""}`}
                          onClick={(e) => toggleSelectFile(item.id, e.ctrlKey || e.metaKey)}
                          onDoubleClick={() => {
                            setPreviewFileId(item.id);
                            setMobilePane("right");
                          }}
                        >
                          <button
                            type="button"
                            className="media-check"
                            onClick={(e) => {
                              e.stopPropagation();
                              toggleSelectFile(item.id, true);
                            }}
                          >
                            {isSelected ? <CheckSquare size={15} /> : <Square size={15} />}
                          </button>

                          <span className="media-type-badge">
                            {item.media_type === "video" ? <Film size={12} /> : <ImageIcon size={12} />}
                          </span>

                          <div className="media-thumb">
                            {item.thumb_id ? (
                              <img src={api.thumbUrl(item.thumb_id)} alt={item.name} loading="lazy" />
                            ) : (
                              <div className="thumb-placeholder">
                                {item.media_type === "video" ? <Film size={28} /> : <ImageIcon size={28} />}
                              </div>
                            )}
                          </div>

                          <div className="media-meta">
                            <div className="media-name" title={item.rel_path}>
                              {item.name}
                            </div>
                            {item.reason && (
                              <div className="media-reason" title={item.reason}>
                                {item.reason}
                              </div>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </section>

            {/* Thanh keo giua Khung Giua va Khung Phai */}
            <div
              className="resizer"
              onMouseDown={(e) => startResize("right", e)}
              onDoubleClick={resetPaneWidths}
              title="Kéo để chỉnh độ rộng (bấm đúp để đặt lại mặc định)"
            />

            {/* KHUNG PHAI: Xem chi tiet & Thuc thi Move */}
            <aside
              className={`pane pane-right ${mobilePane === "right" ? "mobile-visible" : ""}`}
              style={{ width: `${rightWidth}px` }}
            >
              <div className="panel-header">
                <div className="panel-title-group">
                  <h2>Chi tiết & Thực thi</h2>
                  <RuleButton ruleKey="container_right" />
                </div>
              </div>

              <div className="pane-scroll right-content">
                {previewItem ? (
                  <div className="preview-box">
                    <div className="preview-stage">
                      {previewItem.media_type === "video" ? (
                        <video
                          ref={videoRef}
                          key={previewItem.path}
                          src={api.mediaUrl(previewItem.path)}
                          controls
                          className="preview-media"
                        />
                      ) : (
                        <img
                          src={api.mediaUrl(previewItem.path)}
                          alt={previewItem.name}
                          className="preview-media"
                        />
                      )}
                    </div>

                    <div className="detail-card">
                      <div className="detail-row">
                        <span className="muted">Tên file</span>
                        <strong title={previewItem.name}>{previewItem.name}</strong>
                      </div>
                      <div className="detail-row">
                        <span className="muted">Nhóm dự kiến</span>
                        <span className="badge-folder">{previewItem.groupName}</span>
                      </div>
                      <div className="detail-row">
                        <span className="muted">Loại / Dung lượng</span>
                        <span>
                          {previewItem.media_type === "video" ? "Video" : "Hình ảnh"} ·{" "}
                          {formatBytes(previewItem.size_bytes)}
                        </span>
                      </div>
                      <div className="detail-row">
                        <span className="muted">Số mặt / Độ tin cậy</span>
                        <span>
                          {previewItem.face_count} mặt · {Math.round((previewItem.confidence || 0) * 100)}%
                        </span>
                      </div>
                      {previewItem.reason && (
                        <div className="reason-banner">
                          <AlertCircle size={14} />
                          <span>{previewItem.reason}</span>
                        </div>
                      )}
                      <div className="detail-path" title={previewItem.path}>
                        {previewItem.path}
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="empty-mini">Bấm vào một ảnh hoặc video ở Khung giữa để xem chi tiết tại đây.</div>
                )}

                {lastMoveResult && (
                  <div className="move-result-card">
                    <div className="move-result-title">Đã Di chuyển thành công!</div>
                    <p>
                      Đã chuyển <strong>{lastMoveResult.moved_count}</strong> file vào:{" "}
                      <span className="muted">{lastMoveResult.output_dir}</span>
                    </p>
                    <div className="move-result-actions">
                      <button
                        type="button"
                        className="btn btn-primary btn-xs"
                        onClick={() => handleOpenFolder(lastMoveResult.output_dir)}
                      >
                        <FolderOpen size={13} />
                        <span>Mở thư mục kết quả</span>
                      </button>
                      <button
                        type="button"
                        className="btn btn-warning btn-xs"
                        onClick={() => handleRequestUndo(lastMoveResult)}
                      >
                        <RotateCcw size={13} />
                        <span>Hoàn tác</span>
                      </button>
                    </div>
                  </div>
                )}
              </div>

              {/* Chan khung phai: Nut thuc thi Move */}
              <div className="execute-footer">
                <div className="execute-summary">
                  Tổng: <strong>{totalFilesCount}</strong> file ·{" "}
                  <strong>{groups.filter((g) => g.items.length > 0).length}</strong> thư mục
                </div>
                <button
                  type="button"
                  className="btn btn-primary btn-full"
                  disabled={totalFilesCount === 0 || isScanning}
                  onClick={handleRequestExecuteMove}
                >
                  <Send size={15} />
                  <span>Thực thi Di chuyển (Move)</span>
                </button>
              </div>
            </aside>
          </div>
        )}
      </main>

      {/* Hop thoai Xac nhan 2 lan */}
      <DoubleConfirmModal
        {...confirmState}
        onCancel={() => setConfirmState({ open: false })}
      />

      {/* Bang phim tat */}
      <ShortcutsModal open={shortcutsOpen} onClose={() => setShortcutsOpen(false)} />

      {/* Thong bao noi */}
      {toast && <div className={`toast toast-${toast.type}`}>{toast.text}</div>}
    </div>
  );
}

