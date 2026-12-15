"""Tests for the analysis schema and validation."""
import pytest

from conftest import make_analysis, q
from schema import recomputed_discount_percent, validate_analysis


def test_valid_analysis_has_no_problems():
    assert validate_analysis(make_analysis()) == []

def test_too_few_questions():
    a = make_analysis(seller_questions=[q("A?"), q("B?")])
    assert any("3 to 8" in p for p in validate_analysis(a))

def test_too_many_questions():
    a = make_analysis(seller_questions=[q(f"{i}?") for i in range(9)])
    assert any("3 to 8" in p for p in validate_analysis(a))

def test_red_flag_without_evidence():
    assert any("evidence" in p for p in validate_analysis(make_analysis(red_flag_evidence="  ")))

def test_estimate_low_above_high():
    a = make_analysis(market=dict(status="estimated", low=500, high=300))
    assert any("low" in p for p in validate_analysis(a))

def test_estimate_must_not_claim_live_data():
    a = make_analysis(market=dict(status="estimated", low=1, high=2, is_live_market_data=True))
    assert any("live" in p for p in validate_analysis(a))

def test_recomputed_discount():
    assert recomputed_discount_percent(make_analysis().extracted_facts) == pytest.approx(40.01, abs=0.01)

def test_recomputed_discount_unknown_original():
    facts = make_analysis().extracted_facts.model_copy(update={"claimed_original_price": None})
    assert recomputed_discount_percent(facts) is None

def test_insufficient_data_analysis_is_valid():
    a = make_analysis(verdict="insufficient_data", advertised_price=None, deal_price=None)
    assert validate_analysis(a) == []
