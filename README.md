# 🔭 LongTail Scout

**An autonomous market agent for Solana's long tail — built for the [Long Tail hackathon](https://superteam.fun/earn/hackathon/long-tail) (CoinGecko API × Superteam), AI Agents track.**

LongTail Scout watches live CoinGecko market data, spots sharp movers across the Solana ecosystem, grounds each move in real on-chain facts from Solana, and writes a short "Why did it move?" memo for every one — with every figure traceable to its source. It also runs a configurable watchlist and raises alerts when your rules fire.

Built entirely inside the hackathon window (1–15 Dec 2026). No keys, no wallet, no spend required to run.

## What it does

Every scan cycle (~2 min):

1. **Scans** the top 250 Solana-ecosystem coins via the CoinGecko API (`/coins/markets?category=solana-ecosystem`).
2. **Detects** sharp movers (|24h change| ≥ 10%, configurable) and ranks top gainers / losers.
3. **Enriches** each mover on-chain via the public Solana JSON-RPC: total supply, mint-authority state, freeze-authority state — parsed straight from the SPL mint account. Live authorities become risk flags.
4. **Writes** a grounded "Why did it move?" memo per mover. The agent states only what the data shows; when no catalyst is in the data, it says so.
5. **Checks** a watchlist (`config.json`) and raises alerts on price / move rules.
6. **Publishes** a live HTML dashboard (`out/dashboard.html`), a Markdown brief (`out/brief.md`) and machine-readable state (`out/state.json`).

Example from a live scan (11 Dec 2026, 04:09 UTC): 12 sharp movers found, including WOO +55.05% (mint authority still live — flag raised) and Infinity Gaming −66.80% (freeze authority still live). See [`out/brief.md`](out/brief.md).

## How CoinGecko API is used

CoinGecko API data is the core of the product — every number on the dashboard comes from it:

| Endpoint | Use |
|---|---|
| `GET /coins/markets?category=solana-ecosystem` | Price, 24h/7d change, volume, market cap for the top 250 Solana coins |
| `GET /search/trending` | Trending coins section |
| `GET /coins/{id}` | Solana mint address for on-chain enrichment |
| `GET /global` | Total market cap, BTC dominance |
| `GET /coins/top_gainers_losers`, `GET /onchain/...` | Pro-only; used automatically when `COINGECKO_API_KEY` is set (complimentary Analyst key from the hackathon access form) |

Data: CoinGecko. Attribution is shown on the dashboard and in every brief.

## How Solana is used

Meaningful on-chain use, read-only, no wallet or signing:

- **Solana JSON-RPC** (`api.mainnet-beta.solana.com`): `getTokenSupply` + `getAccountInfo` per mover mint. The 82-byte SPL mint account is parsed to determine whether mint authority and freeze authority are still live — real risk signals for long-tail tokens.
- Every memo links to the token on Solscan.
- Note: `getTokenLargestAccounts` is rate-limited (429) on free public RPCs, so holder-concentration is best-effort only; mint/freeze authority state is the primary on-chain signal and works reliably.

## Quick start

```bash
# Python 3.10+, no dependencies (stdlib only)
git clone https://github.com/charry99/longtail-scout.git
cd longtail-scout
python3 run.py --once            # one scan; writes out/state.json, out/brief.md, out/dashboard.html
python3 run.py --serve --port 8000   # live dashboard at http://127.0.0.1:8000/dashboard.html, rescans every 15 min
```

Optional: with the complimentary Analyst key from the hackathon access form:

```bash
cp .env.example .env   # then paste your key, or:
export COINGECKO_API_KEY=your_key_here
python3 run.py --once
```

With a key, the client switches to the Pro base URL and unlocks Pro-only endpoints. Never commit a real key — `.env` is gitignored.

## Configuration

Edit `config.json`:

```json
{
  "move_threshold_pct": 10,
  "watchlist": [
    {"coin_id": "solana", "move_pct": 5},
    {"coin_id": "bonk", "move_pct": 15, "price_below": 0.00001}
  ]
}
```

Watchlist rules: `move_pct` (±24h move), `price_below`, `price_above`.

## Screenshots

![Dashboard — top movers](docs/screenshot-dashboard.png)
![Dashboard — memos](docs/screenshot-memos.png)

## Demo video

A 2-minute captioned walkthrough built from a real live scan (11 Dec 2026):
[`demo/demo-video.mp4`](demo/demo-video.mp4) — also to be uploaded to YouTube
for the submission link (upload needs the user's YouTube login).

## Project structure

```
run.py               CLI: --once / --serve
config.json          thresholds + watchlist
scout/
  coingecko.py       CoinGecko API client (free + optional Pro key)
  solana.py          Solana RPC client + SPL mint parser
  agent.py           scan → detect → enrich → memo → alert
  report.py          Markdown brief + HTML dashboard renderers
out/                 generated state.json / brief.md / dashboard.html
```

## What was built from 1 Dec onwards

This is a new project, built from scratch during the hackathon window (11 Dec 2026). No prior code.

## License

MIT
