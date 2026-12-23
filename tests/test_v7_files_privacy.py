"""v7: document reading, privacy scan/clean, attachments in tasks."""

import io
import zipfile

from app.documents import attachments_context, extract_text
from app.privacy import clean_document, scan_document, style_signals


def _docx(core: str, document: str, extra: dict | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("docProps/core.xml", core)
        zf.writestr(
            "docProps/app.xml",
            "<Properties><Application>Some AI Resume Builder</Application>"
            "<Company>Secret Co</Company></Properties>",
        )
        zf.writestr("word/document.xml", document)
        for name, content in (extra or {}).items():
            zf.writestr(name, content)
    return buf.getvalue()


CORE = (
    '<cp:coreProperties xmlns:cp="x" xmlns:dc="y" xmlns:dcterms="z">'
    "<dc:creator>ChatGPT</dc:creator>"
    "<cp:lastModifiedBy>Rafay</cp:lastModifiedBy>"
    "<cp:revision>14</cp:revision>"
    "<dcterms:created>2026-01-01T10:00:00Z</dcterms:created>"
    "</cp:coreProperties>"
)
DOC = (
    '<w:document xmlns:w="x"><w:body>'
    '<w:p><w:r><w:t>My resume summary.</w:t></w:r></w:p>'
    '<w:ins w:author="ChatGPT" w:date="2026-01-01"><w:r><w:t>Added line.</w:t></w:r></w:ins>'
    '<w:del w:author="ChatGPT"><w:r><w:delText>Secret deleted line.</w:delText></w:r></w:del>'
    '<w:p w:rsidR="00AB12CD"><w:r><w:t>Experience.</w:t></w:r></w:p>'
    "</w:body></w:document>"
)


def test_extract_docx_and_csv_and_text():
    docx = extract_text("resume.docx", _docx(CORE, DOC))
    assert docx["readable"] and "My resume summary" in docx["text"]
    csv_doc = extract_text("leads.csv", b"name,city\nAcme,Dubai\n")
    assert "Acme, Dubai" in csv_doc["text"]
    txt = extract_text("notes.txt", b"Hello team")
    assert txt["words"] == 2


def test_scan_finds_footprints():
    data = _docx(CORE, DOC, {"word/comments.xml": "<w:comments/>",
                              "customXml/item1.xml": "<x/>"})
    scan = scan_document("resume.docx", data)
    labels = " | ".join(f["label"] + " " + f["value"] for f in scan["findings"])
    assert "ChatGPT" in labels
    assert "Tracked changes" in labels
    assert "Comments" in labels
    assert "Custom XML" in labels
    assert scan["cleanable"] is True


def test_clean_docx_removes_footprints():
    data = _docx(CORE, DOC, {"word/comments.xml": "<w:comments/>"})
    result = clean_document("resume.docx", data)
    cleaned = result["data"]
    with zipfile.ZipFile(io.BytesIO(cleaned)) as zf:
        names = zf.namelist()
        core = zf.read("docProps/core.xml").decode()
        doc = zf.read("word/document.xml").decode()
    assert "word/comments.xml" not in names
    assert "ChatGPT" not in core and "Rafay" not in core
    assert "Secret deleted line" not in doc
    assert "Added line" in doc  # insertions are accepted, kept
    assert "rsid" not in doc and "w:author" not in doc
    assert result["filename"].endswith("- cleaned.docx")
    after_labels = " ".join(f["label"] for f in result["after"]["findings"])
    assert "Tracked changes" not in after_labels


def test_clean_text_removes_invisible_characters():
    result = clean_document("resume.txt", "Hello\u200b world\u2060".encode())
    assert result["data"] == b"Hello world"
    assert any("invisible" in r for r in result["report"])


def test_clean_jpeg_strips_exif():
    jpeg = (
        b"\xff\xd8"
        b"\xff\xe1\x00\x10Exif\x00\x00GPSDATA1234"  # APP1, 16-byte segment
        b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00" + b"\x11\x22\xff\xd9"
    )
    result = clean_document("photo.jpg", jpeg)
    assert b"Exif" not in result["data"] and b"GPSDATA" not in result["data"]
    assert result["data"].startswith(b"\xff\xd8")


def test_style_signals_flag_generic_phrases():
    text = ("As an AI, I delve into leveraging robust synergy. " * 3)
    labels = [f["label"] for f in style_signals(text)]
    assert any("Generic" in label for label in labels)


def test_attachments_context_is_capped_and_labelled():
    ctx = attachments_context(
        [{"name": "resume.docx", "text": "Senior designer, 6 years."}]
    )
    assert "ATTACHED DOCUMENT — resume.docx" in ctx
    assert attachments_context([]) == ""


def test_run_task_stores_attachments(tmp_path, monkeypatch):
    from app.config import Settings
    from app.orchestrator import run_task

    settings = Settings(database_path=tmp_path / "runs.db")
    result = run_task(
        "Review my attached resume and improve the summary. Do not send it.",
        settings=settings,
        attachments=[{"name": "resume.docx", "kind": "Word document",
                      "words": 120, "text": "Senior product designer."}],
    )
    assert result["attachments"][0]["name"] == "resume.docx"
    assert result["team"] and result["status"] in (
        "awaiting_approval", "needs_input")
