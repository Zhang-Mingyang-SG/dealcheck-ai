"""Smoke tests for the Streamlit page with the AI calls patched out."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import ai
from conftest import make_analysis, q

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def shown(at):
    """Collect all visible text from the rendered page."""
    parts = []
    for group in (at.markdown, at.text, at.caption, at.success, at.warning, at.error, at.info):
        parts += [str(el.value) for el in group]
    return "\n".join(parts)


@pytest.fixture
def at():
    """A fresh app run."""
    return AppTest.from_file(APP, default_timeout=15).run()


def fill_and_analyse(at):
    """Paste text, tick consent and click Analyse."""
    at.text_area(key="ad_text").set_value("3-seater sofa was $2,999 now $1,799").run()
    at.checkbox(key="consent").set_value(True).run()
    at.number_input(key="alt0_price").set_value(1650.0)
    at.number_input(key="alt0_extra").set_value(200.0)
    at.button(key="analyse").click().run()
    return at


def test_page_renders(at):
    assert not at.exception
    assert at.button(key="analyse").disabled


def test_analyse_shows_verdict_and_calculator(at, monkeypatch):
    monkeypatch.setattr(ai, "make_client", lambda s: object())
    monkeypatch.setattr(ai, "analyse_deal", lambda *a, **k: make_analysis())
    fill_and_analyse(at)
    assert not at.exception
    # the deal fees and extra costs are unknown (None) until the user fills them in
    assert "Fill in the" in shown(at)
    at.number_input(key="fees_1").set_value(0.0)
    at.number_input(key="extra_1").set_value(0.0).run()
    out = shown(at)
    assert "Conditional" in out
    assert "-51" in out
    assert "1,850" in out
    assert "disc" in out.lower()


def test_missing_key_message(at, monkeypatch):
    def boom(s):
        raise ai.DealCheckError(ai.MSG_NO_KEY)
    monkeypatch.setattr(ai, "make_client", boom)
    fill_and_analyse(at)
    assert not at.exception
    assert ai.MSG_NO_KEY in shown(at)


def test_unexpected_error_message(at, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("secret internals")
    monkeypatch.setattr(ai, "make_client", lambda s: object())
    monkeypatch.setattr(ai, "analyse_deal", boom)
    fill_and_analyse(at)
    assert not at.exception
    out = shown(at)
    assert "Something unexpected went wrong. Please try again." in out
    assert "secret internals" not in out


def test_question_reason_is_plain_text(at, monkeypatch):
    evil = "![x](http://e.com/a.png)"
    analysis = make_analysis(seller_questions=[q("Is delivery included?")])
    analysis.seller_questions[0].reason = evil
    monkeypatch.setattr(ai, "make_client", lambda s: object())
    monkeypatch.setattr(ai, "analyse_deal", lambda *a, **k: analysis)
    fill_and_analyse(at)
    assert not at.exception
    assert any(evil in el.value for el in at.text)
    assert not any(evil in str(el.value) for el in list(at.markdown) + list(at.caption))


def test_failed_reanalysis_clears_previous_verdict(at, monkeypatch):
    monkeypatch.setattr(ai, "make_client", lambda s: object())
    monkeypatch.setattr(ai, "analyse_deal", lambda *a, **k: make_analysis())
    fill_and_analyse(at)
    assert "Conditional" in shown(at)

    def boom(*a, **k):
        raise RuntimeError("x")
    monkeypatch.setattr(ai, "analyse_deal", boom)
    at.text_area(key="ad_text").set_value("a different ad").run()
    at.button(key="analyse").click().run()
    assert not at.exception
    out = shown(at)
    assert "Something unexpected went wrong" in out
    assert "Conditional" not in out
    assert "Unverified original price" not in out


def test_render_failure_shows_generic_message(at, monkeypatch):
    monkeypatch.setattr(ai, "make_client", lambda s: object())
    monkeypatch.setattr(ai, "analyse_deal", lambda *a, **k: make_analysis())
    at.text_area(key="ad_text").set_value("sofa ad").run()
    at.checkbox(key="consent").set_value(True).run()
    # break rendering by making the analysis lack a field the renderers need
    monkeypatch.setattr(ai, "analyse_deal", lambda *a, **k: make_analysis().model_copy(
        update={"red_flags": [object()]}))
    at.button(key="analyse").click().run()
    assert not at.exception
    assert "Something unexpected went wrong. Please try again." in shown(at)


def test_alternative_blank_extras_count_as_zero(at, monkeypatch):
    monkeypatch.setattr(ai, "make_client", lambda s: object())
    monkeypatch.setattr(ai, "analyse_deal", lambda *a, **k: make_analysis())
    at.text_area(key="ad_text").set_value("sofa ad").run()
    at.checkbox(key="consent").set_value(True).run()
    at.number_input(key="alt0_price").set_value(1650.0)
    at.button(key="analyse").click().run()
    at.number_input(key="fees_1").set_value(0.0)
    at.number_input(key="extra_1").set_value(0.0).run()
    out = shown(at)
    assert "total SGD 1,650.00" in out
    assert "Cannot compare" not in out


def test_alternative_without_price_is_not_compared(at, monkeypatch):
    monkeypatch.setattr(ai, "make_client", lambda s: object())
    monkeypatch.setattr(ai, "analyse_deal", lambda *a, **k: make_analysis())
    at.text_area(key="ad_text").set_value("sofa ad").run()
    at.checkbox(key="consent").set_value(True).run()
    at.text_input(key="alt0_name").set_value("*Shop*")
    at.button(key="analyse").click().run()
    at.number_input(key="fees_1").set_value(0.0)
    at.number_input(key="extra_1").set_value(0.0).run()
    warn = [w.value for w in at.warning]
    assert any("unknown price" in w and "\\*Shop\\*" in w for w in warn)
