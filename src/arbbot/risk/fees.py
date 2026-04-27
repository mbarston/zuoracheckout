from __future__ import annotations

from decimal import Decimal

from arbbot.exchanges.base import ExchangeAdapter

_DEFAULT_CEX_FEE = Decimal("0.001")
_DEFAULT_DEX_FEE = Decimal("0.003")

_BPS = Decimal("10000")


class FeeCalculator:

    def __init__(self) -> None:
        self._cache: dict[tuple[str, str], Decimal] = {}

    async def get_fee_rate(self, exchange: ExchangeAdapter, symbol: str) -> Decimal:
        key = (exchange.exchange_id, symbol)
        if key in self._cache:
            return self._cache[key]
        try:
            rate = await exchange.get_trading_fee(symbol)
        except Exception:
            rate = _DEFAULT_DEX_FEE if exchange.exchange_type == "dex" else _DEFAULT_CEX_FEE
        self._cache[key] = rate
        return rate

    def fee_rate_to_bps(self, rate: Decimal) -> Decimal:
        return rate * _BPS

    def estimate_fee_bps(self, exchange_id: str) -> Decimal:
        for (ex_id, _sym), rate in self._cache.items():
            if ex_id == exchange_id:
                return rate * _BPS
        return _DEFAULT_CEX_FEE * _BPS
