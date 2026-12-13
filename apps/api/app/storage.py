"""Content-addressed file storage for documents (Spec 0 §3.8). Bytes live in `file_blobs` (D76)."""
import hashlib
from pathlib import Path

from fastapi import Request, Response
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import Document, FileBlob

EXT = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp",
       "audio/webm": "webm", "audio/mp4": "m4a", "audio/mpeg": "mp3", "audio/wav": "wav", "audio/ogg": "ogg"}


def base_mime(mime: str) -> str:
    return (mime or "application/octet-stream").split(";")[0].strip().lower()


def pdf_page_count(data: bytes) -> int | None:
    try:
        import pymupdf
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            return doc.page_count
    except Exception:  # noqa: BLE001
        return None


async def save_blob(db: AsyncSession, data: bytes) -> str:
    sha = hashlib.sha256(data).hexdigest()
    insert = pg_insert if db.bind.dialect.name == "postgresql" else sqlite_insert
    # identical bytes (e.g. two students taking the sample report at once) share one row
    await db.execute(insert(FileBlob).values(sha256=sha, data=data).on_conflict_do_nothing())
    return sha


async def store_document(db: AsyncSession, *, owner_id: str, data: bytes, mime: str, filename: str, kind: str,
                         parent_type: str | None = None, parent_id: str | None = None) -> Document:
    sha = await save_blob(db, data)
    doc = Document(owner_id=owner_id, parent_type=parent_type, parent_id=parent_id, kind=kind, filename=filename,
                   mime=base_mime(mime), bytes=len(data), sha256=sha, storage_path=f"db:{sha}",
                   page_count=pdf_page_count(data) if base_mime(mime) == "application/pdf" else None,
                   status="ready" if kind != "report" else "uploaded")
    db.add(doc)
    await db.flush()
    return doc


async def read_document(db: AsyncSession, doc: Document) -> bytes:
    blob = await db.get(FileBlob, doc.sha256)
    if blob:
        return blob.data
    return Path(doc.storage_path).read_bytes()      # rows written before D76 point at a local file


async def file_response(request: Request, db: AsyncSession, doc: Document, *, download: bool = False) -> Response:
    """The document's bytes, with single-range support (Safari won't play <audio> without 206 answers)."""
    data = await read_document(db, doc)
    headers = {"Accept-Ranges": "bytes", "Cache-Control": "private, max-age=3600"}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="{doc.filename.replace(chr(34), "")}"'
    rng = request.headers.get("range", "")
    if rng.startswith("bytes=") and "," not in rng:
        start_s, _, end_s = rng[6:].partition("-")
        try:
            if start_s:
                start, end = int(start_s), min(int(end_s) if end_s else len(data) - 1, len(data) - 1)
            else:                                    # bytes=-N: the last N bytes
                start, end = max(len(data) - int(end_s), 0), len(data) - 1
        except ValueError:
            start, end = 0, -1
        if not 0 <= start <= end:
            return Response(status_code=416, headers={"Content-Range": f"bytes */{len(data)}"})
        headers["Content-Range"] = f"bytes {start}-{end}/{len(data)}"
        return Response(data[start:end + 1], status_code=206, media_type=doc.mime, headers=headers)
    return Response(data, media_type=doc.mime, headers=headers)
