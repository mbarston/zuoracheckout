from __future__ import annotations

import time
from decimal import Decimal

import pytest

from arbbot.config import AppConfig, RiskConfig, StrategyConfig
from arbbot.feeds.aggregator import PriceFeedAggregator
from arbbot.models import OrderBookLevel, OrderBookSnapshot
from arbbot.risk.manager import RiskManager


def make_book(
    exchange_id: str,
    symbol: str,
    bid_price: float,
    ask_price: float,
    quantity: float = 1.0,
    depth: int = 3,
) -> OrderBookSnapshot:
    bids = tuple(
        OrderBookLevel(
            price=Decimal(str(bid_price - i * 0.01)),
            quantity=Decimal(str(quantity)),
        )
        for i in range(depth)
    )
    asks = tuple(
        OrderBookLevel(
            price=Decimal(str(ask_price + i * 0.01)),
            quantity=Decimal(str(quantity)),
        )
        for i in range(depth)
    )
    return OrderBookSnapshot(
        exchange_id=exchange_id,
        symbol=symbol,
        bids=bids,
        asks=asks,
        timestamp=time.time(),
    )


@pytest.fixture
def risk_config() -> RiskConfig:
    return RiskConfig(
        max_position_usd=5000.0,
        max_daily_loss_usd=100.0,
        max_concurrent_trades=3,
        slippage_buffer_bps=5.0,
    )


@pytest.fixture
def risk_manager(risk_config) -> RiskManager:
    return RiskManager(risk_config)


@pytest.fixture
def strategy_config() -> StrategyConfig:
    return StrategyConfig(
        enabled=True,
        min_profit_bps=5.0,
        max_trade_size_usd=1000.0,
        cooldown_seconds=1.0,
    )


@pytest.fixture
def aggregator() -> PriceFeedAggregator:
    return PriceFeedAggregator(stale_threshold=60.0)
