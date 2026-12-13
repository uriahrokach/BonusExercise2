from dataclasses import dataclass, field
from decimal import Decimal


@dataclass
class CallTokens:
    """The tokens of one call to Claude, its retries included."""

    step: str
    # Includes the tokens read from or written to the cache.
    input_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    # Includes the model's thinking.
    output_tokens: int


@dataclass
class AgentResult[Output]:
    """What a pipeline step produced, and what it took."""

    output: Output
    model: str
    prompt_version: int
    # Unknown when a Claude plan pays, or the model is too new to have a listed price.
    cost_usd: Decimal | None
    calls: list[CallTokens] = field(default_factory=list)
