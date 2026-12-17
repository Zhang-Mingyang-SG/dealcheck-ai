"""Pydantic models for the AI analysis, plus validation of a parsed reply."""
from typing import List, Literal, Optional

from pydantic import BaseModel

Category = Literal["physical_product", "used_product", "subscription", "service",
                   "bundle", "travel", "event", "rental", "other"]
Level = Literal["high", "medium", "low"]


class Deal(BaseModel):
    """Basic description of the deal being analysed."""

    title: str
    category: Category
    seller: Optional[str] = None


class Fee(BaseModel):
    """A named fee with an amount that may be unknown."""

    name: str
    amount: Optional[float] = None


class SubscriptionTerms(BaseModel):
    """Pricing terms of a subscription."""

    intro_price: Optional[float] = None
    intro_months: Optional[int] = None
    regular_price: Optional[float] = None
    min_months: Optional[int] = None


class RedFlag(BaseModel):
    """A concern found in the ad, backed by quoted evidence."""

    category: str
    title: str
    severity: Level
    classification: Literal["confirmed_issue", "potential_risk", "information_gap"]
    evidence: str
    explanation: str
    impact: str
    suggested_question: str


class SellerQuestion(BaseModel):
    """A question the buyer should ask the seller."""

    question: str
    reason: str
    priority: Level


class ExtractedFacts(BaseModel):
    """Facts stated in the ad; unknown values are None."""

    advertised_price: Optional[float] = None
    claimed_original_price: Optional[float] = None
    included_items: List[str]
    included_services: List[str]
    conditions: List[str]
    mandatory_fees: List[Fee]
    optional_fees: List[Fee]
    subscription: Optional[SubscriptionTerms] = None
    warranty: Optional[str] = None
    expiry_date: Optional[str] = None


class MarketEstimate(BaseModel):
    """A rough market price range from the model's own knowledge."""

    status: Literal["estimated", "insufficient_information"]
    low: Optional[float] = None
    high: Optional[float] = None
    currency: Optional[str] = None
    basis: str
    confidence: Level
    is_live_market_data: bool


class CalculatorInputs(BaseModel):
    """Values to prefill the cost calculator; unknown values are None."""

    deal_price: Optional[float] = None
    deal_mandatory_fees: Optional[float] = None
    deal_additional_costs: Optional[float] = None
    currency: Optional[str] = None


class Assessment(BaseModel):
    """The overall cautious verdict with its reasoning."""

    verdict: Literal["attractive", "conditional", "unfavourable", "insufficient_data"]
    summary: str
    main_reason: str
    limitations: List[str]


class OtherProduct(BaseModel):
    """A different product or offer that was also shown, kept apart from the deal."""

    name: str
    price: Optional[float] = None
    currency: Optional[str] = None


class Analysis(BaseModel):
    """Top-level structured analysis returned by the model."""

    deal: Deal
    extracted_facts: ExtractedFacts
    red_flags: List[RedFlag]
    seller_questions: List[SellerQuestion]
    market_estimate: MarketEstimate
    calculator_inputs: CalculatorInputs
    missing_information: List[str]
    assessment: Assessment
    other_products: List[OtherProduct]


def recomputed_discount_percent(facts: ExtractedFacts) -> Optional[float]:
    """Return the discount percent from the two prices, or None if unknown."""
    orig, now = facts.claimed_original_price, facts.advertised_price
    if orig is None or now is None or orig <= 0:
        return None
    return (orig - now) / orig * 100


def validate_analysis(a: Analysis) -> List[str]:
    """Return readable problems with a parsed analysis (empty list means OK)."""
    problems: List[str] = []
    n = len(a.seller_questions)
    if not 3 <= n <= 8:
        problems.append(f"The AI returned {n} seller questions; expected 3 to 8.")
    for flag in a.red_flags:
        if not flag.evidence.strip():
            problems.append(f"Red flag '{flag.title}' has no evidence quoted from the ad.")
    m = a.market_estimate
    if m.low is not None and m.high is not None and m.low > m.high:
        problems.append("The market estimate has low above high.")
    if m.is_live_market_data:
        problems.append("The market estimate claims live market data, which the app cannot provide.")
    return problems
