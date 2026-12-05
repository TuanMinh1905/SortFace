import os
import subprocess
import threading
import uuid
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from backend.services.face_engine import (
    THUMBS_DIR,
    FaceEngine,
    cluster_items,
    discover_media_files,
)
from backend.services.file_ops import execute_move, get_history, undo_transaction
from backend.services.model_manager import models_ready
from backend.services.session_store import (
    clear_raw_scan,
    has_raw_scan,
    load_raw_scan,
    load_session,
    save_raw_scan,
    save_session,
)

app = FastAPI(title="SortFace Local API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

engine = FaceEngine()
engine_lock = threading.Lock()

# Luu trang thai cac phien quet trong RAM de ho tro recluster tuc thi
SCAN_JOBS: dict[str, dict[str, Any]] = {}


class ScanRequest(BaseModel):
    source_dir: str
    similarity_threshold: float = 0.40
    min_confidence: float = 0.5


class ReclusterRequest(BaseModel):
    job_id: str
    similarity_threshold: float


class MoveRequest(BaseModel):
    source_dir: str
    output_dir: Optional[str] = None
    groups: list[dict[str, Any]]


class OpenFolderRequest(BaseModel):
    path: str


class SessionSaveRequest(BaseModel):
    source_dir: Optional[str] = None
    output_dir: Optional[str] = None
    similarity: Optional[float] = None
    job_id: Optional[str] = None
    scan_state: Optional[dict[str, Any]] = None
    groups: Optional[list[dict[str, Any]]] = None
    active_group_id: Optional[str] = None
    preview_file_id: Optional[str] = None
    last_move_result: Optional[dict[str, Any]] = None
    clear_raw: bool = False


def _run_scan_job(job_id: str, req: ScanRequest):
    job = SCAN_JOBS[job_id]
    try:
        job["status"] = "preparing"
        job["message"] = "Dang chuan bi mo hinh AI nhan dien khuon mat..."

        with engine_lock:
            engine.load(progress_cb=lambda msg: job.update({"message": msg}))

        job["status"] = "discovering"
        job["message"] = "Dang quet danh sach anh va video trong thu muc..."
        media_files = discover_media_files(req.source_dir)
        job["total"] = len(media_files)

        if len(media_files) == 0:
            job["status"] = "done"
            job["message"] = "Khong tim thay anh hoac video nao trong thu muc nay."
            job["groups"] = [
                {"id": "dont_sure", "name": "DontSure", "is_dont_sure": True, "avatar": "", "items": []}
            ]
            job["raw_items"] = []
            save_raw_scan(job_id, req.source_dir, [])
            save_session(
                {
                    "source_dir": req.source_dir,
                    "similarity": req.similarity_threshold,
                    "job_id": job_id,
                    "scan_state": {
                        "status": job["status"],
                        "message": job["message"],
                        "total": job["total"],
                        "processed": job["processed"],
                        "current_file": job["current_file"],
                    },
                    "groups": job["groups"],
                    "active_group_id": "dont_sure",
                    "preview_file_id": None,
                    "last_move_result": None,
                }
            )
            return

        job["status"] = "scanning"
        analyzed_items: list[dict[str, Any]] = []

        for idx, mf in enumerate(media_files, start=1):
            if job.get("cancelled"):
                job["status"] = "cancelled"
                job["message"] = "Da huy phien quet theo yeu cau."
                return

            job["processed"] = idx
            job["current_file"] = mf["rel_path"]
            job["message"] = f"Dang phan tich ({idx}/{len(media_files)}): {mf['name']}"

            with engine_lock:
                if mf["media_type"] == "image":
                    res = engine.analyze_image(mf["path"], min_confidence=req.min_confidence)
                else:
                    res = engine.analyze_video(mf["path"], min_confidence=req.min_confidence)

            merged = {**mf, **res}
            analyzed_items.append(merged)

        job["status"] = "clustering"
        job["message"] = "Dang gom nhom cac khuon mat giong nhau..."
        groups = cluster_items(analyzed_items, similarity_threshold=req.similarity_threshold)

        job["raw_items"] = analyzed_items
        job["groups"] = groups
        job["status"] = "done"
        job["message"] = f"Hoan tat! Da phan tich {len(analyzed_items)} file thanh {max(0, len(groups) - 1)} nhom nguoi va DontSure."

        first_group = next((g for g in groups if g.get("items")), None) or (groups[0] if groups else None)
        first_preview_id = first_group["items"][0]["id"] if first_group and first_group.get("items") else None
        save_raw_scan(job_id, req.source_dir, analyzed_items)
        save_session(
            {
                "source_dir": req.source_dir,
                "similarity": req.similarity_threshold,
                "job_id": job_id,
                "scan_state": {
                    "status": job["status"],
                    "message": job["message"],
                    "total": job["total"],
                    "processed": job["processed"],
                    "current_file": job["current_file"],
                },
                "groups": groups,
                "active_group_id": first_group["id"] if first_group else None,
                "preview_file_id": first_preview_id,
                "last_move_result": None,
            }
        )
    except Exception as exc:
        job["status"] = "error"
        job["message"] = f"Loi khi quet: {str(exc)}"


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "models_ready": models_ready(),
        "engine": "SCRFD + ArcFace R50 (512-D)",
        "provider": engine.provider,
        "version": "3.0.0",
    }


@app.post("/api/scan/start")
def start_scan(req: ScanRequest):
    src = req.source_dir.strip().strip('"').strip("'")
    if not src or not os.path.isdir(src):
        raise HTTPException(status_code=400, detail="Duong dan thu muc khong hop le hoac khong ton tai.")

    req.source_dir = src
    save_session({"source_dir": src, "similarity": req.similarity_threshold})
    job_id = uuid.uuid4().hex[:10]
    SCAN_JOBS[job_id] = {
        "job_id": job_id,
        "source_dir": src,
        "status": "queued",
        "message": "Dang khoi tao phien quet...",
        "total": 0,
        "processed": 0,
        "current_file": "",
        "cancelled": False,
        "groups": [],
        "raw_items": [],
    }
    thread = threading.Thread(target=_run_scan_job, args=(job_id, req), daemon=True)
    thread.start()
    return {"job_id": job_id}


@app.get("/api/scan/status/{job_id}")
def scan_status(job_id: str):
    job = SCAN_JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Khong tim thay phien quet.")
    return {
        "job_id": job["job_id"],
        "source_dir": job["source_dir"],
        "status": job["status"],
        "message": job["message"],
        "total": job["total"],
        "processed": job["processed"],
        "current_file": job["current_file"],
        "groups": job["groups"] if job["status"] == "done" else [],
    }


@app.post("/api/scan/cancel/{job_id}")
def cancel_scan(job_id: str):
    job = SCAN_JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Khong tim thay phien quet.")
    job["cancelled"] = True
    return {"ok": True}


@app.post("/api/session/recluster")
def recluster(req: ReclusterRequest):
    job = SCAN_JOBS.get(req.job_id)
    if not job or not job.get("raw_items"):
        restored = load_raw_scan(expected_job_id=req.job_id)
        if restored and restored.get("raw_items"):
            job = {
                "job_id": req.job_id,
                "source_dir": restored.get("source_dir", ""),
                "status": "done",
                "message": "",
                "total": len(restored["raw_items"]),
                "processed": len(restored["raw_items"]),
                "current_file": "",
                "cancelled": False,
                "groups": [],
                "raw_items": restored["raw_items"],
            }
            SCAN_JOBS[req.job_id] = job
    if not job or not job.get("raw_items"):
        raise HTTPException(status_code=404, detail="Chua co du lieu phien quet de gom nhom lai.")
    groups = cluster_items(job["raw_items"], similarity_threshold=req.similarity_threshold)
    job["groups"] = groups
    save_session({"similarity": req.similarity_threshold, "groups": groups})
    return {"groups": groups}


@app.get("/api/session/latest")
def get_latest_session():
    session = load_session()
    scan_status_val = session.get("scan_state", {}).get("status")
    job_id = session.get("job_id")
    if scan_status_val in {"queued", "preparing", "discovering", "scanning", "clustering"} and job_id not in SCAN_JOBS:
        session["scan_state"] = {
            "status": "idle",
            "message": "",
            "total": 0,
            "processed": 0,
            "current_file": "",
        }
    has_raw = bool(
        job_id
        and (
            bool(SCAN_JOBS.get(job_id, {}).get("raw_items"))
            or has_raw_scan(job_id)
        )
    )
    session["has_raw_scan"] = has_raw
    return session


@app.post("/api/session/latest")
def update_latest_session(req: SessionSaveRequest):
    data = req.model_dump(exclude_unset=True, exclude={"clear_raw"})
    if req.clear_raw:
        clear_raw_scan()
    saved = save_session(data)
    return {"ok": True, "session": saved}


@app.get("/api/media/thumb/{thumb_id}")
def get_thumb(thumb_id: str):
    safe_id = "".join(ch for ch in thumb_id if ch.isalnum())
    path = THUMBS_DIR / f"{safe_id}.jpg"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Khong tim thay anh thu nho.")
    return FileResponse(path, media_type="image/jpeg")


@app.get("/api/media/file")
def get_media_file(path: str = Query(...)):
    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="File khong ton tai.")
    return FileResponse(file_path)


@app.post("/api/execute/move")
def run_move(req: MoveRequest):
    try:
        tx = execute_move(req.groups, req.source_dir, req.output_dir)
        return tx
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/history")
def list_history():
    return {"history": get_history()}


@app.post("/api/history/{tx_id}/undo")
def run_undo(tx_id: str):
    try:
        return undo_transaction(tx_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/open-folder")
def open_folder(req: OpenFolderRequest):
    folder = Path(req.path)
    if not folder.exists():
        raise HTTPException(status_code=404, detail="Thu muc khong ton tai.")
    if os.name == "nt":
        subprocess.Popen(["explorer", str(folder)])
    return {"ok": True}

