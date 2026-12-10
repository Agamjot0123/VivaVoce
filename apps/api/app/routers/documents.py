"""Spec 0 §3.8 — documents (report upload; audio is stored internally by the viva routes)."""
from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_db
from app.deps import current_user
from app.errors import InvalidInput, NotFound, TooLarge
from app.models.core import Document, User
from app.storage import base_mime, store_document

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])
ACCEPT = {"application/pdf", "image/jpeg", "image/png", "image/webp"}


def doc_out(d: Document) -> dict:
    return {"id": d.id, "kind": d.kind, "filename": d.filename, "mime": d.mime, "bytes": d.bytes,
            "sha256": d.sha256, "page_count": d.page_count, "status": d.status,
            "parent_type": d.parent_type, "parent_id": d.parent_id}


def can_read(user: User, doc: Document) -> bool:
    return user.role == "instructor" or doc.owner_id == user.id


@router.post("")
async def upload(file: UploadFile = File(...), kind: str = Form(...), parent_type: str | None = Form(None),
                 parent_id: str | None = Form(None), db: AsyncSession = Depends(get_db),
                 user: User = Depends(current_user)):
    mime = base_mime(file.content_type or "")
    if mime not in ACCEPT:
        raise InvalidInput("Only PDF or image files are accepted")
    data = await file.read()
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise TooLarge(f"Maximum {settings.max_upload_mb} MB")
    doc = await store_document(db, owner_id=user.id, data=data, mime=mime, filename=file.filename or "upload",
                               kind=kind, parent_type=parent_type, parent_id=parent_id or None)
    await db.commit()
    return doc_out(doc)


@router.get("/{doc_id}")
async def get_document(doc_id: str, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    doc = await db.get(Document, doc_id)
    if not doc or not can_read(user, doc):
        raise NotFound()
    return {**doc_out(doc), "ocr_text": doc.ocr_text}


@router.get("/{doc_id}/file")
async def get_file(doc_id: str, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    doc = await db.get(Document, doc_id)
    if not doc or not can_read(user, doc):
        raise NotFound()
    return FileResponse(doc.storage_path, media_type=doc.mime, filename=doc.filename)
