from __future__ import annotations

import time

from tests.conftest import make_book

from arbbot.feeds.aggregator import PriceFeedAggregator


def test_update_and_get_books(aggregator):
    book = make_book("binance", "ETH/USDT", 2000.0, 2001.0)
    aggregator.update_order_book(book)

    books = aggregator.get_books_for_symbol("ETH/USDT")
    assert "binance" in books
    assert books["binance"].best_bid.price == book.best_bid.price


def test_multiple_exchanges(aggregator):
    aggregator.update_order_book(make_book("binance", "ETH/USDT", 2000.0, 2001.0))
    aggregator.update_order_book(make_book("kraken", "ETH/USDT", 2002.0, 2003.0))

    books = aggregator.get_books_for_symbol("ETH/USDT")
    assert len(books) == 2
    assert "binance" in books
    assert "kraken" in books


def test_stale_data_excluded():
    agg = PriceFeedAggregator(stale_threshold=1.0)
    book = make_book("binance", "ETH/USDT", 2000.0, 2001.0)

    old_book = type(book)(
        exchange_id=book.exchange_id,
        symbol=book.symbol,
        bids=book.bids,
        asks=book.asks,
        timestamp=time.time() - 10,
    )
    agg.update_order_book(old_book)

    books = agg.get_books_for_symbol("ETH/USDT")
    assert len(books) == 0


def test_get_books_for_exchange(aggregator):
    aggregator.update_order_book(make_book("binance", "ETH/USDT", 2000.0, 2001.0))
    aggregator.update_order_book(make_book("binance", "BTC/USDT", 50000.0, 50001.0))
    aggregator.update_order_book(make_book("kraken", "ETH/USDT", 2002.0, 2003.0))

    books = aggregator.get_books_for_exchange("binance")
    assert len(books) == 2
    assert "ETH/USDT" in books
    assert "BTC/USDT" in books


def test_exchange_ids_and_symbols(aggregator):
    aggregator.update_order_book(make_book("binance", "ETH/USDT", 2000.0, 2001.0))
    aggregator.update_order_book(make_book("kraken", "BTC/USDT", 50000.0, 50001.0))

    assert aggregator.exchange_ids == {"binance", "kraken"}
    assert aggregator.symbols == {"ETH/USDT", "BTC/USDT"}
