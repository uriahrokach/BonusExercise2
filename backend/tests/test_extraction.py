from io import BytesIO
from pathlib import Path

import docx
import pptx
import pytest
from pptx.util import Inches

from app.domain.chunking import split_text
from app.domain.extraction import Section, extract_sections, restore_reading_order

FILES = Path(__file__).parent / "files"


def test_hebrew_pdf_keeps_reading_order_formulas_and_pages() -> None:
    content = (FILES / "hebrew.pdf").read_bytes()

    first, second = extract_sections("week4.PDF", content)

    assert first.page == 1
    assert "ערכים עצמיים (Eigenvalues)" in first.text
    assert "אם קיים וקטור v ≠ 0 כך ש-Av = λv." in first.text
    assert "det(A − λI) = 0" in first.text
    assert second.page == 2
    assert second.text.startswith("לכסון\n")


@pytest.mark.parametrize(
    ("visual", "expected"),
    [
        ("ונמל .5! = 120 .1", "1. 5! = 120. למנו"),
        ("תוביסמ (n − k)! ב", "ב (n − k)! מסיבות"),
        ("עטקב [0, 2π)", "[0, 2π) בקטע"),
        ("תארקנ n choose k", "n choose k נקראת"),
        ("(n הציקס)", "(סקיצה n)"),
    ],
)
def test_formulas_inside_hebrew_lines_stay_intact(visual: str, expected: str) -> None:
    """PDFs give a line's characters from left to right, as they look on the page."""
    assert restore_reading_order(visual) == expected


def test_pptx_has_a_section_per_slide_with_tables_groups_and_notes() -> None:
    deck = pptx.Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[5])
    title = slide.shapes.title
    assert title
    title.text = "וקטורים עצמיים"
    size = Inches(1)
    table = slide.shapes.add_table(1, 2, size, size, size, size).table
    table.cell(0, 0).text = "trace"
    table.cell(0, 1).text = "4"
    group = slide.shapes.add_group_shape()
    group.shapes.add_textbox(size, size, size, size).text_frame.text = "Av = λv"
    notes = slide.notes_slide.notes_text_frame
    assert notes
    notes.text = "Ask about the zero vector"
    deck.slides.add_slide(deck.slide_layouts[6])
    buffer = BytesIO()
    deck.save(buffer)

    [section] = extract_sections("slides.pptx", buffer.getvalue())

    assert section.page == 1
    expected = ("וקטורים עצמיים", "trace | 4", "Av = λv", "Ask about the zero vector")
    for text in expected:
        assert text in section.text


def test_docx_is_split_at_headings_and_keeps_tables_in_place() -> None:
    document = docx.Document()
    document.add_paragraph("Intro")
    document.add_heading("Definition", level=1)
    document.add_paragraph("Before")
    document.add_table(1, 2).rows[0].cells[0].text = "cell"
    document.add_paragraph("After")
    buffer = BytesIO()
    document.save(buffer)

    sections = extract_sections("notes.docx", buffer.getvalue())

    assert [section.text for section in sections] == [
        "Intro",
        "Definition\n\nBefore\n\ncell | \n\nAfter",
    ]


def test_markdown_is_split_at_headings_but_not_at_code_comments() -> None:
    text = "# One\ntext\n```python\n# a comment\n```\n## Two\nmore"

    assert extract_sections("notes.md", text.encode()) == [
        Section("# One\ntext\n```python\n# a comment\n```"),
        Section("## Two\nmore"),
    ]


def test_null_characters_are_removed() -> None:
    assert extract_sections("a.txt", b"a\x00b") == [Section("ab")]


def test_short_text_stays_in_one_chunk() -> None:
    assert split_text("one\ntwo") == ["one\ntwo"]


def test_long_text_is_split_between_lines() -> None:
    assert split_text("aaaa\nbbbb\ncccc", max_chars=9) == ["aaaa\nbbbb", "cccc"]


def test_a_line_that_is_too_long_is_split_between_words() -> None:
    assert split_text("aaaa bbbb cccc", max_chars=9) == ["aaaa bbbb", "cccc"]
