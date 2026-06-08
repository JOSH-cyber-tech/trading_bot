"""
Terminal output helpers.

All user-facing text goes through this module so it's easy to
swap to a richer UI (Rich, Colorama, etc.) without touching CLI logic.
"""

from __future__ import annotations

from client import OrderResult


_SEP = "─" * 56


def print_order_request(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: float | None,
) -> None:
    """Print a summary of the order about to be placed."""
    print(f"\n{_SEP}")
    print("  ORDER REQUEST SUMMARY")
    print(_SEP)
    print(f"  Symbol     : {symbol}")
    print(f"  Side       : {side}")
    print(f"  Type       : {order_type}")
    print(f"  Quantity   : {quantity}")
    if price is not None:
        print(f"  Price      : {price}")
    print(f"{_SEP}\n")


def print_order_result(result: OrderResult) -> None:
    """Print the normalised order response."""
    print(f"{_SEP}")
    print("  ORDER RESPONSE")
    print(_SEP)
    print(f"  Order ID       : {result.order_id}")
    print(f"  Symbol         : {result.symbol}")
    print(f"  Side           : {result.side}")
    print(f"  Type           : {result.order_type}")
    print(f"  Status         : {result.status}")
    print(f"  Orig Qty       : {result.orig_qty}")
    print(f"  Executed Qty   : {result.executed_qty}")
    if result.avg_price and result.avg_price != "0":
        print(f"  Avg Price      : {result.avg_price}")
    if result.order_type == "LIMIT":
        print(f"  Limit Price    : {result.price}")
        print(f"  Time In Force  : {result.time_in_force}")
    print(_SEP)
    print("  ✓  Order placed successfully!\n")


def print_error(message: str) -> None:
    print(f"\n  ✗  ERROR: {message}\n")
