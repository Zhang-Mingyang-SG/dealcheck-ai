"""Tests for the deterministic cost calculator; no network, no AI."""
from calculator import Alternative, Subscription, break_even_price, compare, purchase_total, subscription_total


def test_purchase_total():
    assert purchase_total(1799, 0, 0).total == 1799

def test_purchase_with_discount_and_fees():
    assert purchase_total(100, 10, 5, guaranteed_discount=15).total == 100

def test_purchase_unknown_fee_blocks_total():
    r = purchase_total(1799, None, 0)
    assert r.total is None and "mandatory fees" in r.missing

def test_purchase_unknown_price():
    assert "deal price" in purchase_total(None, 0, 0).missing

def test_subscription_intro_then_regular():
    sub = Subscription(intro_price=1, intro_months=3, regular_price=30, one_off_fees=10)
    assert subscription_total(sub, 12).total == 3 + 9 * 30 + 10

def test_subscription_shorter_than_intro():
    sub = Subscription(intro_price=1, intro_months=3, regular_price=30, one_off_fees=0)
    assert subscription_total(sub, 2).total == 2

def test_compare_deal_cheaper():
    c = compare(1799, Alternative("Alt", 1650, 200, 0, "SGD"), "SGD")
    assert c.alt_total == 1850 and c.difference == -51 and c.cheaper == "deal"

def test_compare_currency_mismatch():
    c = compare(1799, Alternative("Alt", 1650, 200, 0, "USD"), "SGD")
    assert c.difference is None and "currency" in c.warning.lower()

def test_compare_unknown_alt_cost():
    c = compare(1799, Alternative("Alt", 1650, None, 0, "SGD"), "SGD")
    assert c.difference is None and c.warning

def test_break_even():
    assert break_even_price(1850, 0) == 1850
    assert break_even_price(1850, 120) == 1730


def test_regular_price_not_required_when_within_intro():
    sub = Subscription(intro_price=1, intro_months=3, regular_price=None, one_off_fees=0)
    assert subscription_total(sub, 2).missing == []

def test_subscription_unknown_regular_price_blocks_total():
    sub = Subscription(intro_price=1, intro_months=3, regular_price=None, one_off_fees=0)
    r = subscription_total(sub, 12)
    assert r.total is None and "regular price" in r.missing

def test_compare_currency_match_is_case_insensitive():
    c = compare(1799, Alternative("Alt", 1650, 200, 0, "sgd"), "SGD")
    assert c.difference == -51 and c.warning is None

def test_compare_none_currency_counts_as_match():
    c = compare(1799, Alternative("Alt", 1650, 200, 0, None), "SGD")
    assert c.difference == -51

def test_compare_alternative_more_expensive():
    c = compare(1000, Alternative("Alt", 900, 0, 0, None), None)
    assert c.difference == 100 and c.cheaper == "alternative"

def test_compare_equal():
    c = compare(1000, Alternative("Alt", 1000, 0, 0, None), None)
    assert c.difference == 0 and c.cheaper == "equal"


def test_subscription_without_intro_period_ignores_missing_intro_price():
    sub = Subscription(intro_price=None, intro_months=0, regular_price=15, one_off_fees=0)
    r = subscription_total(sub, 12)
    assert r.total == 180 and r.missing == []
