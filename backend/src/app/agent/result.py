from dataclasses import dataclass
from decimal import Decimal


@dataclass
class AgentResult[Output]:
    """What a pipeline step produced, and what it took."""

    output: Output
    model: str
    prompt_version: int
    # Unknown when a Claude plan pays, or the model is too new to have a listed price.
    cost_usd: Decimal | None
