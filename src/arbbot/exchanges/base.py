from __future__ import annotations

from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Literal

from arbbot.models import OrderBookSnapshot, Ticker, TradeResult


class ExchangeAdapter(ABC):

    @property
    @abstractmethod
    def exchange_id(self) -> str: ...

    @property
    @abstractmethod
    def exchange_type(self) -> Literal["cex", "dex"]: ...

    @abstractmethod
    async def connect(self) -> None: ...

    @abstractmethod
    async def disconnect(self) -> None: ...

    @abstractmethod
    async def fetch_ticker(self, symbol: str) -> Ticker: ...

    @abstractmethod
    async def fetch_order_book(self, symbol: str, depth: int = 20) -> OrderBookSnapshot: ...

    @abstractmethod
    async def get_trading_fee(self, symbol: str) -> Decimal: ...

    @abstractmethod
    async def create_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        amount: Decimal,
        price: Decimal | None = None,
    ) -> TradeResult: ...

    @abstractmethod
    async def fetch_balance(self) -> dict[str, Decimal]: ...

    @abstractmethod
    async def get_supported_symbols(self) -> list[str]: ...
