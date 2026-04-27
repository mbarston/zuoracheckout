from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal


@dataclass(frozen=True, slots=True)
class OrderBookLevel:
    price: Decimal
    quantity: Decimal


@dataclass(frozen=True, slots=True)
class OrderBookSnapshot:
    exchange_id: str
    symbol: str
    bids: tuple[OrderBookLevel, ...]
    asks: tuple[OrderBookLevel, ...]
    timestamp: float

    @property
    def best_bid(self) -> OrderBookLevel | None:
        return self.bids[0] if self.bids else None

    @property
    def best_ask(self) -> OrderBookLevel | None:
        return self.asks[0] if self.asks else None

    @property
    def spread_bps(self) -> Decimal | None:
        if not self.best_bid or not self.best_ask or self.best_ask.price == 0:
            return None
        return (self.best_ask.price - self.best_bid.price) / self.best_ask.price * Decimal("10000")


@dataclass(frozen=True, slots=True)
class Ticker:
    exchange_id: str
    symbol: str
    bid: Decimal
    ask: Decimal
    last: Decimal
    volume_24h: Decimal
    timestamp: float


@dataclass(frozen=True, slots=True)
class TradeLeg:
    exchange_id: str
    symbol: str
    side: Literal["buy", "sell"]
    price: Decimal
    quantity: Decimal
    order_type: Literal["market", "limit"] = "market"


@dataclass(frozen=True, slots=True)
class ArbitrageOpportunity:
    strategy: str
    legs: tuple[TradeLeg, ...]
    gross_profit_bps: Decimal
    estimated_fees_bps: Decimal
    estimated_slippage_bps: Decimal
    net_profit_bps: Decimal
    net_profit_usd: Decimal
    confidence: float
    detected_at: float
    expires_at: float
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])

    @property
    def is_profitable(self) -> bool:
        return self.net_profit_bps > 0


@dataclass(slots=True)
class TradeResult:
    opportunity_id: str
    leg_index: int
    exchange_id: str
    order_id: str
    status: Literal["filled", "partial", "failed", "simulated"]
    fill_price: Decimal
    fill_quantity: Decimal
    fee_paid: Decimal
    timestamp: float
    is_paper: bool
