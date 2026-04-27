from __future__ import annotations

import time
from decimal import Decimal
from typing import Literal

from arbbot.config import DexConfig, ExchangeConfig
from arbbot.exchanges.base import ExchangeAdapter
from arbbot.models import OrderBookLevel, OrderBookSnapshot, Ticker, TradeResult

ETH_DECIMALS = 18
WETH_ADDRESS = "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"
USDT_ADDRESS = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
USDC_ADDRESS = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
WBTC_ADDRESS = "0x2260FAC5E5542a773Aa44fBCfeDf7C193bc2C599"
DAI_ADDRESS = "0x6B175474E89094C44Da98b954EedeAC495271d0F"

TOKEN_ADDRESSES: dict[str, str] = {
    "ETH": WETH_ADDRESS,
    "WETH": WETH_ADDRESS,
    "USDT": USDT_ADDRESS,
    "USDC": USDC_ADDRESS,
    "WBTC": WBTC_ADDRESS,
    "BTC": WBTC_ADDRESS,
    "DAI": DAI_ADDRESS,
}

TOKEN_DECIMALS: dict[str, int] = {
    "ETH": 18,
    "WETH": 18,
    "USDT": 6,
    "USDC": 6,
    "WBTC": 8,
    "BTC": 8,
    "DAI": 18,
}

PROBE_SIZES = [Decimal("0.01"), Decimal("0.1"), Decimal("0.5"), Decimal("1"), Decimal("5")]


class DexAdapter(ExchangeAdapter):

    def __init__(self, config: ExchangeConfig, dex_config: DexConfig) -> None:
        self._config = config
        self._dex_config = dex_config
        self._uniswap = None
        self._web3 = None

    @property
    def exchange_id(self) -> str:
        return self._config.id

    @property
    def exchange_type(self) -> Literal["cex", "dex"]:
        return "dex"

    async def connect(self) -> None:
        from uniswap import Uniswap
        from web3 import Web3

        self._web3 = Web3(Web3.HTTPProvider(self._dex_config.rpc_url))
        address = None
        private_key = None
        if self._dex_config.private_key:
            private_key = self._dex_config.private_key
            acct = self._web3.eth.account.from_key(private_key)
            address = acct.address

        version = 3 if "v3" in self._config.id else 2
        self._uniswap = Uniswap(
            address=address,
            private_key=private_key,
            version=version,
            provider=self._dex_config.rpc_url,
        )

    async def disconnect(self) -> None:
        pass

    def _resolve_token(self, symbol: str) -> tuple[str, str, int, int]:
        base, quote = symbol.split("/")
        base_addr = TOKEN_ADDRESSES.get(base, "")
        quote_addr = TOKEN_ADDRESSES.get(quote, "")
        base_dec = TOKEN_DECIMALS.get(base, 18)
        quote_dec = TOKEN_DECIMALS.get(quote, 18)
        return base_addr, quote_addr, base_dec, quote_dec

    async def fetch_ticker(self, symbol: str) -> Ticker:
        base_addr, quote_addr, base_dec, quote_dec = self._resolve_token(symbol)
        qty = 10**base_dec
        try:
            raw_out = self._uniswap.get_price_input(
                self._web3.to_checksum_address(base_addr),
                self._web3.to_checksum_address(quote_addr),
                qty,
            )
            price = Decimal(str(raw_out)) / Decimal(10**quote_dec)
        except Exception:
            price = Decimal("0")

        return Ticker(
            exchange_id=self.exchange_id,
            symbol=symbol,
            bid=price,
            ask=price,
            last=price,
            volume_24h=Decimal("0"),
            timestamp=time.time(),
        )

    async def fetch_order_book(self, symbol: str, depth: int = 20) -> OrderBookSnapshot:
        base_addr, quote_addr, base_dec, quote_dec = self._resolve_token(symbol)
        base_cksum = self._web3.to_checksum_address(base_addr)
        quote_cksum = self._web3.to_checksum_address(quote_addr)

        levels: list[OrderBookLevel] = []
        for size in PROBE_SIZES:
            qty_raw = int(size * Decimal(10**base_dec))
            try:
                raw_out = self._uniswap.get_price_input(base_cksum, quote_cksum, qty_raw)
                effective_price = Decimal(str(raw_out)) / Decimal(10**quote_dec) / size
                levels.append(OrderBookLevel(price=effective_price, quantity=size))
            except Exception:
                continue

        return OrderBookSnapshot(
            exchange_id=self.exchange_id,
            symbol=symbol,
            bids=tuple(levels),
            asks=tuple(levels),
            timestamp=time.time(),
        )

    async def get_trading_fee(self, symbol: str) -> Decimal:
        if "v3" in self._config.id:
            return Decimal("0.003")
        return Decimal("0.003")

    async def estimate_gas_cost_usd(self, gas_price_gwei: Decimal | None = None) -> Decimal:
        if not self._web3:
            return Decimal("0")
        try:
            gp = gas_price_gwei or Decimal(str(self._web3.eth.gas_price)) / Decimal("1e9")
            swap_gas = Decimal("150000")
            cost_eth = gp * swap_gas / Decimal("1e9")
            return cost_eth
        except Exception:
            return Decimal("0.01")

    async def create_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        amount: Decimal,
        price: Decimal | None = None,
    ) -> TradeResult:
        base_addr, quote_addr, base_dec, quote_dec = self._resolve_token(symbol)
        base_cksum = self._web3.to_checksum_address(base_addr)
        quote_cksum = self._web3.to_checksum_address(quote_addr)

        qty_raw = int(amount * Decimal(10**base_dec))

        if side == "buy":
            tx = self._uniswap.make_trade(quote_cksum, base_cksum, qty_raw)
        else:
            tx = self._uniswap.make_trade(base_cksum, quote_cksum, qty_raw)

        return TradeResult(
            opportunity_id="",
            leg_index=0,
            exchange_id=self.exchange_id,
            order_id=str(tx) if tx else "",
            status="filled",
            fill_price=price or Decimal("0"),
            fill_quantity=amount,
            fee_paid=Decimal("0"),
            timestamp=time.time(),
            is_paper=False,
        )

    async def fetch_balance(self) -> dict[str, Decimal]:
        if not self._web3 or not self._dex_config.private_key:
            return {}
        acct = self._web3.eth.account.from_key(self._dex_config.private_key)
        bal = self._web3.eth.get_balance(acct.address)
        return {"ETH": Decimal(str(bal)) / Decimal("1e18")}

    async def get_supported_symbols(self) -> list[str]:
        return ["ETH/USDT", "ETH/USDC", "ETH/DAI", "WBTC/ETH"]
