import fitz
import pytest

from pdf_zh_translator import pdf_layout as layout


def source_block(text, bbox, **kwargs):
    return layout.TextBlock(
        page_index=1, bbox=bbox, text=text, font_size=11, color=(0, 0, 0), **kwargs,
    )


def test_formula_private_use_glyphs_remain_searchable():
    source = "\uf8eb x\ufe00 − y\U000e0100 \uf8f8"
    assert layout._normalize_formula_accessibility_text(source) == "⎛ x - y ⎠"
    assert layout._normalize_formula_fragment_for_compare(source) == (
        layout._normalize_formula_fragment_for_compare("⎛ x - y ⎠")
    )


def test_citation_underline_does_not_join_nearby_formula_atoms():
    with fitz.open() as document:
        page = document.new_page()
        page.draw_line((80, 55), (109, 55))
        page.draw_line((82, 87), (106, 87))
        page.insert_link(
            {"kind": fitz.LINK_URI, "from": fitz.Rect(79, 46, 110, 57), "uri": "https://example.org"}
        )
        page = document.reload_page(page)
        atoms = ((80, 45, 110, 58), (80, 80, 110, 91))
        block = source_block(
            "Formula prose", (50, 40, 160, 100), flow_inline_math=True,
            source_math_atom_bboxes=atoms, source_math_atom_groups=((atoms[0],), (atoms[1],)),
            source_math_bboxes=atoms,
        )
        layout._attach_inline_formula_rule_vectors(page, [block])
    assert block.source_math_atom_groups[0] == (atoms[0],)
    assert block.source_math_atom_groups[1] == (atoms[1], (82, 86.5, 106, 87.5))


@pytest.mark.parametrize("sibling_prose", [False, True])
def test_display_equation_connector_respects_prose_in_its_own_row(sibling_prose):
    connector = source_block("and", (150, 40, 167, 50), source_lines=1)
    other_row = source_block("This is in a different equation row.", (165, 110, 290, 120))
    blocks = [connector, other_row]
    if sibling_prose:
        blocks.append(source_block("The terms describe a real clause.", (168, 40, 285, 51)))
    layout._preserve_display_equation_connectors(blocks, {1: [(110, 37, 297, 55)]})
    assert connector.should_translate is sibling_prose


@pytest.mark.parametrize(
    "text",
    ["Algorithm 1α-conformal prediction", "Inputs: scores and thresholds", "Outputs: labels"],
)
def test_algorithm_keeps_plural_labels_and_unspaced_greek_title(text):
    line = layout._LineRec(text=text, bbox=(50, 50, 260, 65), spans=[])
    assert layout.record_is_algorithm(layout._RawBlockRec(lines=[line]))


def test_bibliography_keeps_wrapped_initials_until_real_appendix(monkeypatch):
    monkeypatch.setattr(layout, "_bibliography_seen", {1: True})
    monkeypatch.setattr(layout, "_bibliography_heading_size", 11)
    monkeypatch.setattr(layout, "_bibliography_ended", False)
    author = source_block("M. A. K. Halliday and R. Hasan. 1976. Cohesion in", (48, 64, 290, 80))
    appendix = source_block("A. The 2025 Challenge", (48, 120, 290, 134), bold=True)
    assert layout._is_bibliography_context(author, [author, appendix])
    assert not layout._is_bibliography_context(appendix, [author, appendix])
