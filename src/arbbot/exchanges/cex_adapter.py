from __future__ import annotations

import time
from decimal import Decimal
from typing import Literal

import ccxt.async_support as ccxt_async

from arbbot.config import ExchangeConfig
from arbbot.exchanges.base import ExchangeAdapter
from arbbot.models import OrderBookLevel, OrderBookSnapshot, Ticker, TradeResult


class CexAdapter(ExchangeAdapter):

    def __init__(self, config: ExchangeConfig) -> None:
        self._config = config
        params: dict = {
            "enableRateLimit": True,
        }
        if config.api_key:
            params["apiKey"] = config.api_key
        if config.api_secret:
            params["secret"] = config.api_secret
        if config.password:
            params["password"] = config.password
        if config.sandbox:
            params["sandbox"] = True
        if config.rate_limit_override:
            params["rateLimit"] = config.rate_limit_override
        params.update(config.extra)

        exchange_class = getattr(ccxt_async, config.id, None)
        if exchange_class is None:
            raise ValueError(f"Unknown CCXT exchange: {config.id}")
        self._exchange: ccxt_async.Exchange = exchange_class(params)
        self._fee_cache: dict[str, Decimal] = {}

    @property
    def exchange_id(self) -> str:
        return self._config.id

    @property
    def exchange_type(self) -> Literal["cex", "dex"]:
        return "cex"

    async def connect(self) -> None:
        await self._exchange.load_markets()

    async def disconnect(self) -> None:
        await self._exchange.close()

    async def fetch_ticker(self, symbol: str) -> Ticker:
        raw = await self._exchange.fetch_ticker(symbol)
        return Ticker(
            exchange_id=self.exchange_id,
            symbol=symbol,
            bid=Decimal(str(raw.get("bid") or 0)),
            ask=Decimal(str(raw.get("ask") or 0)),
            last=Decimal(str(raw.get("last") or 0)),
            volume_24h=Decimal(str(raw.get("baseVolume") or 0)),
            timestamp=raw.get("timestamp", time.time() * 1000) / 1000,
        )

    async def fetch_order_book(self, symbol: str, depth: int = 20) -> OrderBookSnapshot:
        raw = await self._exchange.fetch_order_book(symbol, limit=depth)
        bids = tuple(
            OrderBookLevel(price=Decimal(str(p)), quantity=Decimal(str(q)))
            for p, q in raw.get("bids", [])
        )
        asks = tuple(
            OrderBookLevel(price=Decimal(str(p)), quantity=Decimal(str(q)))
            for p, q in raw.get("asks", [])
        )
        ts = raw.get("timestamp")
        return OrderBookSnapshot(
            exchange_id=self.exchange_id,
            symbol=symbol,
            bids=bids,
            asks=asks,
            timestamp=ts / 1000 if ts else time.time(),
        )

    async def get_trading_fee(self, symbol: str) -> Decimal:
        if symbol in self._fee_cache:
            return self._fee_cache[symbol]
        try:
            fees = self._exchange.calculate_fee(symbol, "market", "buy", 1, 1)
            rate = Decimal(str(fees.get("rate", "0.001")))
        except Exception:
            rate = Decimal("0.001")
        self._fee_cache[symbol] = rate
        return rate

    async def create_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        amount: Decimal,
        price: Decimal | None = None,
    ) -> TradeResult:
        raw = await self._exchange.create_order(
            symbol, order_type, side, float(amount), float(price) if price else None
        )
        fee_cost = Decimal(str((raw.get("fee") or {}).get("cost") or 0))
        return TradeResult(
            opportunity_id="",
            leg_index=0,
            exchange_id=self.exchange_id,
            order_id=str(raw.get("id", "")),
            status="filled" if raw.get("status") == "closed" else "partial",
            fill_price=Decimal(str(raw.get("average") or raw.get("price") or 0)),
            fill_quantity=Decimal(str(raw.get("filled") or amount)),
            fee_paid=fee_cost,
            timestamp=time.time(),
            is_paper=False,
        )

    async def fetch_balance(self) -> dict[str, Decimal]:
        raw = await self._exchange.fetch_balance()
        result: dict[str, Decimal] = {}
        free = raw.get("free", {})
        for currency, amount in free.items():
            if amount and float(amount) > 0:
                result[currency] = Decimal(str(amount))
        return result

    async def get_supported_symbols(self) -> list[str]:
        if not self._exchange.markets:
            await self._exchange.load_markets()
        return list(self._exchange.markets.keys())
