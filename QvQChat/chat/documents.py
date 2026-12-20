"""文档正文提取：PDF / DOCX / XLSX / PPTX 转为纯文本供 ``read_file`` 返回。"""

from __future__ import annotations

import posixpath
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from ..shared.constants import DOC_MAX_PDF_PAGES, DOC_MAX_XML_BYTES

__all__ = ["DocumentText"]

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_X = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_PR = "{http://schemas.openxmlformats.org/package/2006/relationships}"


class DocumentText:
    """按扩展名提取文档正文。

    :param path: 本地文档路径
    :param max_chars: 返回文本上限
    :return: 纯文本；非文档扩展名返回 ``None``
    :raises ValueError: 文档损坏、加密或旧版二进制格式不受支持
    """

    SUFFIXES = {".pdf", ".docx", ".xlsx", ".pptx"}
    LEGACY_SUFFIXES = {".doc", ".xls", ".ppt"}

    @classmethod
    def is_supported(cls, path: Path) -> bool:
        """判断路径是否为可提取正文的文档。

        :param path: 文件路径
        :return: 扩展名受支持时为 ``True``
        """
        return path.suffix.lower() in cls.SUFFIXES

    @classmethod
    def extract(cls, path: Path, max_chars: int = 20000) -> str | None:
        """读取文档并返回正文。

        :param path: 文件路径
        :param max_chars: 文本字符上限
        :return: 纯文本；非文档扩展名返回 ``None``
        :raises ValueError: 文档损坏、加密或旧版格式不受支持
        """
        suffix = path.suffix.lower()
        if suffix in cls.LEGACY_SUFFIXES:
            raise ValueError(f"{suffix} is a legacy binary format; convert it to {suffix}x before reading")
        if suffix == ".pdf":
            return cls._pdf(path, max_chars)
        if suffix == ".docx":
            return cls._docx(path, max_chars)
        if suffix == ".xlsx":
            return cls._xlsx(path, max_chars)
        if suffix == ".pptx":
            return cls._pptx(path, max_chars)
        return None

    @classmethod
    def _zip(cls, path: Path) -> zipfile.ZipFile:
        try:
            archive = zipfile.ZipFile(path)
        except zipfile.BadZipFile as e:
            raise ValueError(f"corrupted or invalid document: {path.name} ({e})")
        for info in archive.infolist():
            if info.file_size > DOC_MAX_XML_BYTES:
                archive.close()
                raise ValueError(
                    f"document part too large ({info.filename}: {info.file_size} bytes, limit {DOC_MAX_XML_BYTES})"
                )
        return archive

    @classmethod
    def _xml(cls, data: bytes) -> ElementTree.Element:
        try:
            return ElementTree.fromstring(data)
        except ElementTree.ParseError as e:
            raise ValueError(f"invalid document XML: {e}")

    @classmethod
    def _finish(cls, lines: list[str], max_chars: int) -> str:
        text = "\n".join(line for line in lines if line.strip())
        text = re.sub(r"\n{4,}", "\n\n\n", text).strip()
        if len(text) > max_chars:
            text = text[:max_chars] + f"\n…[truncated at {max_chars} chars]"
        return text

    @classmethod
    def _docx(cls, path: Path, max_chars: int) -> str:
        with cls._zip(path) as archive:
            try:
                data = archive.read("word/document.xml")
            except KeyError:
                raise ValueError(f"invalid docx: word/document.xml missing in {path.name}")
        root = cls._xml(data)
        lines: list[str] = []
        for paragraph in root.iter(f"{_W}p"):
            parts: list[str] = []
            for node in paragraph.iter():
                if node.tag == f"{_W}t":
                    parts.append(node.text or "")
                elif node.tag == f"{_W}tab":
                    parts.append("\t")
                elif node.tag in (f"{_W}br", f"{_W}cr"):
                    parts.append("\n")
            lines.append("".join(parts))
        text = cls._finish(lines, max_chars)
        return text or "[empty docx: no paragraph text]"

    @classmethod
    def _xlsx(cls, path: Path, max_chars: int) -> str:
        with cls._zip(path) as archive:
            names = set(archive.namelist())
            shared = cls._shared_strings(archive, names)
            sheets = cls._sheet_targets(archive, names)
            lines: list[str] = []
            for title, target in sheets:
                if target not in names:
                    continue
                root = cls._xml(archive.read(target))
                lines.append(f"[{title}]")
                for row in root.iter(f"{_X}row"):
                    cells: list[str] = []
                    for cell in row.iter(f"{_X}c"):
                        value = cls._cell_value(cell, shared)
                        if value:
                            ref = cell.get("r") or ""
                            cells.append(f"{ref}: {value}" if ref else value)
                    if cells:
                        lines.append(" | ".join(cells))
                lines.append("")
        text = cls._finish(lines, max_chars)
        return text or "[empty xlsx: no cell values]"

    @classmethod
    def _shared_strings(cls, archive: zipfile.ZipFile, names: set[str]) -> list[str]:
        target = "xl/sharedStrings.xml"
        if target not in names:
            return []
        root = cls._xml(archive.read(target))
        return ["".join(node.text or "" for node in item.iter(f"{_X}t")) for item in root.iter(f"{_X}si")]

    @classmethod
    def _sheet_targets(cls, archive: zipfile.ZipFile, names: set[str]) -> list[tuple[str, str]]:
        workbook = "xl/workbook.xml"
        rels = "xl/_rels/workbook.xml.rels"
        if workbook not in names:
            return []
        root = cls._xml(archive.read(workbook))
        targets: dict[str, str] = {}
        if rels in names:
            rel_root = cls._xml(archive.read(rels))
            for rel in rel_root.iter(f"{_PR}Relationship"):
                rid = str(rel.get("Id") or "")
                raw = str(rel.get("Target") or "").replace("\\", "/").lstrip("/")
                if not raw:
                    continue
                target = raw if raw.startswith("xl/") else posixpath.join("xl", raw)
                targets[rid] = posixpath.normpath(target)
        result: list[tuple[str, str]] = []
        for index, sheet in enumerate(root.iter(f"{_X}sheet"), start=1):
            title = str(sheet.get("name") or f"Sheet{index}")
            rid = str(sheet.get(f"{_R}id") or "")
            target = targets.get(rid) or f"xl/worksheets/sheet{index}.xml"
            result.append((title, target))
        return result

    @classmethod
    def _cell_value(cls, cell: ElementTree.Element, shared: list[str]) -> str:
        kind = str(cell.get("t") or "")
        value = cell.find(f"{_X}v")
        if kind == "inlineStr":
            node = cell.find(f"{_X}is")
            if node is None:
                return ""
            return "".join(item.text or "" for item in node.iter(f"{_X}t")).strip()
        if value is None or value.text is None:
            return ""
        raw = value.text
        if kind == "s":
            try:
                return shared[int(raw)]
            except (ValueError, IndexError):
                return ""
        if kind == "b":
            return "TRUE" if raw == "1" else "FALSE"
        return raw.strip()

    @classmethod
    def _pptx(cls, path: Path, max_chars: int) -> str:
        with cls._zip(path) as archive:
            slides = sorted(
                (name for name in archive.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", name)),
                key=lambda name: int(re.search(r"(\d+)\.xml$", name).group(1)),
            )
            lines: list[str] = []
            for index, name in enumerate(slides, start=1):
                root = cls._xml(archive.read(name))
                lines.append(f"[Slide {index}]")
                for paragraph in root.iter(f"{_A}p"):
                    text = "".join(node.text or "" for node in paragraph.iter(f"{_A}t")).strip()
                    if text:
                        lines.append(text)
                lines.append("")
        text = cls._finish(lines, max_chars)
        return text or "[empty pptx: no slide text]"

    @classmethod
    def _pdf(cls, path: Path, max_chars: int) -> str:
        try:
            from pypdf import PdfReader
        except ImportError:
            raise ValueError("PDF extraction requires the 'pypdf' package; install it with `pip install pypdf`")
        try:
            reader = PdfReader(str(path))
            if reader.is_encrypted:
                try:
                    reader.decrypt("")
                except Exception:
                    raise ValueError(f"PDF is encrypted: {path.name}")
            pages = reader.pages
        except ValueError:
            raise
        except Exception as e:
            raise ValueError(f"failed to open PDF {path.name}: {e}")
        total = len(pages)
        lines: list[str] = []
        extracted = False
        for index, page in enumerate(pages[:DOC_MAX_PDF_PAGES], start=1):
            try:
                text = page.extract_text() or ""
            except Exception as e:
                lines.append(f"[Page {index}: extraction failed: {e}]")
                continue
            if text.strip():
                extracted = True
            lines.append(f"[Page {index}]")
            lines.append(text.strip())
            lines.append("")
        if not extracted:
            return "[PDF has no extractable text (scanned image or vector-only pages)]"
        if total > DOC_MAX_PDF_PAGES:
            lines.append(f"[…{total - DOC_MAX_PDF_PAGES} more pages not extracted]")
        return cls._finish(lines, max_chars)
