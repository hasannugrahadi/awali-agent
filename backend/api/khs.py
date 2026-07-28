"""Endpoint upload file KHS PDF."""

import uuid
from pathlib import Path

from fastapi import APIRouter, File, UploadFile, HTTPException

router = APIRouter(prefix="/khs", tags=["KHS"])

UPLOAD_DIR = Path("/tmp/awali_khs")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

@router.post("/upload")
async def upload_khs(file: UploadFile = File(...)):
    filename = file.filename

    # Validasi ekstensi + pastikan filename ada
    if not filename or not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Hanya file PDF yang diperbolehkan.")

    # Beri nama unik agar tidak collision
    safe_name = Path(filename).name
    unique_name = f"{uuid.uuid4().hex}_{safe_name}"
    file_path = UPLOAD_DIR / unique_name

    try:
        content = await file.read()
        file_path.write_bytes(content)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gagal menyimpan file: {e}")

    return {
        "status": "success",
        "file_path": str(file_path),
        "original_name": filename,
    }
