"""CLI entry point for LongTail Scout.

Usage:
  python3 run.py --once                 # one scan, write state.json + brief.md + dashboard.html
  python3 run.py --serve --port 8000    # scan every N minutes, serve the live dashboard
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from scout.agent import ScoutAgent
from scout.report import render_dashboard, render_markdown

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "out")
os.makedirs(OUT, exist_ok=True)


def load_config() -> dict:
    path = os.path.join(BASE, "config.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return {}


def do_scan(agent: ScoutAgent) -> dict:
    state = agent.scan()
    with open(os.path.join(OUT, "state.json"), "w") as f:
        json.dump(state, f, indent=2)
    with open(os.path.join(OUT, "brief.md"), "w") as f:
        f.write(render_markdown(state))
    with open(os.path.join(OUT, "dashboard.html"), "w") as f:
        f.write(render_dashboard(state))
    print(f"[{state['generated_at']}] scan done: "
          f"{len(state['movers'])} sharp movers, {len(state['alerts'])} alerts, "
          f"{state['scan']['solana_ecosystem_coins']} coins scanned")
    for m in state["memos"]:
        print("  MEMO:", m["title"])
    for a in state["alerts"]:
        print("  ALERT:", a["name"], "-", a["rule"])
    return state


def main():
    ap = argparse.ArgumentParser(description="LongTail Scout — Solana long-tail market agent")
    ap.add_argument("--once", action="store_true", help="run one scan and exit")
    ap.add_argument("--serve", action="store_true", help="serve dashboard + rescan on a loop")
    ap.add_argument("--interval", type=int, default=15, help="minutes between scans (serve mode)")
    ap.add_argument("--port", type=int, default=8000, help="dashboard port (serve mode)")
    args = ap.parse_args()

    agent = ScoutAgent(config=load_config())
    if args.once or not args.serve:
        do_scan(agent)
        return

    def loop():
        while True:
            try:
                do_scan(agent)
            except Exception as e:
                print("scan failed:", e)
            time.sleep(args.interval * 60)

    threading.Thread(target=loop, daemon=True).start()
    os.chdir(OUT)
    httpd = ThreadingHTTPServer(("127.0.0.1", args.port), SimpleHTTPRequestHandler)
    print(f"Dashboard: http://127.0.0.1:{args.port}/dashboard.html (rescans every {args.interval}m)")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
