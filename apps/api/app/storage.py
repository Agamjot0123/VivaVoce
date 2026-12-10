"""Content-addressed file storage for documents (Spec 0 §3.8)."""
import hashlib
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.core import Document

EXT = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp",
       "audio/webm": "webm", "audio/mp4": "m4a", "audio/mpeg": "mp3", "audio/wav": "wav", "audio/ogg": "ogg"}


def base_mime(mime: str) -> str:
    return (mime or "application/octet-stream").split(";")[0].strip().lower()


def save_bytes(data: bytes, mime: str) -> tuple[str, str]:
    sha = hashlib.sha256(data).hexdigest()
    ext = EXT.get(base_mime(mime), "bin")
    path = Path(settings.upload_dir) / sha[:2] / f"{sha}.{ext}"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(data)
    return sha, str(path)


def pdf_page_count(data: bytes) -> int | None:
    try:
        import pymupdf
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            return doc.page_count
    except Exception:  # noqa: BLE001
        return None


async def store_document(db: AsyncSession, *, owner_id: str, data: bytes, mime: str, filename: str, kind: str,
                         parent_type: str | None = None, parent_id: str | None = None) -> Document:
    sha, path = save_bytes(data, mime)
    doc = Document(owner_id=owner_id, parent_type=parent_type, parent_id=parent_id, kind=kind, filename=filename,
                   mime=base_mime(mime), bytes=len(data), sha256=sha, storage_path=path,
                   page_count=pdf_page_count(data) if base_mime(mime) == "application/pdf" else None,
                   status="ready" if kind != "report" else "uploaded")
    db.add(doc)
    await db.flush()
    return doc


def read_document(doc: Document) -> bytes:
    return Path(doc.storage_path).read_bytes()
