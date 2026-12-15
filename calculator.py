"""Deterministic purchase, subscription and comparison maths. Never calls the AI."""
from dataclasses import dataclass
from typing import Literal, Optional


@dataclass
class Alternative:
    """An alternative offer to compare against the deal; unknown values stay None."""

    name: str
    price: Optional[float]
    extra_costs: Optional[float]
    fees: Optional[float]
    currency: Optional[str]


@dataclass
class Subscription:
    """Pricing terms of a subscription: an intro period, then a regular price."""

    intro_price: Optional[float]
    intro_months: int
    regular_price: Optional[float]
    one_off_fees: Optional[float]


@dataclass
class Result:
    """A computed total, or None when inputs are missing; missing lists their labels."""

    total: Optional[float]
    missing: list[str]


@dataclass
class Comparison:
    """Outcome of comparing the deal with one alternative."""

    alt_total: Optional[float]
    difference: Optional[float]
    cheaper: Optional[Literal["deal", "alternative", "equal"]]
    warning: Optional[str]


def _round(value: float) -> float:
    """Round a money amount to 2 decimal places."""
    return round(value, 2)


def _result(total: float, missing: list[str]) -> Result:
    """Build a Result with a rounded total, or None when inputs are missing."""
    if missing:
        return Result(total=None, missing=missing)
    return Result(total=_round(total), missing=[])


def purchase_total(price: Optional[float], mandatory_fees: Optional[float],
                   extra_costs: Optional[float], guaranteed_discount: float = 0.0) -> Result:
    """Total cost of a one-off purchase: price plus fees and extras, minus any guaranteed discount."""
    missing = []
    if price is None:
        missing.append("deal price")
    if mandatory_fees is None:
        missing.append("mandatory fees")
    if extra_costs is None:
        missing.append("extra costs")
    if missing:
        return Result(total=None, missing=missing)
    total = price + mandatory_fees + extra_costs - guaranteed_discount
    return _result(total, [])


def subscription_total(sub: Subscription, months: int) -> Result:
    """Total cost of a subscription over the given months, using the intro price then the regular price."""
    missing = []
    intro_used = min(months, sub.intro_months)
    if intro_used > 0 and sub.intro_price is None:
        missing.append("intro price")
    if sub.one_off_fees is None:
        missing.append("one-off fees")
    regular_months = max(0, months - sub.intro_months)
    if regular_months > 0 and sub.regular_price is None:
        missing.append("regular price")
    if missing:
        return Result(total=None, missing=missing)
    total = sub.one_off_fees
    if intro_used > 0:
        total += sub.intro_price * intro_used
    if regular_months:
        total += sub.regular_price * regular_months
    return _result(total, [])


def compare(deal_total: float, alt: Alternative, deal_currency: Optional[str]) -> Comparison:
    """Compare the deal total with an alternative; a missing value or a currency mismatch leaves it out."""
    unknown = []
    if alt.price is None:
        unknown.append("price")
    if alt.extra_costs is None:
        unknown.append("extra costs")
    if alt.fees is None:
        unknown.append("fees")
    if unknown:
        warning = f"Cannot compare with {alt.name}: unknown {', '.join(unknown)}."
        return Comparison(None, None, None, warning)
    if alt.currency and deal_currency and alt.currency.lower() != deal_currency.lower():
        warning = (f"Cannot compare with {alt.name}: it is priced in {alt.currency}, "
                   f"the deal in {deal_currency}. No currency conversion, so it is left out.")
        return Comparison(None, None, None, warning)
    alt_total = _round(alt.price + alt.extra_costs + alt.fees)
    difference = _round(deal_total - alt_total)
    if difference < 0:
        cheaper = "deal"
    elif difference > 0:
        cheaper = "alternative"
    else:
        cheaper = "equal"
    return Comparison(alt_total, difference, cheaper, None)


def break_even_price(alt_total: float, deal_extra_costs: float) -> float:
    """Highest deal price that still matches the alternative total once the deal's extra costs are added."""
    return _round(alt_total - deal_extra_costs)
