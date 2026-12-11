"""Render the scan state as a Markdown brief and a live HTML dashboard."""

from __future__ import annotations

import html
import json


def _usd(x):
    if x is None:
        return "n/a"
    if abs(x) >= 1e9:
        return f"${x/1e9:,.2f}B"
    if abs(x) >= 1e6:
        return f"${x/1e6:,.2f}M"
    return f"${x:,.2f}"


def render_markdown(state: dict) -> str:
    L = []
    L.append(f"# LongTail Scout — brief {state['generated_at']}")
    L.append("")
    L.append("Autonomous market agent for Solana's long tail. "
             "All figures from the CoinGecko API + Solana public RPC. "
             "Data: CoinGecko.")
    L.append("")
    L.append(f"- Solana-ecosystem coins scanned: **{state['scan']['solana_ecosystem_coins']}**")
    L.append(f"- Total crypto market cap: **{_usd(state['scan']['total_market_cap_usd'])}**")
    L.append(f"- BTC dominance: **{state['scan']['btc_dominance_pct']}%**")
    L.append("")
    L.append("## Top gainers (24h, Solana ecosystem)")
    for g in state["top_gainers_24h"]:
        L.append(f"- {g['name']} ({g['symbol'].upper()}): {g['change_24h_pct']:+.2f}% — "
                 f"{_usd(g['price_usd'])}, vol {_usd(g['volume_24h_usd'])}")
    L.append("")
    L.append("## Top losers (24h, Solana ecosystem)")
    for g in state["top_losers_24h"]:
        L.append(f"- {g['name']} ({g['symbol'].upper()}): {g['change_24h_pct']:+.2f}% — "
                 f"{_usd(g['price_usd'])}, vol {_usd(g['volume_24h_usd'])}")
    L.append("")
    L.append("## Sharp movers — why did it move?")
    if not state["memos"]:
        L.append(f"No Solana-ecosystem coin moved more than ±10% in 24h this scan.")
    for memo in state["memos"]:
        L.append(f"### {memo['title']}")
        L.append(memo["body"])
        L.append("Sources: " + ", ".join(memo["sources"]))
        L.append("")
    L.append("## Watchlist alerts")
    if not state["alerts"]:
        L.append("No watchlist rule fired this scan.")
    for a in state["alerts"]:
        L.append(f"- **{a['name']}**: {a['rule']} (price {_usd(a['price_usd'])}, "
                 f"24h {a['change_24h_pct']:+.2f}%)")
    return "\n".join(L) + "\n"


def _rows(coins, cls=""):
    out = []
    for c in coins:
        chg = c.get("change_24h_pct")
        colour = "#15803d" if (chg or 0) >= 0 else "#b91c1c"
        out.append(
            f"<tr><td>{html.escape(c['name'])} ({html.escape(c['symbol'].upper())})</td>"
            f"<td>{_usd(c.get('price_usd'))}</td>"
            f"<td style='color:{colour};font-weight:700'>{chg:+.2f}%</td>"
            f"<td>{_usd(c.get('volume_24h_usd'))}</td>"
            f"<td>{_usd(c.get('market_cap_usd'))}</td></tr>")
    return "\n".join(out)


def render_dashboard(state: dict) -> str:
    esc = html.escape
    memos = "".join(
        f"<article><h3>{esc(m['title'])}</h3><p>{esc(m['body'])}</p>"
        f"<p class='src'>Sources: " +
        " ".join(f"<a href='{esc(s)}'>{esc(s.split('/')[2])}</a>" for s in m["sources"]) +
        "</p></article>"
        for m in state["memos"]
    ) or "<p>No sharp movers (±10%) in this scan.</p>"
    alerts = "".join(
        f"<li><b>{esc(a['name'])}</b>: {esc(a['rule'])}</li>" for a in state["alerts"]
    ) or "<li>No watchlist rule fired.</li>"
    trending = "".join(
        f"<li>{esc(t['name'])} ({esc(t['symbol'].upper())}) — rank #{t.get('market_cap_rank') or 'n/a'}</li>"
        for t in state["trending"]
    )
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>LongTail Scout — Solana long-tail market agent</title>
<style>
body{{font-family:system-ui,sans-serif;max-width:900px;margin:0 auto;padding:24px;color:#111}}
h1{{font-size:26px}} h2{{border-bottom:2px solid #111;padding-bottom:4px}}
table{{border-collapse:collapse;width:100%}} td,th{{border:1px solid #ddd;padding:6px 8px;text-align:left}}
article{{background:#f7f7f7;border-left:4px solid #0e7490;padding:10px 14px;margin:10px 0}}
.src{{font-size:12px;color:#555}} .meta{{color:#555}} footer{{margin-top:32px;font-size:12px;color:#777}}
</style></head><body>
<h1>🔭 LongTail Scout</h1>
<p class="meta">Autonomous market agent for Solana's long tail · scan {esc(state['generated_at'])} ·
{state['scan']['solana_ecosystem_coins']} Solana-ecosystem coins scanned ·
total market cap {_usd(state['scan']['total_market_cap_usd'])} · BTC dominance {state['scan']['btc_dominance_pct']}%</p>
<h2>Top gainers — 24h</h2>
<table><tr><th>Coin</th><th>Price</th><th>24h</th><th>Volume</th><th>Market cap</th></tr>
{_rows(state['top_gainers_24h'])}</table>
<h2>Top losers — 24h</h2>
<table><tr><th>Coin</th><th>Price</th><th>24h</th><th>Volume</th><th>Market cap</th></tr>
{_rows(state['top_losers_24h'])}</table>
<h2>Why did it move?</h2>
{memos}
<h2>Watchlist alerts</h2>
<ul>{alerts}</ul>
<h2>Trending now (CoinGecko)</h2>
<ol>{trending}</ol>
<footer>Data: CoinGecko API (api.coingecko.com) + Solana public JSON-RPC.
LongTail Scout — Long Tail hackathon entry, AI Agents track. Built 11 Dec 2026.</footer>
</body></html>"""
