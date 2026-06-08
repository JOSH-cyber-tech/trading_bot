"""
Custom exceptions for the Binance Futures trading bot.
"""


class TradingBotError(Exception):
    """Base class for all trading bot errors."""


class BinanceAPIError(TradingBotError):
    """Raised when the Binance API returns a non-OK response."""

    def __init__(self, message: str, code: int = 0, http_status: int = 0) -> None:
        super().__init__(message)
        self.code = code
        self.http_status = http_status


class BinanceAuthError(TradingBotError):
    """Raised when API key / secret are invalid or missing."""


class BinanceNetworkError(TradingBotError):
    """Raised on connection timeouts and other network-level failures."""


class BinanceValidationError(TradingBotError):
    """Raised on client-side input validation failures."""
