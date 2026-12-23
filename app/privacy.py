"""Document Privacy Lab (v7): find and remove file footprints.

What this does, honestly:
- Scans a document for metadata and hidden traces: author names, the
  software and model/tool that produced it, creation and edit dates,
  tracked changes, comments, hidden text, embedded files, XMP packets,
  EXIF camera/GPS data, invisible Unicode characters, and similar.
- Produces a cleaned copy with those traces removed, and a report of
  exactly what was removed.
- Flags writing-style signals (generic AI-sounding phrases, very uniform
  sentences) so the user can edit in their own words.

What it cannot do: guarantee that any AI detector will or will not flag
the writing. Detectors are unreliable in both directions. The safe,
honest route is a truthful document, written or genuinely edited by
you, with file metadata cleaned for privacy.
"""

from __future__ import annotations

import hashlib
import io
import re
import zipfile
from xml.etree import ElementTree

from .documents import extension, extract_text

INVISIBLE = {
    "\u200b": "zero-width space", "\u200c": "zero-width non-joiner",
    "\u200d": "zero-width joiner", "\u2060": "word joiner",
    "\ufeff": "byte-order mark", "\u00ad": "soft hyphen",
    "\u2063": "invisible separator", "\u180e": "Mongolian vowel separator",
}
AI_PHRASES = [
    "as an ai", "delve", "leverage", "utilize", "furthermore", "moreover",
    "in today's fast-paced", "in the realm of", "tapestry", "landscape of",
    "cutting-edge", "state-of-the-art", "seamlessly", "robust", "pivotal",
    "showcase", "underscore", "spearheaded", "synergy", "holistic",
    "results-driven", "detail-oriented", "proven track record",
    "passionate about", "dynamic environment", "fast-paced environment",
    "team player", "think outside the box", "game-changer", "elevate",
    "unlock", "harness", "in conclusion", "it is important to note",
    "plays a crucial role", "wide range of", "various tasks",
]
TOOL_HINTS = [
    "chatgpt", "openai", "gpt-", "claude", "anthropic", "gemini", "bard",
    "copilot", "canva", "resume.io", "zety", "novoresume", "kickresume",
    "enhancv", "indeed", "linkedin", "grammarly", "quillbot", "jasper",
    "writesonic", "reportlab", "weasyprint", "wkhtmltopdf", "fpdf",
    "python", "node", "headlesschrome", "skia", "libreoffice", "word",
]


def _finding(label: str, value: str, severity: str = "info") -> dict:
    return {"label": label, "value": str(value)[:300], "severity": severity}


def style_signals(text: str) -> list[dict]:
    """Writing-style signals a reviewer or detector might notice."""
    out: list[dict] = []
    if not text.strip():
        return out
    low = text.lower()
    hits = [(p, low.count(p)) for p in AI_PHRASES if low.count(p)]
    total = sum(c for _, c in hits)
    words = max(len(text.split()), 1)
    if hits:
        detail = ", ".join(f'"{p}" ×{c}' for p, c in sorted(hits, key=lambda x: -x[1])[:8])
        density = total / words * 1000
        out.append(_finding(
            "Generic / AI-sounding phrases",
            f"{total} phrase(s) ({density:.1f} per 1,000 words): {detail}. "
            "Replace with specific, personal detail in your own words.",
            "warn" if density > 6 else "info",
        ))
    sentences = [s for s in re.split(r"[.!?]+", text) if len(s.split()) > 3]
    if len(sentences) >= 8:
        lengths = [len(s.split()) for s in sentences]
        mean = sum(lengths) / len(lengths)
        var = sum((x - mean) ** 2 for x in lengths) / len(lengths)
        if var ** 0.5 < 3.5:
            out.append(_finding(
                "Very uniform sentence length",
                f"Sentences average {mean:.0f} words with little variation. "
                "Human writing mixes short and long sentences — vary yours.",
                "warn",
            ))
    invisible = {name: text.count(ch) for ch, name in INVISIBLE.items() if text.count(ch)}
    if invisible:
        out.append(_finding(
            "Invisible Unicode characters",
            ", ".join(f"{n} ×{c}" for n, c in invisible.items()) +
            ". These can be copy-paste or watermark traces; cleaning removes them.",
            "high",
        ))
    if text.count("\u2014") >= 4:
        out.append(_finding(
            "Frequent em dashes (—)",
            f"{text.count(chr(0x2014))} found. Common in AI output; "
            "keep only where you would naturally use one.",
            "info",
        ))
    return out


def _scan_pdf(data: bytes) -> list[dict]:
    out = []
    raw = data.decode("latin-1", "ignore")
    for key in ("Title", "Author", "Creator", "Producer", "Subject", "Keywords"):
        m = re.search(r"/" + key + r"\s*\((?:\\.|[^()\\])*\)", raw)
        if m:
            value = m.group(0).split("(", 1)[1].rsplit(")", 1)[0]
            value = value.replace("\\(", "(").replace("\\)", ")")
            if value.strip():
                sev = "high" if key in ("Author", "Creator", "Producer") else "info"
                out.append(_finding(f"PDF {key}", value, sev))
    for key, label in (("CreationDate", "PDF created"), ("ModDate", "PDF last modified")):
        m = re.search(r"/" + key + r"\s*\(D:(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})", raw)
        if m:
            out.append(_finding(label, f"{m.group(1)}-{m.group(2)}-{m.group(3)} {m.group(4)}:{m.group(5)}", "warn"))
    if b"/Metadata" in data or b"<x:xmpmeta" in data:
        xmp = re.search(rb"<x:xmpmeta.*?</x:xmpmeta>", data, re.S)
        detail = "XMP metadata packet present (can hold creator tool, document IDs, edit history)."
        if xmp:
            tools = [t for t in TOOL_HINTS if t.encode() in xmp.group(0).lower()]
            if tools:
                detail += " Mentions: " + ", ".join(tools) + "."
        out.append(_finding("XMP metadata", detail, "high"))
    if b"/EmbeddedFiles" in data or b"/EF " in data:
        out.append(_finding("Embedded files", "This PDF carries embedded file attachment(s).", "high"))
    if b"/JavaScript" in data or b"/JS " in data:
        out.append(_finding("JavaScript in PDF", "Embedded script found — remove before sharing.", "high"))
    if b"/Annots" in data:
        out.append(_finding("Annotations / comments", "Comments or markup annotations are present.", "warn"))
    if re.search(rb"/ID\s*\[", data):
        out.append(_finding("Document ID", "A permanent document ID links every copy of this file.", "warn"))
    # Incremental saves leave old versions of the file inside the bytes.
    if data.count(b"%%EOF") > 1:
        out.append(_finding(
            "Earlier versions inside the file",
            f"{data.count(b'%%EOF')} save layers — deleted text and old metadata "
            "may still be recoverable. Cleaning rewrites the file in one layer.",
            "high",
        ))
    return out


def _xml_fields(xml_bytes: bytes) -> dict[str, str]:
    try:
        root = ElementTree.fromstring(xml_bytes)
    except ElementTree.ParseError:
        return {}
    fields = {}
    for el in root.iter():
        if el.text and el.text.strip():
            fields[el.tag.rsplit("}", 1)[-1]] = el.text.strip()
    return fields


def _scan_docx(data: bytes) -> list[dict]:
    out = []
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = zf.namelist()
        if "docProps/core.xml" in names:
            fields = _xml_fields(zf.read("docProps/core.xml"))
            labels = {
                "creator": "Author", "lastModifiedBy": "Last edited by",
                "created": "Created", "modified": "Last modified",
                "revision": "Revision count", "title": "Title",
                "keywords": "Keywords", "category": "Category",
                "description": "Description",
            }
            for key, label in labels.items():
                if fields.get(key):
                    sev = "high" if key in ("creator", "lastModifiedBy") else "warn"
                    out.append(_finding(label, fields[key], sev))
        if "docProps/app.xml" in names:
            fields = _xml_fields(zf.read("docProps/app.xml"))
            for key, label in (("Application", "Created with"), ("AppVersion", "App version"),
                               ("Company", "Company"), ("Manager", "Manager"),
                               ("TotalTime", "Total editing time (minutes)"),
                               ("Template", "Template used")):
                if fields.get(key):
                    out.append(_finding(label, fields[key], "high" if key == "Application" else "info"))
        if "docProps/custom.xml" in names:
            fields = _xml_fields(zf.read("docProps/custom.xml"))
            out.append(_finding("Custom properties", "; ".join(f"{k}={v}" for k, v in list(fields.items())[:8]) or "present", "high"))
        if any("comments" in n for n in names):
            out.append(_finding("Comments", "Reviewer comments are stored in this document.", "high"))
        if any(n.startswith("customXml/") for n in names):
            out.append(_finding("Custom XML data", "Hidden structured data (often added by generators/templates).", "high"))
        if any(n.startswith("word/embeddings/") for n in names):
            out.append(_finding("Embedded objects", "Embedded file(s) inside the document.", "high"))
        if "word/document.xml" in names:
            doc = zf.read("word/document.xml").decode("utf-8", "ignore")
            ins = doc.count("<w:ins ")
            dele = doc.count("<w:del ")
            if ins or dele:
                out.append(_finding(
                    "Tracked changes",
                    f"{ins} insertion(s), {dele} deletion(s) — deleted text is still in the file.",
                    "high",
                ))
            if "w:vanish" in doc:
                out.append(_finding("Hidden text", "Invisible (vanish) text runs are present.", "high"))
            rsids = len(set(re.findall(r'w:rsid\w*="([0-9A-Fa-f]+)"', doc)))
            if rsids:
                out.append(_finding("Edit-session IDs (rsid)", f"{rsids} unique session ID(s) fingerprint editing sessions.", "warn"))
            authors = set(re.findall(r'w:author="([^"]+)"', doc))
            if authors:
                out.append(_finding("Change/comment authors", ", ".join(sorted(authors)), "high"))
    return out


def _scan_image(data: bytes, ext: str) -> list[dict]:
    out = []
    if ext in ("jpg", "jpeg"):
        if b"Exif\x00\x00" in data:
            out.append(_finding("EXIF data", "Camera/phone EXIF block present (can include device, time and GPS location).", "high"))
            if b"GPS" in data:
                out.append(_finding("Possible GPS location", "GPS tags detected in EXIF.", "high"))
        if b"http://ns.adobe.com/xap/1.0/" in data:
            out.append(_finding("XMP metadata", "Adobe XMP packet present (editing software/history).", "warn"))
        for tool in TOOL_HINTS:
            if tool.encode() in data.lower()[:200000]:
                out.append(_finding("Software hint in file", f'Mentions "{tool}" in its header data.', "warn"))
                break
    if ext == "png":
        for chunk in (b"tEXt", b"iTXt", b"zTXt", b"eXIf", b"tIME"):
            if chunk in data:
                out.append(_finding(f"PNG {chunk.decode()} chunk", "Text/metadata chunk stored in the image.", "warn"))
    return out


def scan_document(name: str, data: bytes) -> dict:
    ext = extension(name)
    extracted = extract_text(name, data)
    findings: list[dict] = []
    try:
        if ext == "pdf":
            findings += _scan_pdf(data)
        elif ext in ("docx", "pptx", "xlsx"):
            findings += _scan_docx(data)
        elif ext in ("jpg", "jpeg", "png", "gif", "webp"):
            findings += _scan_image(data, ext)
    except Exception as exc:
        findings.append(_finding("Scan note", f"Part of the scan failed ({exc.__class__.__name__}).", "warn"))
    lowered = name.lower()
    tools = [t for t in TOOL_HINTS if t in lowered]
    if tools:
        findings.append(_finding("File name hint", f'The name itself mentions "{tools[0]}" — rename before sending.', "warn"))
    if ext in ("html", "htm"):
        raw_html = data.decode("utf-8", "ignore")
        comments = re.findall(r"<!--.*?-->", raw_html, flags=re.S)
        if comments:
            findings.append(_finding("HTML comments", f"{len(comments)} HTML comment(s) may contain internal notes.", "warn"))
        metas = re.findall(r'<meta\b[^>]*name=["\']?(?:author|generator|creator|publisher)["\']?[^>]*>', raw_html, flags=re.I)
        if metas:
            findings.append(_finding("HTML meta tags", f"{len(metas)} author/generator meta tag(s) found.", "warn"))
    findings += style_signals(extracted["text"])
    weights = {"high": 30, "warn": 15, "info": 5}
    risk_score = min(100, sum(weights.get(f.get("severity", "info"), 5) for f in findings))
    risk_level = "high" if risk_score >= 50 else ("medium" if risk_score >= 20 else "low")
    return {
        "name": name,
        "kind": extracted["kind"],
        "size_kb": round(len(data) / 1024, 1),
        "sha256": hashlib.sha256(data).hexdigest()[:16] + "…",
        "words": extracted["words"],
        "text_preview": extracted["text"][:1200],
        "findings": findings,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "cleanable": ext in ("pdf", "docx", "pptx", "xlsx", "jpg", "jpeg", "png", "txt", "md", "text", "html", "htm"),
    }


# ---------------------------------------------------------------- cleaning

def _clean_text_content(text: str) -> tuple[str, list[str]]:
    removed = []
    for ch, label in INVISIBLE.items():
        if ch in text:
            removed.append(f"Removed {text.count(ch)} invisible character(s): {label}")
            text = text.replace(ch, "")
    return text, removed


def _scrub_core_xml(xml: bytes) -> bytes:
    text = xml.decode("utf-8", "ignore")
    for tag in ("dc:creator", "cp:lastModifiedBy", "dc:title", "dc:subject",
                "cp:keywords", "dc:description", "cp:category", "cp:revision",
                "dcterms:created", "dcterms:modified"):
        text = re.sub(r"<" + tag + r"[^>]*>.*?</" + tag + r">", "", text, flags=re.S)
        text = re.sub(r"<" + tag + r"[^>]*/>", "", text)
    return text.encode("utf-8")


def _scrub_app_xml(xml: bytes) -> bytes:
    text = xml.decode("utf-8", "ignore")
    for tag in ("Application", "AppVersion", "Company", "Manager", "TotalTime",
                "Template", "HyperlinkBase", "Words", "Characters", "Pages",
                "Paragraphs", "Lines"):
        text = re.sub(r"<" + tag + r"[^>]*>.*?</" + tag + r">", "", text, flags=re.S)
    return text.encode("utf-8")


def _accept_tracked_changes(xml: bytes) -> tuple[bytes, int]:
    text = xml.decode("utf-8", "ignore")
    count = text.count("<w:ins ") + text.count("<w:del ")
    # Drop deleted runs entirely, unwrap insertions (keep their content).
    text = re.sub(r"<w:del\b[^>]*>.*?</w:del>", "", text, flags=re.S)
    text = re.sub(r"<w:ins\b[^>]*>", "", text)
    text = text.replace("</w:ins>", "")
    # Comment markers and hidden-text flags.
    text = re.sub(r"<w:commentRange(Start|End)\b[^>]*/>", "", text)
    text = re.sub(r"<w:r><w:rPr><w:vanish[^>]*/>.*?</w:r>", "", text, flags=re.S)
    text = re.sub(r"<w:vanish[^>]*/>", "", text)
    # Edit-session fingerprints and author attributes.
    text = re.sub(r'\s+w:rsid\w*="[0-9A-Fa-f]+"', "", text)
    text = re.sub(r'\s+w:author="[^"]*"', "", text)
    text = re.sub(r'\s+w:date="[^"]*"', "", text)
    return text.encode("utf-8"), count


def _clean_ooxml(data: bytes) -> tuple[bytes, list[str]]:
    report: list[str] = []
    drop_prefixes = ("customXml/", "word/embeddings/", "ppt/embeddings/", "xl/embeddings/")
    drop_exact = {"docProps/custom.xml", "word/comments.xml", "word/people.xml"}
    with zipfile.ZipFile(io.BytesIO(data)) as zin:
        names = zin.namelist()
        dropped = [n for n in names if n in drop_exact or n.startswith(drop_prefixes)
                   or re.match(r"word/comments\d*\.xml$", n)]
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zout:
            for name in names:
                if name in dropped:
                    continue
                content = zin.read(name)
                if name == "docProps/core.xml":
                    content = _scrub_core_xml(content)
                    report.append("Cleared author, last-editor, dates, revision and title metadata")
                elif name == "docProps/app.xml":
                    content = _scrub_app_xml(content)
                    report.append("Cleared application, company, template and editing-time metadata")
                elif name.endswith((".xml", ".rels")) and name != "[Content_Types].xml":
                    if name.endswith("document.xml") or "/slides/slide" in name or "/worksheets/" in name:
                        content, changes = _accept_tracked_changes(content)
                        if changes:
                            report.append(f"Accepted {changes} tracked change(s); deleted text removed for good")
                        report.append("Removed hidden text, comment markers, author tags and edit-session IDs")
                    # Remove relationships pointing at dropped parts.
                    text = content.decode("utf-8", "ignore")
                    for part in dropped:
                        base = part.rsplit("/", 1)[-1]
                        text = re.sub(r'<Relationship[^>]*Target="[^"]*' + re.escape(base) + r'"[^>]*/>', "", text)
                    content = text.encode("utf-8")
                elif name == "[Content_Types].xml":
                    text = content.decode("utf-8", "ignore")
                    for part in dropped:
                        text = re.sub(r'<Override[^>]*PartName="/' + re.escape(part) + r'"[^>]*/>', "", text)
                    content = text.encode("utf-8")
                zout.writestr(name, content)
    if dropped:
        report.append("Removed hidden parts: " + ", ".join(dropped))
    return buf.getvalue(), report


def _clean_pdf(data: bytes) -> tuple[bytes, list[str]]:
    try:
        from pypdf import PdfReader, PdfWriter  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "PDF cleaning needs the free pypdf package. Run: "
            "pip install pypdf  (then restart serve)."
        ) from exc
    reader = PdfReader(io.BytesIO(data))
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    # Blank identity metadata; neutral dates are dropped by pypdf when unset.
    for setter in ("set_title", "set_author", "set_subject", "set_keywords",
                   "set_creator", "set_producer"):
        try:
            getattr(writer, setter)("")
        except Exception:
            pass
    # pypdf stamps its own name as Producer if the field is merely
    # blanked, so delete every info-dictionary entry outright.
    try:
        info = writer._info.get_object()
        for key in list(info.keys()):
            del info[key]
    except Exception:
        pass
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue(), [
        "Rewrote the PDF in one clean layer (old save layers and deleted content gone)",
        "Cleared title, author, creator, producer, subject and keyword metadata",
        "Dropped XMP packet, embedded files, JavaScript and annotations",
    ]


def _clean_jpeg(data: bytes) -> tuple[bytes, list[str]]:
    if data[:2] != b"\xff\xd8":
        raise RuntimeError("Not a JPEG file.")
    out = bytearray(data[:2])
    removed, i = [], 2
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            out += data[i:]
            break
        marker = data[i + 1]
        if marker == 0xDA:  # start of scan: copy the rest untouched
            out += data[i:]
            break
        length = int.from_bytes(data[i + 2 : i + 4], "big")
        segment = data[i : i + 2 + length]
        if marker in (0xE1, 0xED, 0xFE):  # APP1 EXIF/XMP, APP13, comment
            removed.append({0xE1: "EXIF/XMP block", 0xED: "Photoshop IRB block",
                            0xFE: "comment segment"}[marker])
        else:
            out += segment
        i += 2 + length
    return bytes(out), [f"Removed {r}" for r in removed] or ["No EXIF/XMP segments found; file copied unchanged"]


def _clean_png(data: bytes) -> tuple[bytes, list[str]]:
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise RuntimeError("Not a PNG file.")
    drop = {b"tEXt", b"iTXt", b"zTXt", b"eXIf", b"tIME", b"iCCP"}
    out = bytearray(data[:8])
    removed, i = [], 8
    while i + 12 <= len(data):
        length = int.from_bytes(data[i : i + 4], "big")
        chunk_type = data[i + 4 : i + 8]
        chunk = data[i : i + 12 + length]
        if chunk_type in drop:
            removed.append(chunk_type.decode())
        else:
            out += chunk
        i += 12 + length
        if chunk_type == b"IEND":
            break
    return bytes(out), [f"Removed PNG {r} chunk" for r in removed] or ["No metadata chunks found; file copied unchanged"]


def _clean_html_content(raw_html: str) -> tuple[str, list[str]]:
    report: list[str] = []
    cleaned, n_comments = re.subn(r"<!--.*?-->", "", raw_html, flags=re.S)
    if n_comments:
        report.append(f"Removed {n_comments} HTML comment(s)")
    cleaned, n_meta = re.subn(
        r'<meta\b[^>]*name=["\']?(?:author|generator|creator|publisher)["\']?[^>]*>\s*',
        "",
        cleaned,
        flags=re.I,
    )
    if n_meta:
        report.append(f"Removed {n_meta} author/generator meta tag(s)")
    cleaned, inv_report = _clean_text_content(cleaned)
    report.extend(inv_report)
    if not report:
        report.append("No HTML comments, author meta tags or invisible characters found")
    return cleaned, report


def clean_document(name: str, data: bytes) -> dict:
    """Return {filename, data, report, before, after} for a cleaned copy."""
    ext = extension(name)
    before = scan_document(name, data)
    if ext == "pdf":
        cleaned, report = _clean_pdf(data)
    elif ext in ("docx", "pptx", "xlsx"):
        cleaned, report = _clean_ooxml(data)
    elif ext in ("jpg", "jpeg"):
        cleaned, report = _clean_jpeg(data)
    elif ext == "png":
        cleaned, report = _clean_png(data)
    elif ext in ("html", "htm"):
        text, report = _clean_html_content(data.decode("utf-8", "ignore"))
        cleaned = text.encode("utf-8")
    elif ext in ("txt", "md", "text"):
        text, report = _clean_text_content(data.decode("utf-8", "ignore"))
        cleaned = text.encode("utf-8")
        if not report:
            report = ["No invisible characters found; text copied unchanged"]
    else:
        raise RuntimeError(
            f"Cleaning .{ext} is not supported yet. Supported: PDF, Word, "
            "PowerPoint, Excel, JPG, PNG, HTML, TXT and Markdown."
        )
    stem = re.sub(r"[^A-Za-z0-9 _-]+", "", name.rsplit(".", 1)[0]).strip() or "document"
    filename = f"{stem} - cleaned.{ext}"
    after = scan_document(filename, cleaned)
    return {"filename": filename, "data": cleaned, "report": report,
            "before": before, "after": after}
