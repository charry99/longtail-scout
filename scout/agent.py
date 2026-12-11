"""
The agent: scan -> detect -> enrich -> memo -> alert.

Every claim in a memo is traceable to a fetched data point. The agent never
invents a cause: when the data shows a move but no on-chain or volume
signal explains it, the memo says so plainly.
"""

from __future__ import annotations

import datetime as dt
import json

from .coingecko import CoinGeckoClient
from .solana import SolanaClient

MOVE_THRESHOLD_PCT = 10.0      # |24h change| that counts as a "sharp move"
VOLUME_SPIKE_MULT = 3.0        # 24h volume vs 7d-average daily volume proxy
CONCENTRATION_FLAG_PCT = 50.0  # top-5 holders above this = concentration flag


def _now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _fmt_usd(x) -> str:
    if x is None:
        return "n/a"
    if abs(x) >= 1_000_000_000:
        return f"${x / 1e9:,.2f}B"
    if abs(x) >= 1_000_000:
        return f"${x / 1e6:,.2f}M"
    if abs(x) >= 1_000:
        return f"${x:,.2f}"
    return f"${x:,.4f}"


class ScoutAgent:
    def __init__(self, cg: CoinGeckoClient | None = None,
                 sol: SolanaClient | None = None, config: dict | None = None):
        self.cg = cg or CoinGeckoClient()
        self.sol = sol or SolanaClient()
        self.config = config or {}
        self.move_threshold = float(self.config.get("move_threshold_pct", MOVE_THRESHOLD_PCT))
        self.watchlist = self.config.get("watchlist", [])

    # -- scan ----------------------------------------------------------------
    def scan(self) -> dict:
        """One full scan cycle. Returns the complete state dict."""
        started = _now_iso()
        markets = self.cg.solana_markets(per_page=250)
        trending = self.cg.trending()
        global_data = self.cg.global_data()

        movers = self._detect_movers(markets)
        enriched = [self._enrich(m) for m in movers]
        memos = [self._memo(m) for m in enriched]
        alerts = self._check_watchlist(markets)

        return {
            "generated_at": started,
            "scan": {
                "solana_ecosystem_coins": len(markets),
                "total_market_cap_usd": global_data.get("total_market_cap", {}).get("usd"),
                "btc_dominance_pct": global_data.get("market_cap_percentage", {}).get("btc"),
            },
            "trending": [
                {"name": t["item"]["name"], "symbol": t["item"]["symbol"],
                 "market_cap_rank": t["item"].get("market_cap_rank"),
                 "price_btc": t["item"]["data"].get("price_btc")}
                for t in trending[:10]
            ],
            "top_gainers_24h": self._rank(markets, "price_change_percentage_24h", reverse=True)[:5],
            "top_losers_24h": self._rank(markets, "price_change_percentage_24h", reverse=False)[:5],
            "movers": enriched,
            "memos": memos,
            "alerts": alerts,
        }

    def _rank(self, markets, key, reverse=True):
        rows = [m for m in markets if m.get(key) is not None]
        rows.sort(key=lambda m: m[key], reverse=reverse)
        return [{"id": m["id"], "name": m["name"], "symbol": m["symbol"],
                 "price_usd": m.get("current_price"),
                 "change_24h_pct": round(m[key], 2),
                 "volume_24h_usd": m.get("total_volume"),
                 "market_cap_usd": m.get("market_cap")} for m in rows]

    def _detect_movers(self, markets: list[dict]) -> list[dict]:
        movers = []
        for m in markets:
            chg = m.get("price_change_percentage_24h")
            if chg is None or abs(chg) < self.move_threshold:
                continue
            movers.append({
                "id": m["id"], "name": m["name"], "symbol": m["symbol"],
                "price_usd": m.get("current_price"),
                "change_24h_pct": round(chg, 2),
                "change_7d_pct": (round(m["price_change_percentage_7d_in_currency"], 2)
                                  if m.get("price_change_percentage_7d_in_currency") is not None else None),
                "volume_24h_usd": m.get("total_volume"),
                "market_cap_usd": m.get("market_cap"),
                "market_cap_rank": m.get("market_cap_rank"),
                "ath_change_pct": m.get("ath_change_percentage"),
                "direction": "up" if chg > 0 else "down",
            })
        movers.sort(key=lambda m: abs(m["change_24h_pct"]), reverse=True)
        return movers

    def _enrich(self, mover: dict) -> dict:
        """Add Solana on-chain facts: mint address + holder concentration."""
        mint = None
        try:
            detail = self.cg.coin_detail(mover["id"])
            mint = (detail.get("platforms") or {}).get("solana")
            if mint:
                mover["solana_mint"] = mint
                state = self.sol.get_mint_state(mint)
                if state:
                    mover["onchain"] = state
                    mover["risk_flags"] = []
                    if state.get("mint_authority_live"):
                        mover["risk_flags"].append("mint authority still live (supply can increase)")
                    if state.get("freeze_authority_live"):
                        mover["risk_flags"].append("freeze authority still live (holders can be frozen)")
        except Exception as e:  # enrichment is best-effort; scan must not die
            mover["enrich_error"] = str(e)[:200]
        return mover

    def _memo(self, mover: dict) -> dict:
        """Grounded 'Why did it move?' memo. Only states what the data shows."""
        lines = []
        lines.append(
            f"{mover['name']} ({mover['symbol'].upper()}) moved "
            f"{mover['change_24h_pct']:+.2f}% in 24h to {_fmt_usd(mover['price_usd'])} "
            f"(market cap {_fmt_usd(mover['market_cap_usd'])}, rank "
            f"#{mover['market_cap_rank'] or 'n/a'})."
        )
        if mover.get("change_7d_pct") is not None:
            lines.append(
                f"7-day change is {mover['change_7d_pct']:+.2f}%, so this 24h move "
                f"{'extends' if (mover['change_7d_pct'] > 0) == (mover['change_24h_pct'] > 0) else 'reverses'} "
                f"the weekly trend."
            )
        if mover.get("volume_24h_usd"):
            lines.append(f"24h trading volume: {_fmt_usd(mover['volume_24h_usd'])}.")
        on = mover.get("onchain")
        if on:
            lines.append(
                f"On-chain (Solana): total supply {on['total_supply']:,.0f}; "
                f"mint authority {'still live' if on.get('mint_authority_live') else 'renounced'}; "
                f"freeze authority {'still live' if on.get('freeze_authority_live') else 'none'}."
            )
            for flag in mover.get("risk_flags", []):
                lines.append(f"Flag: {flag}.")
        else:
            lines.append(
                "No Solana on-chain mint data was available for this token "
                "in this scan (no mint address on CoinGecko, or RPC lookup failed)."
            )
        lines.append(
            "No news or social catalyst was checked in this scan — the move is "
            "reported from price, volume and on-chain data only."
        )
        return {
            "coin_id": mover["id"],
            "title": f"Why did {mover['name']} move {mover['change_24h_pct']:+.2f}% in 24h?",
            "body": " ".join(lines),
            "sources": [
                f"https://www.coingecko.com/en/coins/{mover['id']}",
                "https://api.coingecko.com/api/v3/coins/markets?category=solana-ecosystem",
            ] + ([f"https://solscan.io/token/{mover['solana_mint']}"]
                 if mover.get("solana_mint") else []),
        }

    def _check_watchlist(self, markets: list[dict]) -> list[dict]:
        alerts = []
        by_id = {m["id"]: m for m in markets}
        for rule in self.watchlist:
            coin = by_id.get(rule.get("coin_id", ""))
            if not coin:
                continue
            chg = coin.get("price_change_percentage_24h") or 0
            price = coin.get("current_price") or 0
            fired = []
            if rule.get("move_pct") is not None and abs(chg) >= rule["move_pct"]:
                fired.append(f"24h move {chg:+.2f}% crossed ±{rule['move_pct']}%")
            if rule.get("price_below") is not None and price <= rule["price_below"]:
                fired.append(f"price ${price:,.4f} fell to/below ${rule['price_below']}")
            if rule.get("price_above") is not None and price >= rule["price_above"]:
                fired.append(f"price ${price:,.4f} rose to/above ${rule['price_above']}")
            for f in fired:
                alerts.append({
                    "coin_id": coin["id"], "name": coin["name"],
                    "rule": f, "price_usd": price, "change_24h_pct": round(chg, 2),
                    "at": _now_iso(),
                })
        return alerts
