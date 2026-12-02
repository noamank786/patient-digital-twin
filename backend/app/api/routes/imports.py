"""FastAPI router – CSV import endpoints."""
import csv
import io
import json
from fastapi import APIRouter, Depends, File, Query, UploadFile, HTTPException, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.database import get_db
from app.models.models import ImportBatch
from app.services.import_service import preview_csv, execute_import
from app.schemas.schemas import ImportPreviewResponse, ImportExecuteResponse

router = APIRouter(prefix="/import", tags=["Import"])
settings = get_settings()

MAX_BYTES = settings.upload_max_size_mb * 1024 * 1024


async def _read_limited_upload(file: UploadFile) -> bytes:
    """Validate extension and stream file bytes while enforcing MAX_BYTES."""
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted")

    if file.size is not None and file.size > MAX_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum size of {settings.upload_max_size_mb} MB",
        )

    chunks = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"File exceeds maximum size of {settings.upload_max_size_mb} MB",
            )
        chunks.append(chunk)
    return b"".join(chunks)


@router.post("/preview", response_model=ImportPreviewResponse)
async def preview_import(file: UploadFile = File(...)):
    """Validate a CSV file without writing to the database."""
    content = await _read_limited_upload(file)
    return preview_csv(content, file.filename)


@router.post("/execute", response_model=ImportExecuteResponse)
async def execute_import_endpoint(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Import a validated CSV file into the database."""
    content = await _read_limited_upload(file)
    try:
        return execute_import(db, content, file.filename)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Import failed: {str(exc)}",
        )


@router.get("/history/{batch_id}/rejected")
def download_rejected_rows(
    batch_id: int,
    format: str = Query("json", pattern="^(json|csv)$"),
    db: Session = Depends(get_db),
):
    """Download rejected row details for a historical import batch."""
    batch = db.query(ImportBatch).filter(ImportBatch.batch_id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail=f"Import batch {batch_id} not found")

    rejected = json.loads(batch.rejected_rows_json) if batch.rejected_rows_json else []
    if format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["row_number", "reason", "raw_data_json"])
        for item in rejected:
            writer.writerow([
                item.get("row_number", ""),
                item.get("reason", ""),
                json.dumps(item.get("data", {})),
            ])
        return Response(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={
                "Content-Disposition": f'attachment; filename="batch_{batch_id}_rejected.csv"'
            },
        )

    return Response(
        content=json.dumps({
            "batch_id": batch.batch_id,
            "filename": batch.filename,
            "records_rejected": batch.records_rejected,
            "rejected_rows": rejected,
        }, indent=2),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="batch_{batch_id}_rejected.json"'
        },
    )
