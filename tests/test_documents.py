# 文档正文提取：DOCX / XLSX / PPTX / PDF 与 read_file 接入
import zipfile
from pathlib import Path

import pytest

from QvQChat.chat.documents import DocumentText
from QvQChat.tools_builtin import files as file_tools

from fakes import FakeMain, make_ctx


@pytest.fixture()
def ctx(tmp_path):
    return make_ctx(FakeMain(file_workdir=str(tmp_path / "work")))


def _zip(path: Path, members: dict[str, str]) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return path


def _docx(path: Path) -> Path:
    return _zip(path, {
        "word/document.xml": (
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:body><w:p><w:r><w:t>标题</w:t></w:r></w:p>"
            "<w:p><w:r><w:t>第一段</w:t></w:r><w:r><w:tab/><w:t>甲</w:t></w:r></w:p>"
            "</w:body></w:document>"
        ),
    })


def _xlsx(path: Path) -> Path:
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    pkg = "http://schemas.openxmlformats.org/package/2006/relationships"
    return _zip(path, {
        "xl/workbook.xml": (
            f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets>'
            '<sheet name="数据" r:id="rId1"/></sheets></workbook>'
        ),
        "xl/_rels/workbook.xml.rels": (
            f'<Relationships xmlns="{pkg}">'
            '<Relationship Id="rId1" Target="worksheets/sheet1.xml"/>'
            "</Relationships>"
        ),
        "xl/sharedStrings.xml": (
            f'<sst xmlns="{main}"><si><t>名称</t></si><si><t>苹果</t></si></sst>'
        ),
        "xl/worksheets/sheet1.xml": (
            f'<worksheet xmlns="{main}"><sheetData>'
            '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1"><v>3</v></c></row>'
            '<row r="2"><c r="A2" t="s"><v>1</v></c></row>'
            "</sheetData></worksheet>"
        ),
    })


def _pptx(path: Path) -> Path:
    drawing = "http://schemas.openxmlformats.org/drawingml/2006/main"
    return _zip(path, {
        "ppt/slides/slide1.xml": (
            f'<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
            f'xmlns:a="{drawing}"><a:p><a:r><a:t>第一页</a:t></a:r></a:p></p:sld>'
        ),
    })


def test_docx_text(tmp_path):
    text = DocumentText.extract(_docx(tmp_path / "a.docx"), 1000)
    assert "标题" in text
    assert "第一段" in text
    assert "甲" in text


def test_xlsx_text(tmp_path):
    text = DocumentText.extract(_xlsx(tmp_path / "a.xlsx"), 1000)
    assert "[数据]" in text
    assert "A1: 名称" in text
    assert "B1: 3" in text
    assert "A2: 苹果" in text


def test_pptx_text(tmp_path):
    text = DocumentText.extract(_pptx(tmp_path / "a.pptx"), 1000)
    assert "[Slide 1]" in text
    assert "第一页" in text


def test_pdf_text_or_empty_notice(tmp_path):
    pypdf = pytest.importorskip("pypdf")
    target = tmp_path / "a.pdf"
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=200, height=200)
    with target.open("wb") as fh:
        writer.write(fh)
    text = DocumentText.extract(target, 1000)
    assert text.startswith("[PDF has no extractable text")


def test_legacy_binary_rejected(tmp_path):
    target = tmp_path / "a.doc"
    target.write_bytes(b"\xd0\xcf\x11\xe0")
    with pytest.raises(ValueError, match="legacy binary"):
        DocumentText.extract(target)


def test_truncation(tmp_path):
    text = DocumentText.extract(_docx(tmp_path / "a.docx"), 4)
    assert text.endswith("chars]")
    assert len(text) < 100


async def test_read_file_extracts_document(ctx, tmp_path):
    source = _docx(tmp_path / "source.docx")
    root = file_tools.sandbox_root(ctx) / "uploads"
    root.mkdir(parents=True)
    target = root / "报告.docx"
    target.write_bytes(source.read_bytes())
    text = await file_tools.read_file(ctx, "uploads/报告.docx")
    assert "标题" in text


async def test_read_file_legacy_hint(ctx, tmp_path):
    root = file_tools.sandbox_root(ctx) / "uploads"
    root.mkdir(parents=True)
    (root / "old.doc").write_bytes(b"\xd0\xcf\x11\xe0")
    with pytest.raises(ValueError, match="legacy binary"):
        await file_tools.read_file(ctx, "uploads/old.doc")
