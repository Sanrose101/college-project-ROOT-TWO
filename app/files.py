import os
import re
import uuid
import zipfile
from xml.sax.saxutils import escape

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "uploads")
WORD_EXT = {"doc", "docx"}


def save_word(file):
    if not file or not file.filename:
        return None, None
    raw = file.filename
    if "." not in raw:
        return None, None
    ext = raw.rsplit(".", 1)[1].lower()
    if ext not in WORD_EXT:
        return None, None
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    stored = f"{uuid.uuid4().hex}.{ext}"
    file.save(os.path.join(UPLOAD_DIR, stored))
    clean = os.path.basename(raw).replace("\\", "").replace("/", "")
    return stored, clean or f"file.{ext}"


def write_docx(path, title, paragraphs):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    chunks = []
    for line in [title, *paragraphs]:
        if line is None:
            continue
        text = escape(str(line))
        chunks.append(f'<w:p><w:r><w:t xml:space="preserve">{text}</w:t></w:r></w:p>')
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'<w:body>{"".join(chunks)}<w:sectPr/></w:body></w:document>'
    )
    types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", document)


def safe_stored_name(name: str) -> bool:
    return bool(re.fullmatch(r"[a-f0-9]{32}\.(doc|docx)", name or ""))
