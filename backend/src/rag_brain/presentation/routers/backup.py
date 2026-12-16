"""HTTP router for manual `.zip` backup export and restore."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile

from rag_brain.application.use_cases.backup import (
    ExportBackupUseCase,
    ImportBackupUseCase,
)
from rag_brain.infrastructure.config.settings import Settings
from rag_brain.presentation.dependencies import (
    get_export_backup_use_case,
    get_import_backup_use_case,
    get_settings,
)
from rag_brain.presentation.schemas.backup import BackupImportResponse
from rag_brain.presentation.uploads import megabytes, read_upload_limited

router = APIRouter(prefix="/api/v1/backup", tags=["backup"])


@router.get("/export")
def export_backup(
    use_case: Annotated[ExportBackupUseCase, Depends(get_export_backup_use_case)],
) -> Response:
    """Export logical PostgreSQL tables and `data/notes/` + `data/imports/` as a `.zip` archive."""
    bundle = use_case.execute()
    return Response(
        content=bundle.zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{bundle.filename}"',
        },
    )


@router.post("/import", response_model=BackupImportResponse)
async def import_backup(
    file: Annotated[UploadFile, File(description="Portable Second Brain backup `.zip` archive")],
    use_case: Annotated[ImportBackupUseCase, Depends(get_import_backup_use_case)],
    settings: Annotated[Settings, Depends(get_settings)],
    reindex: Annotated[
        bool,
        Form(description="Rebuild vector/full-text index and semantic graph cache after restore"),
    ] = True,
) -> BackupImportResponse:
    """Validate and restore a `.zip` backup archive, optionally reindexing all documents."""
    zip_bytes = await read_upload_limited(file, megabytes(settings.max_backup_upload_mb))
    result = use_case.execute(zip_bytes, reindex=reindex)
    return BackupImportResponse.from_domain(result)
