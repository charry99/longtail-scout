"""Build demo/demo-video.mp4 from real screenshots + title/code cards.

Scripted walkthrough (silent, captioned), ~2 minutes, under the 3-min cap.
Every screenshot is from a real live scan on 11 Dec 2026.
"""
import os
from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRAMES = os.path.join(BASE, "demo", "frames")
os.makedirs(FRAMES, exist_ok=True)
W, H = 1280, 720

def font(size, bold=False, mono=False):
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if mono and bold else
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf" if mono else
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for p in paths:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def card(title, lines, accent="#0e7490", sub=None):
    img = Image.new("RGB", (W, H), "#0f172a")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 8], fill=accent)
    d.text((64, 150), title, font=font(54, bold=True), fill="#f8fafc")
    y = 250
    for ln in lines:
        d.text((64, y), ln, font=font(28), fill="#cbd5e1")
        y += 48
    if sub:
        d.text((64, H - 80), sub, font=font(22), fill="#64748b")
    return img

def shot(path, caption, crop=None):
    img = Image.open(path).convert("RGB")
    if crop:
        img = img.crop(crop)
    img = img.resize((W, H))
    d = ImageDraw.Draw(img)
    d.rectangle([0, H - 64, W, H], fill=(15, 23, 42))
    d.text((24, H - 52), caption, font=font(24, bold=True), fill="#f8fafc")
    return img

def terminal_card():
    img = Image.new("RGB", (W, H), "#111111")
    d = ImageDraw.Draw(img)
    d.text((40, 24), "longtail-scout  —  live scan, 11 Dec 2026", font=font(26, bold=True, mono=True), fill="#e5e7eb")
    out = [
        "$ python3 run.py --once",
        "[2026-12-11T04:09:27Z] scan done: 12 sharp movers,",
        "  0 alerts, 250 coins scanned",
        "  MEMO: Why did Infinity Gaming move -66.80% in 24h?",
        "  MEMO: Why did WOO move +55.05% in 24h?",
        "  MEMO: Why did Jelly-My-Jelly move +20.56% in 24h?",
        "  MEMO: Why did Super Inu move -18.31% in 24h?",
        "  MEMO: Why did USD.AI move -16.73% in 24h?",
        "  MEMO: Why did FIGHT move +14.96% in 24h?",
        "",
        "  -> out/brief.md  out/dashboard.html  out/state.json",
    ]
    y = 80
    for ln in out:
        col = "#4ade80" if ln.startswith("  MEMO") else "#e5e7eb" if ln.startswith("$") else "#a1a1aa"
        d.text((40, y), ln, font=font(24, mono=True), fill=col)
        y += 44
    d.text((40, H - 56), "One command. Stdlib only — no dependencies, no API key needed.",
           font=font(22), fill="#64748b")
    return img

frames = []
f = card("LongTail Scout",
         ["An autonomous market agent for Solana's long tail.",
          "Watches live CoinGecko data, spots sharp movers,",
          "grounds each move in real on-chain facts,",
          "and writes a sourced 'Why did it move?' memo."],
         sub="Long Tail hackathon (CoinGecko API x Superteam)  •  AI Agents track  •  Built 11 Dec 2026")
f.save(f"{FRAMES}/01-title.png"); frames.append(("01-title.png", 14))

f = terminal_card()
f.save(f"{FRAMES}/02-terminal.png"); frames.append(("02-terminal.png", 20))

f = shot(f"{BASE}/docs/screenshot-dashboard.png",
         "Live dashboard: top gainers & losers, 24h — real CoinGecko data")
f.save(f"{FRAMES}/03-dashboard.png"); frames.append(("03-dashboard.png", 22))

# memos shot: crop the memos region of the tall screenshot
f = shot(f"{BASE}/docs/screenshot-memos.png",
         "Every sharp mover gets a grounded memo — price, volume, on-chain mint state",
         crop=(0, 800, 1280, 1760))
f.save(f"{FRAMES}/04-memos.png"); frames.append(("04-memos.png", 24))

f = card("How it works",
         ["1. CoinGecko API: top 250 Solana-ecosystem coins,",
         "     trending, global market data.",
          "2. Solana RPC: mint authority + freeze authority",
          "     parsed from each mover's SPL mint account.",
          "3. Agent: detects |24h| >= 10% moves, writes memos,",
          "     checks your watchlist, publishes the dashboard."],
         sub="No wallet, no signing, no spend. Free public API works out of the box.")
f.save(f"{FRAMES}/05-how.png"); frames.append(("05-how.png", 20))

f = card("LongTail Scout",
         ["Try it:  python3 run.py --once",
          "Repo:  github.com/charry99/longtail-scout",
          "Demo data: real scan, 11 Dec 2026, 04:09 UTC."],
         sub="Data: CoinGecko  •  Built for the Long Tail hackathon, AI Agents track.")
f.save(f"{FRAMES}/06-close.png"); frames.append(("06-close.png", 12))

total = sum(d for _, d in frames)
print("segments:", len(frames), "total seconds:", total)
with open(f"{FRAMES}/list.txt", "w") as fh:
    for name, dur in frames:
        fh.write(f"file '{name}'\nduration {dur}\n")
print("wrote", len(frames), "frames")
