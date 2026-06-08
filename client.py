"""
Binance Futures Testnet API Client
-----------------------------------
Low-level client responsible for:
  - HMAC-SHA256 request signing
  - REST call execution (GET / POST)
  - Structured logging of every request and response
  - Raising typed exceptions on API / network errors
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import time
import urllib.parse
from dataclasses import dataclass
from typing import Any

import requests

from exceptions import (
    BinanceAPIError,
    BinanceAuthError,
    BinanceNetworkError,
    BinanceValidationError,
)

# ---------------------------------------------------------------------------
# Module-level logger – callers see "trading_bot.client"
# ---------------------------------------------------------------------------
logger = logging.getLogger("trading_bot.client")

TESTNET_BASE_URL = "https://testnet.binancefuture.com"


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------
@dataclass
class OrderResult:
    """Normalised view of a Binance order response."""

    order_id: int
    symbol: str
    side: str
    order_type: str
    orig_qty: str
    executed_qty: str
    status: str
    avg_price: str
    price: str
    time_in_force: str
    raw: dict[str, Any]

    @classmethod
    def from_response(cls, data: dict[str, Any]) -> "OrderResult":
        return cls(
            order_id=data["orderId"],
            symbol=data["symbol"],
            side=data["side"],
            order_type=data["type"],
            orig_qty=data.get("origQty", "0"),
            executed_qty=data.get("executedQty", "0"),
            status=data["status"],
            avg_price=data.get("avgPrice", "0"),
            price=data.get("price", "0"),
            time_in_force=data.get("timeInForce", "N/A"),
            raw=data,
        )


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------
class BinanceFuturesClient:
    """
    Thin wrapper around the Binance USDT-M Futures REST API.

    Parameters
    ----------
    api_key:    Testnet API key
    api_secret: Testnet API secret
    base_url:   Override for non-testnet environments (optional)
    timeout:    HTTP timeout in seconds
    recv_window:Milliseconds the request is valid for (Binance default 5000)
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = TESTNET_BASE_URL,
        timeout: int = 10,
        recv_window: int = 5_000,
    ) -> None:
        if not api_key or not api_secret:
            raise BinanceAuthError("API key and secret must not be empty.")

        self._api_key = api_key
        self._api_secret = api_secret
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._recv_window = recv_window

        self._session = requests.Session()
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self._api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )
        logger.info("BinanceFuturesClient initialised. base_url=%s", self._base_url)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get_exchange_info(self) -> dict[str, Any]:
        """Return exchange metadata (no signature required)."""
        return self._get("/fapi/v1/exchangeInfo", signed=False)

    def get_account(self) -> dict[str, Any]:
        """Return account balances and positions."""
        return self._get("/fapi/v2/account", signed=True)

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: float | None = None,
        time_in_force: str = "GTC",
    ) -> OrderResult:
        """
        Place a MARKET or LIMIT order on USDT-M Futures testnet.

        Parameters
        ----------
        symbol       : e.g. "BTCUSDT"
        side         : "BUY" or "SELL"
        order_type   : "MARKET" or "LIMIT"
        quantity     : Contract quantity (positive float)
        price        : Required for LIMIT orders
        time_in_force: GTC / IOC / FOK (only relevant for LIMIT)

        Returns
        -------
        OrderResult dataclass
        """
        # ---- client-side validation ----
        symbol = symbol.upper().strip()
        side = side.upper().strip()
        order_type = order_type.upper().strip()

        if side not in ("BUY", "SELL"):
            raise BinanceValidationError(f"Invalid side '{side}'. Must be BUY or SELL.")
        if order_type not in ("MARKET", "LIMIT"):
            raise BinanceValidationError(
                f"Invalid order_type '{order_type}'. Must be MARKET or LIMIT."
            )
        if quantity <= 0:
            raise BinanceValidationError(f"Quantity must be positive, got {quantity}.")
        if order_type == "LIMIT" and price is None:
            raise BinanceValidationError("Price is required for LIMIT orders.")
        if price is not None and price <= 0:
            raise BinanceValidationError(f"Price must be positive, got {price}.")

        params: dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
        }
        if order_type == "LIMIT":
            params["price"] = price
            params["timeInForce"] = time_in_force

        logger.info(
            "Placing order | symbol=%s side=%s type=%s qty=%s price=%s",
            symbol,
            side,
            order_type,
            quantity,
            price,
        )

        raw = self._post("/fapi/v1/order", params=params, signed=True)
        result = OrderResult.from_response(raw)
        logger.info(
            "Order placed successfully | orderId=%s status=%s executedQty=%s avgPrice=%s",
            result.order_id,
            result.status,
            result.executed_qty,
            result.avg_price,
        )
        return result

    def cancel_order(self, symbol: str, order_id: int) -> dict[str, Any]:
        """Cancel an open order by ID."""
        params = {"symbol": symbol.upper(), "orderId": order_id}
        return self._delete("/fapi/v1/order", params=params, signed=True)

    def get_open_orders(self, symbol: str | None = None) -> list[dict[str, Any]]:
        """Return all open orders, optionally filtered by symbol."""
        params: dict[str, Any] = {}
        if symbol:
            params["symbol"] = symbol.upper()
        return self._get("/fapi/v1/openOrders", params=params, signed=True)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _sign(self, params: dict[str, Any]) -> dict[str, Any]:
        """Append timestamp + recvWindow, then add HMAC-SHA256 signature."""
        params["timestamp"] = int(time.time() * 1000)
        params["recvWindow"] = self._recv_window

        query_string = urllib.parse.urlencode(params)
        signature = hmac.new(
            self._api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    def _get(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        signed: bool = False,
    ) -> Any:
        return self._request("GET", path, params=params or {}, signed=signed)

    def _post(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        signed: bool = False,
    ) -> Any:
        return self._request("POST", path, params=params or {}, signed=signed)

    def _delete(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        signed: bool = False,
    ) -> Any:
        return self._request("DELETE", path, params=params or {}, signed=signed)

    def _request(
        self,
        method: str,
        path: str,
        params: dict[str, Any],
        signed: bool,
    ) -> Any:
        if signed:
            params = self._sign(params)

        url = f"{self._base_url}{path}"
        logger.debug("→ %s %s params=%s", method, url, params)

        try:
            if method == "GET":
                response = self._session.get(url, params=params, timeout=self._timeout)
            elif method == "POST":
                response = self._session.post(url, data=params, timeout=self._timeout)
            elif method == "DELETE":
                response = self._session.delete(
                    url, params=params, timeout=self._timeout
                )
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
        except requests.exceptions.Timeout as exc:
            logger.error("Request timed out: %s %s", method, url)
            raise BinanceNetworkError(f"Request timed out after {self._timeout}s.") from exc
        except requests.exceptions.ConnectionError as exc:
            logger.error("Connection error: %s %s — %s", method, url, exc)
            raise BinanceNetworkError(f"Could not connect to {self._base_url}.") from exc
        except requests.exceptions.RequestException as exc:
            logger.error("Unexpected network error: %s", exc)
            raise BinanceNetworkError(str(exc)) from exc

        logger.debug(
            "← %s %s HTTP %s body=%s",
            method,
            url,
            response.status_code,
            response.text[:500],
        )

        return self._handle_response(response)

    @staticmethod
    def _handle_response(response: requests.Response) -> Any:
        """Raise typed errors for non-2xx responses."""
        try:
            data = response.json()
        except ValueError:
            response.raise_for_status()
            return response.text

        if response.status_code == 200:
            return data

        code = data.get("code", response.status_code)
        msg = data.get("msg", response.text)

        logger.error("Binance API error | HTTP %s code=%s msg=%s", response.status_code, code, msg)

        if response.status_code in (401, 403) or code in (-2014, -2015):
            raise BinanceAuthError(f"[{code}] {msg}")

        raise BinanceAPIError(f"[{code}] {msg}", code=code, http_status=response.status_code)
