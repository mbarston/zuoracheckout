from __future__ import annotations

from decimal import Decimal

from arbbot.models import OrderBookSnapshot

_BPS = Decimal("10000")


class SlippageEstimator:

    def estimate_from_order_book(
        self, book: OrderBookSnapshot, side: str, quantity: Decimal
    ) -> Decimal:
        if side == "buy":
            levels = book.asks
        else:
            levels = book.bids

        if not levels:
            return Decimal("0")

        best_price = levels[0].price
        if best_price <= 0:
            return Decimal("0")

        remaining = quantity
        total_cost = Decimal("0")

        for level in levels:
            fill = min(remaining, level.quantity)
            total_cost += fill * level.price
            remaining -= fill
            if remaining <= 0:
                break

        if remaining > 0:
            if levels:
                total_cost += remaining * levels[-1].price

        filled = quantity
        if filled <= 0:
            return Decimal("0")

        vwap = total_cost / filled
        slippage_bps = abs(vwap - best_price) / best_price * _BPS
        return slippage_bps
