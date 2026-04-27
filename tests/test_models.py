from __future__ import annotations

import time
from decimal import Decimal

from arbbot.models import (
    ArbitrageOpportunity,
    OrderBookLevel,
    OrderBookSnapshot,
    Ticker,
    TradeLeg,
    TradeResult,
)


def test_order_book_best_bid_ask():
    bids = (
        OrderBookLevel(Decimal("100.5"), Decimal("1.0")),
        OrderBookLevel(Decimal("100.0"), Decimal("2.0")),
    )
    asks = (
        OrderBookLevel(Decimal("101.0"), Decimal("1.0")),
        OrderBookLevel(Decimal("101.5"), Decimal("2.0")),
    )
    book = OrderBookSnapshot("binance", "ETH/USDT", bids, asks, time.time())
    assert book.best_bid.price == Decimal("100.5")
    assert book.best_ask.price == Decimal("101.0")


def test_order_book_spread():
    bids = (OrderBookLevel(Decimal("100"), Decimal("1")),)
    asks = (OrderBookLevel(Decimal("101"), Decimal("1")),)
    book = OrderBookSnapshot("binance", "ETH/USDT", bids, asks, time.time())
    spread = book.spread_bps
    expected = (Decimal("101") - Decimal("100")) / Decimal("101") * Decimal("10000")
    assert abs(spread - expected) < Decimal("0.01")


def test_order_book_empty():
    book = OrderBookSnapshot("binance", "ETH/USDT", (), (), time.time())
    assert book.best_bid is None
    assert book.best_ask is None
    assert book.spread_bps is None


def test_ticker():
    t = Ticker("binance", "ETH/USDT", Decimal("100"), Decimal("101"), Decimal("100.5"), Decimal("1000"), time.time())
    assert t.exchange_id == "binance"
    assert t.bid == Decimal("100")


def test_opportunity_is_profitable():
    now = time.time()
    opp = ArbitrageOpportunity(
        strategy="cex_to_cex",
        legs=(
            TradeLeg("binance", "ETH/USDT", "buy", Decimal("100"), Decimal("1")),
            TradeLeg("kraken", "ETH/USDT", "sell", Decimal("101"), Decimal("1")),
        ),
        gross_profit_bps=Decimal("99"),
        estimated_fees_bps=Decimal("20"),
        estimated_slippage_bps=Decimal("5"),
        net_profit_bps=Decimal("74"),
        net_profit_usd=Decimal("0.74"),
        confidence=0.9,
        detected_at=now,
        expires_at=now + 5,
    )
    assert opp.is_profitable is True


def test_opportunity_not_profitable():
    now = time.time()
    opp = ArbitrageOpportunity(
        strategy="cex_to_cex",
        legs=(),
        gross_profit_bps=Decimal("10"),
        estimated_fees_bps=Decimal("20"),
        estimated_slippage_bps=Decimal("5"),
        net_profit_bps=Decimal("-15"),
        net_profit_usd=Decimal("-0.15"),
        confidence=0.1,
        detected_at=now,
        expires_at=now + 5,
    )
    assert opp.is_profitable is False


def test_trade_result():
    r = TradeResult(
        opportunity_id="abc",
        leg_index=0,
        exchange_id="binance",
        order_id="123",
        status="simulated",
        fill_price=Decimal("100"),
        fill_quantity=Decimal("1"),
        fee_paid=Decimal("0.1"),
        timestamp=time.time(),
        is_paper=True,
    )
    assert r.is_paper
    assert r.status == "simulated"
