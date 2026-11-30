"""Local list-price estimates for a single full pass of the dubbing script."""
from decimal import Decimal

# Public API USD / 1,000 input characters. Account plans and actual usage can differ.
_USD_PER_1000 = {
    "eleven_v4": Decimal("0.08"),
    "eleven_v4_turbo": Decimal("0.04"),
}


def estimate_elevenlabs_cost(model_id: str, character_count: int) -> Decimal | None:
    """Return a decimal USD estimate or None for an unpriced model."""
    price = _USD_PER_1000.get(model_id)
    if price is None:
        return None
    return price * character_count / 1000


def format_elevenlabs_cost(model_id: str, character_count: int) -> str:
    estimate = estimate_elevenlabs_cost(model_id, character_count)
    base = f"配音费用预估：{model_id}，约 {character_count:,} 字符"
    if estimate is None:
        return f"{base}；暂无此模型的内置报价，请查 ElevenLabs 官方定价。"
    amount = f"{estimate:.5f}".rstrip("0").rstrip(".")
    return (
        f"{base}，约 US${amount}（完整稿合成一遍；未扣除缓存，未计重试、"
        "合段和重合成差异；实扣以账户为准）。"
    )
