"""
LongTail Scout — an autonomous market agent for Solana's long tail.

Built 11 Dec 2026 for the Long Tail hackathon (CoinGecko API x Superteam),
AI Agents track. Entry built entirely inside the 1-15 Dec build window.

What it does, every scan cycle:
  1. Pulls live market data from the CoinGecko API (free public API; an
     Analyst/Pro key is picked up from COINGECKO_API_KEY when present).
  2. Scans the Solana ecosystem: top movers, volume spikes, trending coins.
  3. Enriches each mover with on-chain Solana data via the public Solana
     JSON-RPC (token supply + largest holders = holder-concentration flag).
     No wallet, no signing, no spend.
  4. Writes a grounded "Why did it move?" memo for every sharp mover —
     every figure links back to the data it came from. Nothing invented.
  5. Checks a user watchlist and raises alerts when a rule fires.
  6. Publishes a live HTML dashboard and a Markdown brief.

Stdlib only. Python 3.10+. No dependencies, no keys required to run.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

FREE_BASE = "https://api.coingecko.com/api/v3"
PRO_BASE = "https://pro-api.coingecko.com/api/v3"

# Free-tier courtesy: keep well under the public rate limit.
REQUEST_PAUSE_S = 1.2


class CoinGeckoError(Exception):
    pass


class CoinGeckoClient:
    """Minimal CoinGecko API client.

    Uses the free public API by default. If COINGECKO_API_KEY is set (the
    complimentary Analyst key from the hackathon access form), it switches
    to the Pro base URL and unlocks Pro-only endpoints (onchain megafilter,
    top gainers/losers, ...).
    """

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.environ.get("COINGECKO_API_KEY", "")
        self.base = PRO_BASE if self.api_key else FREE_BASE

    def _get(self, path: str, params: dict | None = None) -> dict | list:
        url = self.base + path
        if params:
            qs = "&".join(f"{k}={v}" for k, v in params.items())
            url += "?" + qs
        req = urllib.request.Request(url, headers={
            "Accept": "application/json",
            "User-Agent": "LongTail-Scout/1.0 (hackathon entry)",
        })
        if self.api_key:
            req.add_header("x-cg-pro-api-key", self.api_key)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:300]
            raise CoinGeckoError(f"GET {path} -> HTTP {e.code}: {body}")
        except urllib.error.URLError as e:
            raise CoinGeckoError(f"GET {path} -> network error: {e}")
        finally:
            time.sleep(REQUEST_PAUSE_S)

    # -- market data (free) -------------------------------------------------
    def solana_markets(self, per_page: int = 250) -> list[dict]:
        """Top Solana-ecosystem coins by market cap, with 24h change."""
        return self._get("/coins/markets", {
            "vs_currency": "usd",
            "category": "solana-ecosystem",
            "order": "market_cap_desc",
            "per_page": per_page,
            "page": 1,
            "price_change_percentage": "24h,7d",
            "sparkline": "false",
        })

    def trending(self) -> list[dict]:
        return self._get("/search/trending").get("coins", [])

    def coin_detail(self, coin_id: str) -> dict:
        return self._get(f"/coins/{coin_id}", {
            "localization": "false",
            "tickers": "false",
            "market_data": "true",
            "community_data": "false",
            "developer_data": "false",
        })

    def market_chart(self, coin_id: str, days: int = 7) -> dict:
        return self._get(f"/coins/{coin_id}/market_chart", {
            "vs_currency": "usd",
            "days": days,
        })

    def global_data(self) -> dict:
        return self._get("/global").get("data", {})

    # -- Pro-only (needs Analyst key) ---------------------------------------
    def top_gainers_losers(self, duration: str = "24h") -> dict:
        return self._get("/coins/top_gainers_losers", {
            "vs_currency": "usd",
            "duration": duration,
        })

    def onchain_search_pools(self, query: str) -> dict:
        return self._get("/onchain/search/pools", {"query": query})
