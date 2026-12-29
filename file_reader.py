# Opens an uploaded file and returns its plain text,
# so the classifier (which only understands text) can read it.

import io
from pypdf import PdfReader
from docx import Document


def read_txt(data: bytes) -> str:
    # turn raw bytes into text and ignore any odd characters
    return data.decode("utf-8", errors="ignore")


def read_pdf(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    pages = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")  # some pages have no text
    return "\n".join(pages)


def read_docx(data: bytes) -> str:
    doc = Document(io.BytesIO(data))
    paragraphs = [p.text for p in doc.paragraphs]
    return "\n".join(paragraphs)


def extract_text(filename: str, data: bytes) -> str:
    # Pick the right opener based on the file's ending.
    name = filename.lower()
    if name.endswith(".pdf"):
        return read_pdf(data)
    if name.endswith(".docx"):
        return read_docx(data)
    if name.endswith(".txt"):
        return read_txt(data)
    # anything else: just try to read it as plain text
    return read_txt(data)