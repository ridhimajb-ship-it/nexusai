import re
import unicodedata
from io import BytesIO
from pathlib import Path

from fastapi import HTTPException

from pypdf import PdfReader

from app.core.db import settings


def extract(name: str, mime: str, raw: bytes) -> tuple[int, list[tuple[int, str]]]:
    suffix = Path(name).suffix.lower()
    types = {".txt": "text/plain", ".pdf": "application/pdf"}
    if (suffix not in types or len(name) > 255 or re.search(r'[/\\:\x00-\x1f]', name)
            or mime.split(";")[0] not in ("application/octet-stream", types[suffix])):
        raise HTTPException(415, "Use a PDF or UTF-8 TXT file")
    if not raw:
        raise HTTPException(422, "Empty file")
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size, chunk_overlap=settings.chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""], keep_separator="end")
    chunks = []
    total = 0
    try:
        if suffix == ".pdf":
            if not raw.startswith(b"%PDF-"):
                raise ValueError
            reader = PdfReader(BytesIO(raw))
            if reader.is_encrypted or len(reader.pages) > 300:
                raise HTTPException(422, "Use an unencrypted PDF up to 300 pages")
            pages = (page.extract_text() for page in reader.pages)
        else:
            if raw.startswith(b"%PDF-") or re.search(rb"[\x00-\x08\x0e-\x1f]", raw):
                raise ValueError
            pages = iter([raw.decode("utf-8-sig")])
        for number, page in enumerate(pages, 1):
            total += len(page)
            if total > 1_000_000:
                raise HTTPException(413, "Extracted text too large")
            clean = unicodedata.normalize("NFC", page.replace("\x00", ""))
            clean = re.sub(r"[^\S\n]+", " ", clean.replace("\r\n", "\n").replace("\r", "\n"))
            clean = re.sub(r"\n{3,}", "\n\n", clean).strip()
            chunks.extend((number, s) for s in splitter.split_text(clean))
            if len(chunks) > 3000:
                raise HTTPException(413, "Too many chunks")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, "Unreadable PDF or invalid UTF-8 text") from None
    if not chunks:
        raise HTTPException(422, "No extractable text")
    return number, chunks
