"""Read uploaded documents in memory. OCR is not supported."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
from urllib.parse import urlsplit

MAX_BYTES = 8 * 1024 * 1024
MAX_TEXT = 60000

class ResumeError(ValueError):
    pass

def web_link(value):
    if not isinstance(value,str):
        return None
    try:
        parsed = urlsplit(value)
        return value if parsed.scheme.lower() in ("https","http") and parsed.netloc else None
    except ValueError:
        return None

def docx_text(document):
    """Read paragraphs in document order, including hyperlinks and text boxes."""
    from docx.oxml.ns import qn
    def read_part(root, part):
        lines = []
        for paragraph in root.iter(qn("w:p")):
            words = []
            for node in paragraph.iter():
                if node.tag not in (qn("w:t"),qn("w:tab"),qn("w:br"),qn("w:hyperlink")):
                    continue
                parent = node.getparent()
                while parent is not None and parent.tag != qn("w:p"):
                    parent = parent.getparent()
                if parent is not paragraph:
                    continue
                if node.tag == qn("w:t"):
                    words.append(node.text or "")
                elif node.tag in (qn("w:tab"),qn("w:br")):
                    words.append(" ")
                else:
                    rel = part.rels.get(node.get(qn("r:id")))
                    url = web_link(rel.target_ref) if rel and rel.is_external else None
                    if url:
                        words.append(" " + url + " ")
            if "".join(words).strip():
                lines.append("".join(words).strip())
        return lines
    lines = read_part(document.element.body,document.part)
    for rel in document.part.rels.values():
        if rel.reltype.endswith(("/header","/footer")):
            lines.extend(read_part(rel.target_part.element,rel.target_part))
    return "\n".join(lines)

def parse_resume(filename: str, content: bytes) -> str:
    if not content or len(content) > MAX_BYTES:
        raise ResumeError("Upload a nonempty file smaller than 8 MB.")
    suffix = Path(filename).suffix.lower()
    try:
        if suffix == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(BytesIO(content))
            if reader.is_encrypted:
                raise ResumeError("Password protected PDFs are not supported.")
            if len(reader.pages) > 50:
                raise ResumeError("Please upload a resume of at most 50 pages.")
            pages = []
            for page in reader.pages:
                page_text = page.extract_text() or ""
                if page_text.strip():
                    pages.append(page_text)
                annotations = page.get("/Annots")
                if annotations:
                    for annotation in annotations.get_object():
                        try:
                            item = annotation.get_object()
                            action = item.get("/A")
                            if action:
                                url = web_link(action.get_object().get("/URI"))
                                if url and page_text.strip():
                                    pages.append(url)
                        except (AttributeError,TypeError,ValueError):
                            continue
            text = "\n".join(pages)
        elif suffix == ".docx":
            from docx import Document
            with ZipFile(BytesIO(content)) as archive:
                if sum(i.file_size for i in archive.infolist()) > 32 * 1024 * 1024:
                    raise ResumeError("The document is too large when unpacked.")
            doc = Document(BytesIO(content))
            text = docx_text(doc)
        else:
            raise ResumeError("Please upload a PDF or DOCX file.")
    except ResumeError:
        raise
    except Exception:
        raise ResumeError("This file could not be read. Try a valid PDF or DOCX.") from None
    if not text.strip():
        raise ResumeError("No readable text found. Scanned PDFs need a text version.")
    if len(text) > MAX_TEXT:
        raise ResumeError("This document contains too much text. Upload a shorter resume.")
    return text.strip()
