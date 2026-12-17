"""Smoke tests for the Streamlit page with the AI calls patched out."""
import base64
import io
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st
import streamlit_paste_button
from PIL import Image
from streamlit.testing.v1 import AppTest
from types import SimpleNamespace

import ai
from conftest import make_analysis, q

APP = str(Path(__file__).resolve().parent.parent / "app.py")

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")


def shown(at):
    """Collect all visible text from the rendered page."""
    parts = []
    for group in (at.markdown, at.text, at.caption, at.success, at.warning, at.error, at.info):
        parts += [str(el.value) for el in group]
    return "\n".join(parts)


def metrics(at):
    """Map each metric's label to its value (later duplicates are suffixed with a counter)."""
    out = {}
    for m in at.metric:
        label, n = m.label, 2
        while label in out:
            label, n = f"{m.label} #{n}", n + 1
        out[label] = m.value
    return out


def alternatives(*rows):
    """A DataFrame for the alternatives table: rows of (name, price, delivery, fees, currency)."""
    return pd.DataFrame(rows, columns=["Name", "Price", "Delivery / installation", "Fees", "Currency"])


@pytest.fixture
def at():
    """A fresh app run."""
    return AppTest.from_file(APP, default_timeout=15).run()


def patch_ai(monkeypatch, analysis=None):
    """Replace the Gemini calls with a canned analysis."""
    monkeypatch.setattr(ai, "make_client", lambda s: object())
    monkeypatch.setattr(ai, "analyse_deal", lambda *a, **k: analysis or make_analysis())


def fill_and_analyse(at, alts=None):
    """Paste text, add one alternative (1650 + 200 delivery), tick consent and click Analyse."""
    at.session_state["alts_df"] = alts if alts is not None else alternatives(("Shop B", 1650.0, 200.0, None, None))
    at.text_area(key="ad_text").set_value("3-seater sofa was $2,999 now $1,799").run()
    at.checkbox(key="consent").set_value(True).run()
    at.button(key="analyse").click().run()
    return at


# ---- input area ----

def test_page_renders(at):
    assert not at.exception
    assert at.button(key="analyse").disabled
    assert at.text_input(key="market").value == "Singapore"


def test_consent_text_is_kept(at):
    consent = at.checkbox(key="consent")
    assert consent.label == "I understand and want to continue."
    assert consent.help == ("Your text and images are sent to Google Gemini for analysis. On the free tier, "
                            "Google may use them to improve its products. Don't include personal details: "
                            "crop out chats, usernames, phone numbers, addresses and notifications.")


def test_upload_guidance_is_short_and_visible(at):
    out = shown(at)
    assert "Upload up to 3 screenshots, deal first" in out
    assert "Crop out chats, phone numbers and addresses before uploading." in out
    assert "Cart / checkout view" in out  # inside the See example pop-up
    notes = at.text_input(key="context")
    assert notes.label == "Notes (optional)"
    assert notes.placeholder.startswith('e.g., "Looking for gym earbuds under $35.')


def test_coaching_shows_only_when_something_is_missing(at, monkeypatch):
    coaching = "Paste it above and re-run to fill these gaps."
    patch_ai(monkeypatch)
    fill_and_analyse(at)
    assert coaching in shown(at)
    complete = make_analysis()
    complete.missing_information = []
    patch_ai(monkeypatch, complete)
    at.button(key="analyse").click().run()
    assert coaching not in shown(at) and "Nothing flagged as missing." in shown(at)


def test_market_and_alternatives_are_sent_to_the_ai(at, monkeypatch):
    seen = {}

    def fake(client, settings, prompt, text, images, market, context, alts, **k):
        seen.update(market=market, alts=alts)
        return make_analysis()
    monkeypatch.setattr(ai, "make_client", lambda s: object())
    monkeypatch.setattr(ai, "analyse_deal", fake)
    fill_and_analyse(at)
    assert seen["market"] == "Singapore"
    assert seen["alts"] == [{"name": "Shop B", "price": 1650.0, "extra_costs": 200.0, "fees": 0.0,
                             "currency": None}]


# ---- results ----

def test_analyse_shows_header_tabs_and_comparison(at, monkeypatch):
    patch_ai(monkeypatch)
    fill_and_analyse(at)
    assert not at.exception
    out = shown(at)
    assert "Verdict: Conditional" in out
    assert "disc" in out.lower()  # recomputed discount row
    assert [t.label for t in at.tabs] == ["Overview & flags", "Cost & alternatives", "Seller questions (3)"]
    m = metrics(at)
    assert m["Deal price (SGD)"] == "1,799.00"
    assert m["Verdict"] == "Conditional"
    assert m["Market range"] == "Not enough info"
    # fees and extra costs are not stated in the ad, so they count as 0 with a note saying so
    assert m["Deal total (SGD)"] == "1,799.00"
    assert m["Total (SGD)"] == "1,850.00"
    assert m["Deal minus alternative"] == "-51.00"
    assert m["Break-even price (SGD)"] == "1,850.00"
    assert "not stated, so counted as 0" in out


def test_calculator_uses_entered_fees(at, monkeypatch):
    patch_ai(monkeypatch)
    fill_and_analyse(at)
    at.number_input(key="fees_1").set_value(20.0)
    at.number_input(key="extra_1").set_value(30.0).run()
    m = metrics(at)
    assert m["Deal total (SGD)"] == "1,849.00"
    assert m["Deal minus alternative"] == "-1.00"
    assert m["Break-even price (SGD)"] == "1,800.00"
    assert "counted as 0" not in shown(at)


def test_missing_deal_price_blocks_totals(at, monkeypatch):
    analysis = make_analysis(deal_price=None)
    patch_ai(monkeypatch, analysis)
    fill_and_analyse(at)
    assert "Fill in the deal price to see totals." in shown(at)
    assert not any(k.startswith("Deal total") for k in metrics(at))


def test_market_range_metric(at, monkeypatch):
    patch_ai(monkeypatch, make_analysis(market={"status": "estimated", "low": 1200, "high": 2200}))
    fill_and_analyse(at)
    assert metrics(at)["Market range (SGD)"] == "1,200–2,200"


def test_red_flag_filter(at, monkeypatch):
    analysis = make_analysis()
    low = analysis.red_flags[0].model_copy(update={"severity": "low", "title": "Small print"})
    analysis.red_flags.append(low)
    patch_ai(monkeypatch, analysis)
    fill_and_analyse(at)
    out = shown(at)
    assert "Unverified original price" in out and "Small print" in out
    at.session_state["flag_filter_1"] = ["low"]
    at.run()
    out = shown(at)
    assert "Small print" in out and "Unverified original price" not in out


def test_question_reason_is_plain_text(at, monkeypatch):
    evil = "![x](http://e.com/a.png)"
    analysis = make_analysis(seller_questions=[q("Is delivery included?")])
    analysis.seller_questions[0].reason = evil
    patch_ai(monkeypatch, analysis)
    fill_and_analyse(at)
    assert not at.exception
    assert any(evil in el.value for el in at.text)
    assert not any(evil in str(el.value) for el in list(at.markdown) + list(at.caption))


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


def test_failed_reanalysis_clears_previous_verdict(at, monkeypatch):
    patch_ai(monkeypatch)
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
    patch_ai(monkeypatch, make_analysis().model_copy(update={"red_flags": [object()]}))
    fill_and_analyse(at)
    assert not at.exception
    assert "Something unexpected went wrong. Please try again." in shown(at)


# ---- alternatives ----

def test_alternative_blank_currency_matches_deal_currency(at, monkeypatch):
    usd = make_analysis()
    usd.calculator_inputs.currency = "USD"
    patch_ai(monkeypatch, usd)
    fill_and_analyse(at, alternatives(("Shop B", 1650.0, None, None, "")))
    assert metrics(at)["Total (USD)"] == "1,650.00"
    assert "Cannot compare" not in shown(at)


def test_alternative_without_price_is_not_compared(at, monkeypatch):
    patch_ai(monkeypatch)
    fill_and_analyse(at, alternatives(("*Shop*", None, None, None, None)))
    warn = [w.value for w in at.warning]
    assert any("unknown price" in w and "\\*Shop\\*" in w for w in warn)


def test_alternative_in_other_currency_is_left_out(at, monkeypatch):
    patch_ai(monkeypatch)
    fill_and_analyse(at, alternatives(("US shop", 1200.0, None, None, "USD")))
    assert any("priced in USD" in w.value for w in at.warning)


def test_no_alternatives_prompts_to_add_one(at, monkeypatch):
    patch_ai(monkeypatch)
    fill_and_analyse(at, alternatives((None, None, None, None, None)))
    assert metrics(at)["Deal total (SGD)"] == "1,799.00"
    assert "Compare with other offers" in shown(at)


def test_alternatives_from_rows_handles_blanks():
    import inputs
    rows = alternatives(("A", 10.0, None, float("nan"), " "), (None, None, None, None, None),
                        (None, 5.0, 1.0, 2.0, "usd")).to_dict("records")
    assert inputs.alternatives_from_rows(rows) == [
        {"name": "A", "price": 10.0, "extra_costs": 0.0, "fees": 0.0, "currency": None},
        {"name": "Alternative 3", "price": 5.0, "extra_costs": 1.0, "fees": 2.0, "currency": "usd"},
    ]


# ---- screenshots ----

def fake_file(name="a.png", data=PNG, mime="image/png"):
    """A stand-in for Streamlit's UploadedFile."""
    return SimpleNamespace(name=name, size=len(data), type=mime, getvalue=lambda: data)


def test_image_only_analysis_passes_images(at, monkeypatch):
    seen = {}

    def fake_analyse(client, settings, prompt, text, images, *a, **k):
        seen["text"], seen["images"] = text, images
        return make_analysis()
    monkeypatch.setattr(st, "file_uploader", lambda *a, **k: [fake_file()])
    monkeypatch.setattr(ai, "make_client", lambda s: object())
    monkeypatch.setattr(ai, "analyse_deal", fake_analyse)
    at.run()
    assert "1/3 screenshots attached" in shown(at)
    assert at.button(key="analyse").disabled
    at.checkbox(key="consent").set_value(True).run()
    assert not at.button(key="analyse").disabled
    at.button(key="analyse").click().run()
    assert not at.exception
    assert seen["images"] == [(PNG, "image/png")]
    assert seen["text"].strip() == ""
    assert "Conditional" in shown(at)


def test_fourth_image_is_not_attached(at, monkeypatch):
    files = [fake_file(f"{i}.png", PNG + bytes([i])) for i in range(4)]
    monkeypatch.setattr(st, "file_uploader", lambda *a, **k: files)
    at.run()
    assert not at.exception
    assert len(at.session_state["images"]) == 3
    assert any("at most 3" in e.value and "3.png" in e.value for e in at.error)


def test_remove_thumbnail(at, monkeypatch):
    files = [fake_file("a.png", PNG + b"a"), fake_file("b.png", PNG + b"b")]
    calls = iter([files])
    monkeypatch.setattr(st, "file_uploader", lambda *a, **k: next(calls, None))
    at.run()
    assert "2/3 screenshots attached" in shown(at)
    first = at.session_state["images"][0]["id"]
    at.button(key=f"rm_{first}").click().run()
    assert [i["name"] for i in at.session_state["images"]] == ["b.png"]
    assert "1/3 screenshots attached" in shown(at)


def test_pasted_image_is_attached_once(at, monkeypatch):
    img = Image.new("RGB", (4, 4), "red")
    monkeypatch.setattr(streamlit_paste_button, "paste_image_button",
                        lambda *a, **k: streamlit_paste_button.PasteResult(image_data=img))
    at.run()
    at.run()  # the component keeps returning the same image on reruns
    images = at.session_state["images"]
    assert len(images) == 1 and images[0]["mime"] == "image/png"
    assert Image.open(io.BytesIO(images[0]["data"])).size == (4, 4)


# ---- follow-up chat ----

def analysed(at, monkeypatch):
    """Run a full analysis with the AI patched out."""
    patch_ai(monkeypatch)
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

    def fake(client, settings, system, analysis, history, question, **k):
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


# ---- several products in one input ----

def other(name, price, currency=None):
    """An other product as the AI reports it."""
    from schema import OtherProduct
    return OtherProduct(name=name, price=price, currency=currency)


def test_other_products_warn_and_prefill_alternatives(at, monkeypatch):
    analysis = make_analysis(other_products=[other("Vitog S20", 8.39, "SGD"), other("M90 earbuds", 7.65)])
    patch_ai(monkeypatch, analysis)
    fill_and_analyse(at)
    assert not at.exception
    warn = " ".join(w.value for w in at.warning)
    assert "shows 3 different products" in warn and "Vitog S20" in warn and "M90 earbuds" in warn
    names = [a["name"] for a in __import__("inputs").alternatives_from_rows(
        at.session_state["alts_value"].to_dict("records"))]
    assert names == ["Shop B", "Vitog S20", "M90 earbuds"]
    totals = [m.value for m in at.metric if m.label.startswith("Total")]
    assert totals == ["1,850.00", "8.39", "7.65"]


def test_other_products_are_not_added_twice(at, monkeypatch):
    patch_ai(monkeypatch, make_analysis(other_products=[other("Vitog S20", 8.39)]))
    fill_and_analyse(at)
    at.button(key="analyse").click().run()
    rows = at.session_state["alts_value"].to_dict("records")
    assert [r["Name"] for r in rows] == ["Shop B", "Vitog S20"]


def test_other_product_in_another_currency_keeps_it(at, monkeypatch):
    patch_ai(monkeypatch, make_analysis(other_products=[other("US listing", 20.0, "USD")]))
    fill_and_analyse(at, alternatives((None, None, None, None, None)))
    rows = at.session_state["alts_value"].to_dict("records")
    assert rows == [{"Name": "US listing", "Price": 20.0, "Delivery / installation": rows[0]["Delivery / installation"],
                     "Fees": rows[0]["Fees"], "Currency": "USD"}]
    assert any("priced in USD" in w.value for w in at.warning)


def test_single_product_has_no_warning(at, monkeypatch):
    patch_ai(monkeypatch)
    fill_and_analyse(at)
    assert not any("different products" in w.value for w in at.warning)


def test_fallback_note_is_shown(at, monkeypatch):
    def slow_then_lite(*a, on_fallback=None, **k):
        on_fallback("gemini-3.8-flash took longer than 30 seconds, so this answer comes from lite.")
        return make_analysis()
    monkeypatch.setattr(ai, "make_client", lambda s: object())
    monkeypatch.setattr(ai, "analyse_deal", slow_then_lite)
    fill_and_analyse(at)
    assert not at.exception
    assert any("took longer than 30 seconds" in c.value for c in at.caption)


def test_zoom_opens_large_view(at, monkeypatch):
    files = [fake_file("a.png", PNG + b"a")]
    calls = iter([files])
    monkeypatch.setattr(st, "file_uploader", lambda *a, **k: next(calls, None))
    at.run()
    image_id = at.session_state["images"][0]["id"]
    at.button(key=f"zoom_{image_id}").click().run()
    assert not at.exception
    assert len(at.session_state["images"]) == 1
