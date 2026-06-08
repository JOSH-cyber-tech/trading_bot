# Binance Futures Testnet – Trading Bot

A clean, production-grade Python CLI for placing orders on the
**Binance USDT-M Futures Testnet** (`https://testnet.binancefuture.com`).

---

## Project Structure

```
trading_bot/
├── main.py          # CLI entry point (argparse sub-commands)
├── client.py        # Binance Futures REST client (signing, HTTP, error handling)
├── config.py        # Credentials loader (env vars / .env file)
├── exceptions.py    # Custom exception hierarchy
├── log_config.py    # Rotating file + console logging setup
├── output.py        # Terminal output helpers
├── requirements.txt
├── logs/            # Created at runtime; trading_bot.log lives here
└── tests/
    └── test_client.py   # 16 unit tests (pytest)
```

---

## Quick Start

### 1 — Clone / copy the project

```bash
git clone <repo-url>
cd trading_bot
```

### 2 — Install dependencies

```bash
pip install -r requirements.txt
```

Python ≥ 3.10 is required. No third-party exchange SDK is used — only
`requests` and the optional `python-dotenv`.

### 3 — Get Testnet credentials

1. Go to <https://testnet.binancefuture.com> and log in (GitHub OAuth).
2. Navigate to **API Management** → **Generate API Key**.
3. Copy your **API Key** and **Secret Key**.

### 4 — Set credentials

**Recommended – environment variables:**

```bash
export BINANCE_API_KEY=o8LtNsHTMKVYGMWkPIc0hlb83s6tkHPNXJ3rWvPZrgZ75qifVSYN5vchaZ9W8hi3
export BINANCE_API_SECRET=VT1ESE3AbECxxQWSI3jPqJkrdnlKfC5EpwPTq1qiRG02xKrGhlM0boEOcpSA6vgF
```

**Alternative – `.env` file** in the project root:

```
BINANCE_API_KEY=o8LtNsHTMKVYGMWkPIc0hlb83s6tkHPNXJ3rWvPZrgZ75qifVSYN5vchaZ9W8hi3
BINANCE_API_SECRET=VT1ESE3AbECxxQWSI3jPqJkrdnlKfC5EpwPTq1qiRG02xKrGhlM0boEOcpSA6vgF
```

**Alternative – inline flags** (not recommended in production):

```bash
python main.py --api-key YOUR_KEY --api-secret YOUR_SECRET place-order ...
```

---

## Usage

All commands share two optional global flags:

| Flag | Description |
|------|-------------|
| `--api-key` | Override `$BINANCE_API_KEY` |
| `--api-secret` | Override `$BINANCE_API_SECRET` |
| `--verbose` / `-v` | Print DEBUG logs to the console too |

---

### place-order

```
python main.py place-order [OPTIONS]

Options:
  --symbol  / -s   SYMBOL   Trading pair (e.g. BTCUSDT)         [required]
  --side           BUY|SELL  Order direction                      [required]
  --type   / -t    MARKET|LIMIT  Order type                      [required]
  --quantity / -q  QTY       Contract quantity (positive float)  [required]
  --price  / -p    PRICE     Limit price (required for LIMIT)
  --tif            GTC|IOC|FOK  Time-in-force (default: GTC)
```

**Market BUY:**

```bash
python main.py place-order \
  --symbol BTCUSDT \
  --side BUY \
  --type MARKET \
  --quantity 0.01
```

**Limit SELL:**

```bash
python main.py place-order \
  --symbol ETHUSDT \
  --side SELL \
  --type LIMIT \
  --quantity 0.1 \
  --price 3200
```

**Sample output:**

```
────────────────────────────────────────────────────────
  ORDER REQUEST SUMMARY
────────────────────────────────────────────────────────
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Quantity   : 0.01
────────────────────────────────────────────────────────

────────────────────────────────────────────────────────
  ORDER RESPONSE
────────────────────────────────────────────────────────
  Order ID       : 3983274610
  Symbol         : BTCUSDT
  Side           : BUY
  Type           : MARKET
  Status         : FILLED
  Orig Qty       : 0.01
  Executed Qty   : 0.01
  Avg Price      : 105432.10
────────────────────────────────────────────────────────
  ✓  Order placed successfully!
```

---

### open-orders

```bash
# All open orders
python main.py open-orders

# Filtered by symbol
python main.py open-orders --symbol BTCUSDT
```

---

### account

```bash
python main.py account
```

---

## Logging

Every run appends to **`logs/trading_bot.log`** (rotating, max 5 MB × 3 files).

```
2025-06-08T14:23:01 | INFO     | trading_bot.client | BinanceFuturesClient initialised. base_url=https://testnet.binancefuture.com
2025-06-08T14:23:01 | INFO     | trading_bot.client | Placing order | symbol=BTCUSDT side=BUY type=MARKET qty=0.01 price=None
2025-06-08T14:23:02 | DEBUG    | trading_bot.client | → POST https://testnet.binancefuture.com/fapi/v1/order params={...}
2025-06-08T14:23:02 | DEBUG    | trading_bot.client | ← POST ... HTTP 200 body={...}
2025-06-08T14:23:02 | INFO     | trading_bot.client | Order placed successfully | orderId=3983274610 status=FILLED executedQty=0.01 avgPrice=105432.10
```

Console shows `INFO` and above by default.  
Add `--verbose` to also see `DEBUG` (raw request/response params).

---

## Running Tests

```bash
python -m pytest tests/ -v
```

The test suite covers:

- `OrderResult` data class construction
- Client credential validation
- HMAC-SHA256 signature correctness
- All client-side validation rules (bad side, bad type, zero qty, missing price …)
- HTTP 200 success path
- API error / auth error propagation
- Network timeout and connection error handling
- LIMIT orders with price

---

## Error Handling

| Situation | Exception | Exit code |
|-----------|-----------|-----------|
| Missing API key/secret | `EnvironmentError` | 1 |
| Invalid side / type / qty / price | `BinanceValidationError` | 1 |
| Invalid or expired credentials | `BinanceAuthError` | 1 |
| Binance API business error | `BinanceAPIError` | 1 |
| Timeout / unreachable host | `BinanceNetworkError` | 1 |
| Ctrl-C | `KeyboardInterrupt` | 130 |

All errors are logged at `ERROR` level and printed to the console with a
clear `✗ ERROR:` prefix.

---

## Design Decisions

| Decision | Rationale |
|----------|-----------|
| `requests` over `python-binance` | Zero heavy dependency, full control over signing and retry logic |
| Layered architecture (`client` / `config` / `output` / `cli`) | Each layer is testable in isolation; CLI logic never touches HTTP |
| `RotatingFileHandler` | Prevents unbounded log growth in long-running deployments |
| Custom exception hierarchy | Callers can catch at any granularity without importing `requests` |
| `argparse` sub-commands | Built-in, zero-dependency, familiar UX (`git`-style) |
| `python-dotenv` optional | Works without it; `.env` is just a convenience for local dev |
# trading_bot
