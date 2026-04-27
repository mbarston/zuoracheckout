from __future__ import annotations

from decimal import Decimal

from arbbot.risk.fees import FeeCalculator
from arbbot.risk.slippage import SlippageEstimator
from arbbot.models import OrderBookLevel, OrderBookSnapshot

import time


def test_fee_calculator_default():
    calc = FeeCalculator()
    bps = calc.estimate_fee_bps("unknown_exchange")
    assert bps == Decimal("10")


def test_fee_rate_to_bps():
    calc = FeeCalculator()
    assert calc.fee_rate_to_bps(Decimal("0.001")) == Decimal("10")
    assert calc.fee_rate_to_bps(Decimal("0.003")) == Decimal("30")


def test_slippage_single_level():
    est = SlippageEstimator()
    book = OrderBookSnapshot(
        exchange_id="test",
        symbol="ETH/USDT",
        bids=(OrderBookLevel(Decimal("2000"), Decimal("10")),),
        asks=(OrderBookLevel(Decimal("2001"), Decimal("10")),),
        timestamp=time.time(),
    )
    slippage = est.estimate_from_order_book(book, "buy", Decimal("5"))
    assert slippage == Decimal("0")


def test_slippage_multiple_levels():
    est = SlippageEstimator()
    asks = (
        OrderBookLevel(Decimal("2000"), Decimal("1")),
        OrderBookLevel(Decimal("2001"), Decimal("1")),
        OrderBookLevel(Decimal("2002"), Decimal("1")),
    )
    book = OrderBookSnapshot(
        exchange_id="test",
        symbol="ETH/USDT",
        bids=(),
        asks=asks,
        timestamp=time.time(),
    )
    slippage = est.estimate_from_order_book(book, "buy", Decimal("2"))
    assert slippage > Decimal("0")


def test_slippage_empty_book():
    est = SlippageEstimator()
    book = OrderBookSnapshot(
        exchange_id="test",
        symbol="ETH/USDT",
        bids=(),
        asks=(),
        timestamp=time.time(),
    )
    slippage = est.estimate_from_order_book(book, "buy", Decimal("1"))
    assert slippage == Decimal("0")
