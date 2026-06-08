"""
Binance Futures Testnet – Trading Bot CLI
==========================================

Usage examples
--------------
# Market BUY
python main.py place-order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

# Limit SELL
python main.py place-order --symbol ETHUSDT --side SELL --type LIMIT \\
    --quantity 0.1 --price 3200

# Check open orders
python main.py open-orders --symbol BTCUSDT

# Credentials via env (recommended):
export BINANCE_API_KEY=your_key
export BINANCE_API_SECRET=your_secret

# Or inline (not recommended for production):
python main.py place-order --api-key KEY --api-secret SECRET ...
"""

from __future__ import annotations

import argparse
import logging
import sys

from client import BinanceFuturesClient
from config import get_credentials
from exceptions import BinanceAPIError, BinanceAuthError, BinanceNetworkError, BinanceValidationError
from log_config import setup_logging
from output import print_error, print_order_request, print_order_result

logger = logging.getLogger("trading_bot.cli")


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading-bot",
        description="Binance Futures Testnet – simple order CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # Global flags
    parser.add_argument(
        "--api-key",
        metavar="KEY",
        help="Binance API key (default: $BINANCE_API_KEY)",
    )
    parser.add_argument(
        "--api-secret",
        metavar="SECRET",
        help="Binance API secret (default: $BINANCE_API_SECRET)",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Emit DEBUG logs to the console as well as the log file.",
    )

    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    sub.required = True

    # ---- place-order ----
    po = sub.add_parser(
        "place-order",
        help="Place a MARKET or LIMIT order.",
        description="Place a MARKET or LIMIT order on USDT-M Futures Testnet.",
    )
    po.add_argument(
        "--symbol", "-s",
        required=True,
        metavar="SYMBOL",
        help="Trading pair, e.g. BTCUSDT",
    )
    po.add_argument(
        "--side",
        required=True,
        choices=["BUY", "SELL"],
        type=str.upper,
        help="BUY or SELL",
    )
    po.add_argument(
        "--type", "-t",
        dest="order_type",
        required=True,
        choices=["MARKET", "LIMIT"],
        type=str.upper,
        help="Order type: MARKET or LIMIT",
    )
    po.add_argument(
        "--quantity", "-q",
        required=True,
        type=float,
        metavar="QTY",
        help="Contract quantity (must be positive)",
    )
    po.add_argument(
        "--price", "-p",
        type=float,
        default=None,
        metavar="PRICE",
        help="Limit price (required when --type LIMIT)",
    )
    po.add_argument(
        "--tif",
        default="GTC",
        choices=["GTC", "IOC", "FOK"],
        help="Time-in-force for LIMIT orders (default: GTC)",
    )

    # ---- open-orders ----
    oo = sub.add_parser(
        "open-orders",
        help="List open orders.",
    )
    oo.add_argument(
        "--symbol", "-s",
        default=None,
        metavar="SYMBOL",
        help="Filter by symbol (optional)",
    )

    # ---- account ----
    sub.add_parser(
        "account",
        help="Display account balances.",
    )

    return parser


# ---------------------------------------------------------------------------
# Command handlers
# ---------------------------------------------------------------------------

def cmd_place_order(client: BinanceFuturesClient, args: argparse.Namespace) -> int:
    """Handle the place-order sub-command. Returns exit code."""
    # Extra cross-field validation
    if args.order_type == "LIMIT" and args.price is None:
        print_error("--price is required when --type is LIMIT.")
        logger.error("User did not supply --price for a LIMIT order.")
        return 1

    print_order_request(
        symbol=args.symbol,
        side=args.side,
        order_type=args.order_type,
        quantity=args.quantity,
        price=args.price,
    )

    result = client.place_order(
        symbol=args.symbol,
        side=args.side,
        order_type=args.order_type,
        quantity=args.quantity,
        price=args.price,
        time_in_force=args.tif,
    )

    print_order_result(result)
    return 0


def cmd_open_orders(client: BinanceFuturesClient, args: argparse.Namespace) -> int:
    orders = client.get_open_orders(symbol=args.symbol)
    if not orders:
        print("\n  No open orders found.\n")
        return 0

    print(f"\n  Open orders ({len(orders)} total):")
    print("─" * 56)
    for o in orders:
        print(
            f"  [{o['orderId']}] {o['symbol']} {o['side']} {o['type']} "
            f"qty={o['origQty']} price={o.get('price','N/A')} status={o['status']}"
        )
    print()
    return 0


def cmd_account(client: BinanceFuturesClient, _args: argparse.Namespace) -> int:
    account = client.get_account()
    assets = [a for a in account.get("assets", []) if float(a.get("walletBalance", 0)) > 0]
    print("\n  Account Balances (non-zero):")
    print("─" * 56)
    for a in assets:
        print(f"  {a['asset']:10s}  wallet={a['walletBalance']:>16}  unrealisedPnl={a.get('unrealizedProfit','0'):>12}")
    if not assets:
        print("  (no non-zero balances)")
    print()
    return 0


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    setup_logging(verbose=args.verbose)
    logger.debug("CLI args: %s", vars(args))

    # Load credentials
    try:
        api_key, api_secret = get_credentials(
            api_key=args.api_key,
            api_secret=args.api_secret,
        )
    except EnvironmentError as exc:
        print_error(str(exc))
        return 1

    # Instantiate client
    client = BinanceFuturesClient(api_key=api_key, api_secret=api_secret)

    # Dispatch
    try:
        if args.command == "place-order":
            return cmd_place_order(client, args)
        elif args.command == "open-orders":
            return cmd_open_orders(client, args)
        elif args.command == "account":
            return cmd_account(client, args)
        else:
            parser.print_help()
            return 1

    except BinanceValidationError as exc:
        logger.error("Validation error: %s", exc)
        print_error(f"Validation: {exc}")
        return 1

    except BinanceAuthError as exc:
        logger.error("Auth error: %s", exc)
        print_error(f"Authentication failed – check your API key/secret.\nDetail: {exc}")
        return 1

    except BinanceAPIError as exc:
        logger.error("API error: code=%s msg=%s", exc.code, exc)
        print_error(f"Binance API error: {exc}")
        return 1

    except BinanceNetworkError as exc:
        logger.error("Network error: %s", exc)
        print_error(f"Network error: {exc}")
        return 1

    except KeyboardInterrupt:
        print("\n  Aborted by user.\n")
        return 130


if __name__ == "__main__":
    sys.exit(main())
