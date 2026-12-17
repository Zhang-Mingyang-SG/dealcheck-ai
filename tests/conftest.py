"""Shared test helpers for building valid analyses."""


def q(text, priority="medium"):
    """Build a SellerQuestion with the given text."""
    from schema import SellerQuestion

    return SellerQuestion(question=text, reason="Needed to judge the deal.", priority=priority)


def make_analysis(**overrides):
    """Build a valid sofa Analysis, applying optional overrides."""
    from schema import (
        Analysis, Assessment, CalculatorInputs, Deal, ExtractedFacts,
        MarketEstimate, RedFlag,
    )

    advertised = overrides.get("advertised_price", 1799)
    deal_price = overrides.get("deal_price", 1799)
    flag = RedFlag(
        category="pricing",
        title="Unverified original price",
        severity="medium",
        classification="potential_risk",
        evidence=overrides.get("red_flag_evidence", "Was $2,999, now $1,799"),
        explanation="The original price cannot be checked from the ad.",
        impact="The real discount may be smaller than advertised.",
        suggested_question="Where was the $2,999 price offered?",
    )
    market = dict(status="insufficient_information", low=None, high=None,
                  currency="SGD", basis="Not enough detail to estimate.",
                  confidence="low", is_live_market_data=False)
    market.update(overrides.get("market", {}))
    return Analysis(
        deal=Deal(title="3-seater sofa", category="physical_product", seller="Example Furniture"),
        extracted_facts=ExtractedFacts(
            advertised_price=advertised, claimed_original_price=2999,
            included_items=["3-seater sofa"], included_services=[], conditions=[],
            mandatory_fees=[], optional_fees=[], subscription=None,
            warranty=None, expiry_date=None),
        red_flags=[flag],
        seller_questions=overrides.get(
            "seller_questions", [q("Is delivery included?"), q("What is the warranty?"),
                                 q("Can I view the sofa first?")]),
        market_estimate=MarketEstimate(**market),
        calculator_inputs=CalculatorInputs(
            deal_price=deal_price, deal_mandatory_fees=None,
            deal_additional_costs=None, currency="SGD"),
        missing_information=["Delivery cost"],
        assessment=Assessment(
            verdict=overrides.get("verdict", "conditional"),
            summary="Price looks plausible but key details are missing.",
            main_reason="Original price is unverified.",
            limitations=["No live market data."]),
        other_products=overrides.get("other_products", []),
    )
