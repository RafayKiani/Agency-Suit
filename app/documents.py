"""Document reading for Agent Agency v7.

Reads the files a user attaches to a task or scans in the Privacy Lab,
using only the standard library (plus pypdf for PDFs when installed).
Nothing is uploaded anywhere: the dashboard sends the file to this local
server, the text is extracted here, and only that text joins the task.
"""

from __future__ import annotations

import csv
import io
import json
import re
import zipfile
import zlib
from html.parser import HTMLParser
from xml.etree import ElementTree

MAX_TEXT_CHARS = 60_000
TEXT_EXTS = {
    "txt", "md", "markdown", "text", "log", "csv", "tsv", "json", "xml",
    "html", "htm", "rtf", "py", "js", "ts", "css", "yml", "yaml", "ini",
    "eml", "srt", "vtt",
}
IMAGE_EXTS = {"png", "jpg", "jpeg", "gif", "webp", "bmp"}


def extension(name: str) -> str:
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def _cap(text: str) -> str:
    text = re.sub(r"\n{3,}", "\n\n", text or "").strip()
    if len(text) > MAX_TEXT_CHARS:
        text = text[:MAX_TEXT_CHARS] + "\n\n[Truncated: document is longer than 60,000 characters.]"
    return text


def _xml_text(xml_bytes: bytes, tags: tuple[str, ...]) -> str:
    """Join the text of the given local tag names, paragraph-aware."""
    try:
        root = ElementTree.fromstring(xml_bytes)
    except ElementTree.ParseError:
        return ""
    parts: list[str] = []
    for el in root.iter():
        local = el.tag.rsplit("}", 1)[-1]
        if local in tags and el.text:
            parts.append(el.text)
        if local in ("p", "row", "tr"):
            parts.append("\n")
    return "".join(parts)


def _docx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = zf.namelist()
        chunks = []
        for part in ("word/document.xml",):
            if part in names:
                chunks.append(_xml_text(zf.read(part), ("t",)))
        for part in sorted(n for n in names if re.match(r"word/(header|footer)\d*\.xml$", n)):
            chunks.append(_xml_text(zf.read(part), ("t",)))
        return "\n".join(c for c in chunks if c.strip())


def _pptx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        slides = sorted(
            (n for n in zf.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)),
            key=lambda n: int(re.search(r"(\d+)", n).group(1)),
        )
        out = []
        for i, slide in enumerate(slides, 1):
            text = _xml_text(zf.read(slide), ("t",)).strip()
            if text:
                out.append(f"Slide {i}:\n{text}")
        return "\n\n".join(out)


def _xlsx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = zf.namelist()
        shared: list[str] = []
        if "xl/sharedStrings.xml" in names:
            root = ElementTree.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root:
                shared.append("".join(t.text or "" for t in si.iter() if t.tag.rsplit("}", 1)[-1] == "t"))
        out = []
        sheets = sorted(n for n in names if re.match(r"xl/worksheets/sheet\d+\.xml$", n))
        for sheet in sheets:
            root = ElementTree.fromstring(zf.read(sheet))
            rows = []
            for row in root.iter():
                if row.tag.rsplit("}", 1)[-1] != "row":
                    continue
                cells = []
                for cell in row:
                    if cell.tag.rsplit("}", 1)[-1] != "c":
                        continue
                    value = ""
                    for child in cell:
                        local = child.tag.rsplit("}", 1)[-1]
                        if local == "v" and child.text is not None:
                            value = shared[int(child.text)] if cell.get("t") == "s" and child.text.isdigit() and int(child.text) < len(shared) else child.text
                        elif local == "is":
                            value = "".join(t.text or "" for t in child.iter() if t.tag.rsplit("}", 1)[-1] == "t")
                    cells.append(value)
                if any(cells):
                    rows.append(", ".join(cells))
            if rows:
                out.append("\n".join(rows))
        return "\n\n".join(out)


def _pdf_text_fallback(data: bytes) -> str:
    """Best-effort PDF text without pypdf: inflate streams, pull Tj/TJ strings."""
    out: list[str] = []
    for match in re.finditer(rb"stream\r?\n(.*?)endstream", data, re.S):
        raw = match.group(1)
        try:
            raw = zlib.decompress(raw)
        except zlib.error:
            pass
        for s in re.findall(rb"\((?:\\.|[^()\\])*\)\s*Tj", raw):
            inner = s[1 : s.rindex(b")")]
            inner = inner.replace(b"\\(", b"(").replace(b"\\)", b")").replace(b"\\\\", b"\\")
            out.append(inner.decode("latin-1", "ignore"))
        for arr in re.findall(rb"\[(.*?)\]\s*TJ", raw, re.S):
            pieces = re.findall(rb"\((?:\\.|[^()\\])*\)", arr)
            out.append("".join(p[1:-1].decode("latin-1", "ignore") for p in pieces))
    return " ".join(out)


def _pdf_text(data: bytes) -> tuple[str, str]:
    try:
        from pypdf import PdfReader  # type: ignore

        reader = PdfReader(io.BytesIO(data))
        pages = [(page.extract_text() or "") for page in reader.pages[:80]]
        return "\n\n".join(p for p in pages if p.strip()), f"{len(reader.pages)} page(s), read with pypdf"
    except ImportError:
        return _pdf_text_fallback(data), "basic reader (install pypdf for full PDF text: pip install pypdf)"
    except Exception as exc:  # encrypted or damaged
        return "", f"could not read PDF text ({exc.__class__.__name__})"


class _TextHTML(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.skip = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip = True
        if tag in ("p", "br", "li", "tr", "h1", "h2", "h3"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = False

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.parts.append(data.strip() + " ")


def _rtf_text(data: bytes) -> str:
    text = data.decode("latin-1", "ignore")
    text = re.sub(r"\\par[d]?\b", "\n", text)
    text = re.sub(r"\\'[0-9a-fA-F]{2}", " ", text)
    text = re.sub(r"\\[a-zA-Z]+-?\d* ?", "", text)
    return text.replace("{", "").replace("}", "")


def image_size(data: bytes, ext: str) -> str:
    try:
        if ext == "png" and data[:8] == b"\x89PNG\r\n\x1a\n":
            w = int.from_bytes(data[16:20], "big")
            h = int.from_bytes(data[20:24], "big")
            return f"{w}×{h}px"
        if ext in ("jpg", "jpeg"):
            i = 2
            while i + 9 < len(data):
                if data[i] != 0xFF:
                    i += 1
                    continue
                marker = data[i + 1]
                length = int.from_bytes(data[i + 2 : i + 4], "big")
                if marker in (0xC0, 0xC1, 0xC2):
                    h = int.from_bytes(data[i + 5 : i + 7], "big")
                    w = int.from_bytes(data[i + 7 : i + 9], "big")
                    return f"{w}×{h}px"
                i += 2 + length
        if ext == "gif" and data[:6] in (b"GIF87a", b"GIF89a"):
            w = int.from_bytes(data[6:8], "little")
            h = int.from_bytes(data[8:10], "little")
            return f"{w}×{h}px"
    except Exception:
        pass
    return ""


def extract_text(name: str, data: bytes) -> dict:
    """Return {name, kind, text, words, note} for an attached file."""
    ext = extension(name)
    kind, text, note = ext or "file", "", ""
    try:
        if ext == "pdf":
            kind = "PDF document"
            text, note = _pdf_text(data)
        elif ext == "docx":
            kind, text = "Word document", _docx_text(data)
        elif ext == "pptx":
            kind, text = "PowerPoint deck", _pptx_text(data)
        elif ext == "xlsx":
            kind, text = "Excel workbook", _xlsx_text(data)
        elif ext in IMAGE_EXTS:
            kind = "Image"
            note = ("Image attached " + image_size(data, ext) +
                    ". Agents see its name and size; for text inside the image, "
                    "use the Privacy Lab OCR in the web workspace or paste the text.").strip()
        elif ext in ("html", "htm"):
            parser = _TextHTML()
            parser.feed(data.decode("utf-8", "ignore"))
            kind, text = "Web page (HTML)", "".join(parser.parts)
        elif ext == "rtf":
            kind, text = "Rich text document", _rtf_text(data)
        elif ext == "csv" or ext == "tsv":
            raw = data.decode("utf-8", "ignore")
            rows = list(csv.reader(io.StringIO(raw), delimiter="\t" if ext == "tsv" else ","))
            kind = "Spreadsheet (CSV)"
            text = "\n".join(", ".join(r) for r in rows[:400])
            note = f"{len(rows)} row(s)"
        elif ext == "json":
            raw = data.decode("utf-8", "ignore")
            try:
                text = json.dumps(json.loads(raw), indent=2)[:MAX_TEXT_CHARS]
            except json.JSONDecodeError:
                text = raw
            kind = "JSON data"
        elif ext in TEXT_EXTS:
            kind = "Text document"
            text = data.decode("utf-8", "ignore")
        else:
            note = (f".{ext} files cannot be read as text yet. "
                    "Convert to PDF, Word, Excel, PowerPoint, CSV or text, "
                    "or paste the key content into the task.")
    except Exception as exc:
        note = f"could not read this file ({exc.__class__.__name__}: {exc})"
        text = ""
    text = _cap(text)
    words = len(text.split()) if text else 0
    lines = len(text.splitlines()) if text else 0
    chars = len(text)
    return {
        "name": name,
        "kind": kind,
        "text": text,
        "words": words,
        "lines": lines,
        "chars": chars,
        "stats": {"words": words, "lines": lines, "chars": chars},
        "note": note,
        "readable": bool(text),
    }


def attachments_context(attachments: list[dict] | None, cap: int = 7000) -> str:
    """Compact document block handed to every agent in the team."""
    if not attachments:
        return ""
    parts, used = [], 0
    for att in attachments:
        text = str(att.get("text") or "").strip()
        if not text:
            continue
        room = cap - used
        if room <= 200:
            break
        snippet = text[:room]
        parts.append(f"ATTACHED DOCUMENT — {att.get('name', 'file')}:\n{snippet}")
        used += len(snippet)
    if not parts:
        return ""
    return ("The user attached document(s) below. Treat them as the source "
            "of truth for this task; quote or cite them, and never invent "
            "details that are not in them.\n\n" + "\n\n".join(parts))
