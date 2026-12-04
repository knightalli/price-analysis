import pandas as pd

from price_analysis.models import MatchedProduct
from price_analysis.rules import PricingRules


def comparisons_frame(matched: list[MatchedProduct]) -> pd.DataFrame:
    """Сравнение с конкурентами"""
    rows = []
    for product in matched:
        for competitor, price in product.competitor_prices.items():
            rows.append({
                "sku": product.sku,
                "competitor": competitor,
                "own_price": product.own_price,
                "competitor_price": price,
            })
    return pd.DataFrame(rows)


def competitor_summary(
        frame: pd.DataFrame, rules: PricingRules) -> dict[str, dict]:
    """Статистика по конкурентам"""
    if frame.empty:
        return {}
    frame["cheaper"] = frame["competitor_price"] < frame["own_price"]
    frame["gap_pct"] = (frame["own_price"] - frame["competitor_price"]) / frame["own_price"]
    frame["dumping"] = frame["competitor_price"] < frame["own_price"] * (1 - rules.dumping_threshold)

    summary = {}
    for competitor, group in frame.groupby("competitor"):
        summary[str(competitor)] = {
            "products": len(group),
            "cheaper_share": round(group["cheaper"].mean(), 3),
            "avg_gap_pct": round(group["gap_pct"].mean(), 4),
            "dumping_count": int(group["dumping"].sum()),
        }
    return summary
