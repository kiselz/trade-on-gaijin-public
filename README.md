# Trade on Gaijin

Automated trading bot for Gaijin Market (War Thunder items).

## Modules

- **`src/auto_trader.py`** — trade logic: finds profitable items, manages buy/sell orders, refreshes prices
- **`src/trade_gaijin.py`** — wraps all Gaijin Market API calls (search, orders, balance, assets)

## Setup

1. Install Python 3.10+
2. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
3. Copy `config.example.yaml` to `config.yaml` and fill in your JWT token:
   ```
   cp config.example.yaml config.yaml
   ```
   (Open DevTools on market.gaijin.net → find the `token` in any API request body)

## Usage

```
python main.py <mode>
```

| Mode | Description |
|------|-------------|
| `1` | Auto-trade — scans market and trades profitable items automatically |
| `2` | Auto-trade specific items listed in `items_to_trade.json` |
| `3` | Cancel all buy orders, sell every owned item at lowest ask, then keep relisting |
| `4` | Scrape all item names from the market into `item_names.json` (for readable output) |

### Additional files

- `items_to_trade.json` — list of item hash names for mode 2
- `item_names.json` — maps hash names to display names (used automatically if present)
- `sale_stats.json` — saved after mode 1/2 with profit data per item

## Account worth

```
python get_current_balance.py
```

Calculates total account value (cents): wallet balance + money in buy orders + money in sell orders (after fees) + inventory items priced at current lowest ask - 1¢.
