from pathlib import Path


APP = Path(__file__).resolve().parents[1] / "app.py"


def test_single_continuous_central_panel_is_defined():
    source = APP.read_text(encoding="utf-8")
    assert '[data-testid="stMain"] .block-container::before' in source
    assert 'background: rgba(0, 0, 0, 0.90);' in source
    assert 'width: min(94vw, 1600px);' in source


def test_individual_text_elements_have_no_black_backing():
    source = APP.read_text(encoding="utf-8")
    start = source.index("/* All page content sits on one continuous central panel.")
    end = source.index("/* Softer site accent", start)
    css = source[start:end]

    assert '[data-testid="stMarkdownContainer"]' in css
    assert '[data-testid="stHeading"]' in css
    assert '[data-testid="stCaptionContainer"]' in css
    assert '[data-testid="stWidgetLabel"]' in css
    assert '[data-testid="stMetric"]' in css
    assert 'background: transparent !important;' in css
    assert 'rgba(0, 0, 0, 0.94)' not in css


def test_semantic_input_alerts_remain_separate_and_explicit():
    source = APP.read_text(encoding="utf-8")
    assert '.mf-alert-success' in source
    assert '.mf-alert-info' in source
