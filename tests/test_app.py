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


def test_alternative_blank_currency_matches_deal_currency(at, monkeypatch):
    monkeypatch.setattr(ai, "make_client", lambda s: object())
    usd = make_analysis()
    usd.calculator_inputs.currency = "USD"
    monkeypatch.setattr(ai, "analyse_deal", lambda *a, **k: usd)
    at.text_area(key="ad_text").set_value("sofa ad").run()
    at.checkbox(key="consent").set_value(True).run()
    at.number_input(key="alt0_price").set_value(1650.0)
    at.text_input(key="alt0_cur").set_value("")
    at.button(key="analyse").click().run()
    at.number_input(key="fees_1").set_value(0.0)
    at.number_input(key="extra_1").set_value(0.0).run()
    out = shown(at)
    assert "total USD 1,650.00" in out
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


# ---- Task 6: image upload and consent ----
import base64
from types import SimpleNamespace

import streamlit as st

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")


def fake_file(name="a.png", data=PNG, mime="image/png", size=None):
    """A stand-in for Streamlit's UploadedFile."""
    return SimpleNamespace(name=name, size=len(data) if size is None else size, type=mime,
                           getvalue=lambda: data)


def load_prepare():
    """Import prepare_images from app.py without running the page."""
    src = Path(APP).read_text().rsplit("\nmain()", 1)[0]
    ns: dict = {}
    exec(compile(src, APP, "exec"), ns)
    return ns["prepare_images"]


def test_prepare_valid_png():
    images, err = load_prepare()([fake_file()])
    assert err is None
    assert images == [(PNG, "image/png")]


def test_prepare_four_files_error_mentions_three():
    images, err = load_prepare()([fake_file() for _ in range(4)])
    assert images == [] and "3" in err


def test_prepare_gif_error():
    images, err = load_prepare()([fake_file("a.gif", mime="image/gif")])
    assert images == [] and "a.gif" in err


def test_prepare_too_big_error():
    images, err = load_prepare()([fake_file(size=11 * 1024 * 1024)])
    assert images == [] and "10 MB" in err


def test_prepare_derives_mime_from_extension():
    images, err = load_prepare()([fake_file("Photo.JPG", mime="")])
    assert err is None and images[0][1] == "image/jpeg"
    images, err = load_prepare()([fake_file("x.webp", mime="application/octet-stream")])
    assert err is None and images[0][1] == "image/webp"


def test_prepare_no_files():
    assert load_prepare()([]) == ([], None)


def test_consent_text_is_exact(at):
    out = shown(at)
    assert ("Your text and images are sent to Google Gemini for analysis. On the free tier, "
            "Google may use them to improve its products. Don't include personal details: "
            "crop out chats, usernames, phone numbers, addresses and notifications.") in out
    assert at.checkbox(key="consent").label == "I understand and want to continue."


def test_image_only_analysis_passes_images(at, monkeypatch):
    seen = {}

    def fake_analyse(client, settings, prompt, text, images, *a, **k):
        seen["text"], seen["images"] = text, images
        return make_analysis()
    monkeypatch.setattr(st, "file_uploader", lambda *a, **k: [fake_file()])
    monkeypatch.setattr(ai, "make_client", lambda s: object())
    monkeypatch.setattr(ai, "analyse_deal", fake_analyse)
    at.run()
    assert at.button(key="analyse").disabled
    at.checkbox(key="consent").set_value(True).run()
    assert not at.button(key="analyse").disabled
    at.button(key="analyse").click().run()
    assert not at.exception
    assert seen["images"] == [(PNG, "image/png")]
    assert seen["text"].strip() == ""
    assert "Conditional" in shown(at)


def test_too_many_images_blocks_analysis(at, monkeypatch):
    called = []
    monkeypatch.setattr(st, "file_uploader", lambda *a, **k: [fake_file() for _ in range(4)])
    monkeypatch.setattr(ai, "make_client", lambda s: object())
    monkeypatch.setattr(ai, "analyse_deal", lambda *a, **k: called.append(1) or make_analysis())
    at.run()
    at.checkbox(key="consent").set_value(True).run()
    at.button(key="analyse").click().run()
    assert not at.exception
    assert not called
    assert any("at most 3" in e.value for e in at.error)


# ---- Task 7: follow-up chat ----
def analysed(at, monkeypatch):
    """Run a full analysis with the AI patched out."""
    monkeypatch.setattr(ai, "make_client", lambda s: object())
    monkeypatch.setattr(ai, "analyse_deal", lambda *a, **k: make_analysis())
    return fill_and_analyse(at)


def chat_texts(at):
    """Return the text of all chat message bodies."""
    return "\n".join(str(el.value) for el in at.text)


def test_chat_input_absent_before_analysis(at):
    assert len(at.chat_input) == 0


def test_chat_shows_question_and_reply(at, monkeypatch):
    analysed(at, monkeypatch)
    monkeypatch.setattr(ai, "ask_followup", lambda *a, **k: "It is cheaper by 51.")
    at.chat_input[0].set_value("Is it a good deal?").run()
    assert not at.exception
    out = chat_texts(at)
    assert "Is it a good deal?" in out and "It is cheaper by 51." in out


def test_chat_history_excludes_new_question_and_grows(at, monkeypatch):
    analysed(at, monkeypatch)
    calls = []

    def fake(client, settings, system, analysis, history, question):
        calls.append((list(history), question))
        return "A:" + question
    monkeypatch.setattr(ai, "ask_followup", fake)
    at.chat_input[0].set_value("first").run()
    at.chat_input[0].set_value("second").run()
    assert calls[0] == ([], "first")
    assert calls[1][0] == [{"role": "user", "text": "first"}, {"role": "model", "text": "A:first"}]
    assert calls[1][1] == "second"


def test_new_analysis_clears_chat(at, monkeypatch):
    analysed(at, monkeypatch)
    monkeypatch.setattr(ai, "ask_followup", lambda *a, **k: "reply-one")
    at.chat_input[0].set_value("question-one").run()
    assert "reply-one" in chat_texts(at)
    at.button(key="analyse").click().run()
    assert not at.exception
    out = chat_texts(at)
    assert "reply-one" not in out and "question-one" not in out


def test_chat_error_shows_message_and_keeps_history_clean(at, monkeypatch):
    analysed(at, monkeypatch)

    def boom(*a, **k):
        raise ai.DealCheckError("Gemini is busy, try again.")
    monkeypatch.setattr(ai, "ask_followup", boom)
    at.chat_input[0].set_value("hello?").run()
    assert not at.exception
    assert any("Gemini is busy" in e.value for e in at.error)
    assert at.session_state["chat"] == []


def test_chat_unknown_error_is_generic(at, monkeypatch):
    analysed(at, monkeypatch)

    def boom(*a, **k):
        raise RuntimeError("secret internals")
    monkeypatch.setattr(ai, "ask_followup", boom)
    at.chat_input[0].set_value("hello?").run()
    assert not at.exception
    assert any(e.value == "Something unexpected went wrong. Please try again." for e in at.error)
    assert "secret internals" not in shown(at)
