import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from io import BytesIO
from pathlib import PurePath

from bidi.algorithm import get_display
from docx import Document
from docx.table import Table
from pdfminer.high_level import extract_pages
from pdfminer.layout import LAParams, LTTextContainer
from pptx import Presentation
from pptx.shapes.group import GroupShape

HEBREW = re.compile(r"[֐-׿]")
# What pdfminer writes for symbols whose font does not say which character they are.
UNKNOWN_SYMBOL = re.compile(r"\(cid:\d+\)")
# Left-to-right text such as "5! = 120", "det(A − λI)", "(0, 2π]" or "n choose k".
TERM = r"[\[(]*[0-9A-Za-zͰ-Ͽ]+(?:\.\d+)?[\])]*!*"
JOINER = r"(?:\s*[=+−\-·*/×<>≤≥≠∈]\s*|,\s*|\s+(?=[A-Za-z])|(?=[\[(])|(?<=[\])!]))"
FORMULA = re.compile(rf"{TERM}(?:{JOINER}{TERM})*")
# Letters that never appear in course material (Samaritan), one per formula in a line.
# They are right-to-left, so reordering moves a formula exactly like a Hebrew word.
PLACEHOLDERS = [chr(code) for code in range(0x800, 0x816)]
MARKDOWN_HEADING = re.compile(r"#{1,6} ")
CODE_FENCE = "```"


@dataclass
class Section:
    """Text that belongs together: a PDF page, a slide, or the part under a heading."""

    text: str
    page: int | None = None


def extract_sections(filename: str, content: bytes) -> list[Section]:
    extract = EXTRACTORS[get_extension(filename)]
    sections = [Section(clean(item.text), item.page) for item in extract(content)]
    return [section for section in sections if section.text]


def get_extension(filename: str) -> str:
    return PurePath(filename).suffix.lower()


def extract_pdf(content: bytes) -> Iterator[Section]:
    # Without boxes_flow, text boxes come out strictly from top to bottom.
    pages = extract_pages(BytesIO(content), laparams=LAParams(boxes_flow=None))
    for number, page in enumerate(pages, start=1):
        boxes = [box.get_text() for box in page if isinstance(box, LTTextContainer)]
        lines = "\n".join(boxes).splitlines()
        text = "\n".join(restore_reading_order(line) for line in lines)
        yield Section(UNKNOWN_SYMBOL.sub("", text), number)


def restore_reading_order(line: str) -> str:
    # PDFs store characters as they look on the page, so Hebrew arrives reversed.
    if not HEBREW.search(line):
        return line
    formulas: dict[str, str] = {}

    def hide_formula(match: re.Match[str]) -> str:
        formula = match.group()
        # Without both brackets, they belong to the Hebrew around the formula.
        is_balanced = len(re.findall(r"[\[(]", formula)) == len(
            re.findall(r"[\])]", formula)
        )
        if formula.isalnum() or not is_balanced or len(formulas) == len(PLACEHOLDERS):
            return formula
        placeholder = PLACEHOLDERS[len(formulas)]
        formulas[placeholder] = formula
        return placeholder

    # Formulas already read left to right, so they must move without changing.
    ordered = str(get_display(FORMULA.sub(hide_formula, line), base_dir="R"))
    for placeholder, formula in formulas.items():
        ordered = ordered.replace(placeholder, formula)
    return ordered


def extract_pptx(content: bytes) -> Iterator[Section]:
    for number, slide in enumerate(Presentation(BytesIO(content)).slides, start=1):
        texts = list(read_shapes(slide.shapes))
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            texts.append(slide.notes_slide.notes_text_frame.text)
        yield Section("\n\n".join(texts), number)


def read_shapes(shapes) -> Iterator[str]:  # noqa: ANN001 - python-pptx has no shared type
    for shape in shapes:
        if isinstance(shape, GroupShape):
            yield from read_shapes(shape.shapes)
        elif shape.has_text_frame:
            yield shape.text_frame.text
        elif shape.has_table:
            yield "\n".join(
                " | ".join(cell.text for cell in row.cells) for row in shape.table.rows
            )


def extract_docx(content: bytes) -> Iterator[Section]:
    blocks: list[str] = []
    for item in Document(BytesIO(content)).iter_inner_content():
        if isinstance(item, Table):
            rows = (" | ".join(cell.text for cell in row.cells) for row in item.rows)
            blocks.append("\n".join(rows))
            continue
        is_heading = item.style is not None and (item.style.name or "").startswith(
            "Heading"
        )
        if is_heading:
            yield Section("\n\n".join(blocks))
            blocks = []
        blocks.append(item.text)
    yield Section("\n\n".join(blocks))


def extract_markdown(content: bytes) -> Iterator[Section]:
    lines: list[str] = []
    is_code = False
    for line in content.decode("utf-8-sig").splitlines():
        if line.lstrip().startswith(CODE_FENCE):
            is_code = not is_code
        # Inside a code block, "# ..." is a comment rather than a heading.
        if MARKDOWN_HEADING.match(line) and not is_code:
            yield Section("\n".join(lines))
            lines = []
        lines.append(line)
    yield Section("\n".join(lines))


def extract_text(content: bytes) -> Iterator[Section]:
    yield Section(content.decode("utf-8-sig"))


def clean(text: str) -> str:
    # Postgres cannot store null characters, and PDFs sometimes contain them.
    return re.sub(r"\n{3,}", "\n\n", text.replace("\x00", "")).strip()


EXTRACTORS: dict[str, Callable[[bytes], Iterator[Section]]] = {
    ".pdf": extract_pdf,
    ".pptx": extract_pptx,
    ".docx": extract_docx,
    ".md": extract_markdown,
    ".txt": extract_text,
}
