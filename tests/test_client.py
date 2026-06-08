"""
Unit tests for the trading bot.

Run with:  python -m pytest tests/ -v
"""

from __future__ import annotations

import hashlib
import hmac
import sys
import time
import urllib.parse
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, "..")

from client import BinanceFuturesClient, OrderResult
from exceptions import (
    BinanceAPIError,
    BinanceAuthError,
    BinanceNetworkError,
    BinanceValidationError,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

FAKE_KEY = "testkey123"
FAKE_SECRET = "testsecret456"


@pytest.fixture
def client() -> BinanceFuturesClient:
    return BinanceFuturesClient(api_key=FAKE_KEY, api_secret=FAKE_SECRET)


SAMPLE_ORDER_RESPONSE = {
    "orderId": 999888777,
    "symbol": "BTCUSDT",
    "side": "BUY",
    "type": "MARKET",
    "origQty": "0.01",
    "executedQty": "0.01",
    "status": "FILLED",
    "avgPrice": "42000.00",
    "price": "0",
    "timeInForce": "GTC",
}


# ---------------------------------------------------------------------------
# OrderResult
# ---------------------------------------------------------------------------

class TestOrderResult:
    def test_from_response(self) -> None:
        r = OrderResult.from_response(SAMPLE_ORDER_RESPONSE)
        assert r.order_id == 999888777
        assert r.symbol == "BTCUSDT"
        assert r.side == "BUY"
        assert r.status == "FILLED"
        assert r.avg_price == "42000.00"
        assert r.raw == SAMPLE_ORDER_RESPONSE


# ---------------------------------------------------------------------------
# BinanceFuturesClient – init
# ---------------------------------------------------------------------------

class TestClientInit:
    def test_raises_on_empty_key(self) -> None:
        with pytest.raises(BinanceAuthError):
            BinanceFuturesClient(api_key="", api_secret=FAKE_SECRET)

    def test_raises_on_empty_secret(self) -> None:
        with pytest.raises(BinanceAuthError):
            BinanceFuturesClient(api_key=FAKE_KEY, api_secret="")


# ---------------------------------------------------------------------------
# Signing
# ---------------------------------------------------------------------------

class TestSigning:
    def test_signature_correctness(self, client: BinanceFuturesClient) -> None:
        params = {"symbol": "BTCUSDT", "side": "BUY"}
        signed = client._sign(params.copy())

        assert "timestamp" in signed
        assert "recvWindow" in signed
        assert "signature" in signed

        # Reproduce the expected signature
        qs = urllib.parse.urlencode(
            {k: v for k, v in signed.items() if k != "signature"}
        )
        expected_sig = hmac.new(
            FAKE_SECRET.encode(), qs.encode(), hashlib.sha256
        ).hexdigest()
        assert signed["signature"] == expected_sig


# ---------------------------------------------------------------------------
# Client-side validation in place_order
# ---------------------------------------------------------------------------

class TestPlaceOrderValidation:
    def test_invalid_side(self, client: BinanceFuturesClient) -> None:
        with pytest.raises(BinanceValidationError, match="side"):
            client.place_order("BTCUSDT", "LONG", "MARKET", 0.01)

    def test_invalid_type(self, client: BinanceFuturesClient) -> None:
        with pytest.raises(BinanceValidationError, match="order_type"):
            client.place_order("BTCUSDT", "BUY", "STOP", 0.01)

    def test_zero_quantity(self, client: BinanceFuturesClient) -> None:
        with pytest.raises(BinanceValidationError, match="Quantity"):
            client.place_order("BTCUSDT", "BUY", "MARKET", 0)

    def test_negative_quantity(self, client: BinanceFuturesClient) -> None:
        with pytest.raises(BinanceValidationError, match="Quantity"):
            client.place_order("BTCUSDT", "BUY", "MARKET", -1)

    def test_limit_without_price(self, client: BinanceFuturesClient) -> None:
        with pytest.raises(BinanceValidationError, match="Price is required"):
            client.place_order("BTCUSDT", "BUY", "LIMIT", 0.01)

    def test_zero_price(self, client: BinanceFuturesClient) -> None:
        with pytest.raises(BinanceValidationError, match="Price must be positive"):
            client.place_order("BTCUSDT", "BUY", "LIMIT", 0.01, price=0)


# ---------------------------------------------------------------------------
# HTTP-level error handling (mocked)
# ---------------------------------------------------------------------------

class TestResponseHandling:
    def _make_response(self, status_code: int, json_data: dict) -> MagicMock:
        mock = MagicMock()
        mock.status_code = status_code
        mock.json.return_value = json_data
        mock.text = str(json_data)
        return mock

    def test_successful_order(self, client: BinanceFuturesClient) -> None:
        mock_resp = self._make_response(200, SAMPLE_ORDER_RESPONSE)
        with patch.object(client._session, "post", return_value=mock_resp):
            result = client.place_order("BTCUSDT", "BUY", "MARKET", 0.01)
        assert result.order_id == 999888777
        assert result.status == "FILLED"

    def test_api_error_raises(self, client: BinanceFuturesClient) -> None:
        mock_resp = self._make_response(400, {"code": -1102, "msg": "Bad qty"})
        with patch.object(client._session, "post", return_value=mock_resp):
            with pytest.raises(BinanceAPIError, match="-1102"):
                client.place_order("BTCUSDT", "BUY", "MARKET", 0.01)

    def test_auth_error_raises(self, client: BinanceFuturesClient) -> None:
        mock_resp = self._make_response(401, {"code": -2014, "msg": "API-key format invalid"})
        with patch.object(client._session, "post", return_value=mock_resp):
            with pytest.raises(BinanceAuthError):
                client.place_order("BTCUSDT", "BUY", "MARKET", 0.01)

    def test_network_timeout(self, client: BinanceFuturesClient) -> None:
        import requests as req_lib
        with patch.object(
            client._session, "post", side_effect=req_lib.exceptions.Timeout
        ):
            with pytest.raises(BinanceNetworkError, match="timed out"):
                client.place_order("BTCUSDT", "BUY", "MARKET", 0.01)

    def test_connection_error(self, client: BinanceFuturesClient) -> None:
        import requests as req_lib
        with patch.object(
            client._session,
            "post",
            side_effect=req_lib.exceptions.ConnectionError("unreachable"),
        ):
            with pytest.raises(BinanceNetworkError, match="connect"):
                client.place_order("BTCUSDT", "BUY", "MARKET", 0.01)

    def test_limit_order_with_price(self, client: BinanceFuturesClient) -> None:
        limit_response = {**SAMPLE_ORDER_RESPONSE, "type": "LIMIT", "price": "42000", "status": "NEW"}
        mock_resp = self._make_response(200, limit_response)
        with patch.object(client._session, "post", return_value=mock_resp):
            result = client.place_order("BTCUSDT", "BUY", "LIMIT", 0.01, price=42000.0)
        assert result.order_type == "LIMIT"
        assert result.status == "NEW"
