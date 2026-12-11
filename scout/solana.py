"""
Solana on-chain enrichment via the public JSON-RPC endpoint.

No wallet, no signing, no spend: read-only calls only.
Used to ground each mover with real on-chain facts:
  - token supply (mint authority still live? supply vs max)
  - largest holders (concentration flag)
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

RPC_URL = "https://api.mainnet-beta.solana.com"


class SolanaError(Exception):
    pass


class SolanaClient:
    def __init__(self, rpc_url: str = RPC_URL):
        self.rpc_url = rpc_url
        self._seq = 0

    def _call(self, method: str, params: list) -> dict:
        self._seq += 1
        payload = json.dumps({
            "jsonrpc": "2.0", "id": self._seq,
            "method": method, "params": params,
        }).encode()
        req = urllib.request.Request(self.rpc_url, data=payload, headers={
            "Content-Type": "application/json",
            "User-Agent": "LongTail-Scout/1.0",
        })
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                out = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as e:
            raise SolanaError(f"{method} -> network error: {e}")
        if "error" in out:
            raise SolanaError(f"{method} -> {out['error']}")
        return out.get("result", {})

    def get_token_supply(self, mint: str) -> dict:
        """Returns {amount, decimals, uiAmount, ...} plus mint-authority state
        is not exposed here; supply + largest holders is what we use."""
        return self._call("getTokenSupply", [mint]).get("value", {})

    def get_largest_accounts(self, mint: str, limit: int = 5) -> list[dict]:
        res = self._call("getTokenLargestAccounts", [mint, {"commitment": "confirmed"}])
        return res.get("value", [])[:limit]

    def get_mint_state(self, mint: str) -> dict:
        """On-chain mint facts from getAccountInfo + getTokenSupply.

        Parses the 82-byte SPL mint account:
          bytes 0-3   mint-authority option (0 = renounced)
          bytes 46-49 freeze-authority option (0 = none)
        Returns {} when the mint has no on-chain data.
        """
        import base64
        import struct

        try:
            supply = self.get_token_supply(mint)
            total = float(supply.get("uiAmount") or 0)
            if total <= 0:
                return {}
            info = self._call("getAccountInfo", [mint, {"encoding": "base64"}])
            value = info.get("value") or {}
            data_b64 = (value.get("data") or [None])[0]
            if not data_b64:
                return {"total_supply": total, "decimals": supply.get("decimals")}
            raw = base64.b64decode(data_b64)
            if len(raw) < 82:
                return {"total_supply": total, "decimals": supply.get("decimals")}
            mint_auth_live = struct.unpack("<I", raw[0:4])[0] == 1
            freeze_auth_live = struct.unpack("<I", raw[46:50])[0] == 1
            return {
                "total_supply": total,
                "decimals": supply.get("decimals"),
                "mint_authority_live": mint_auth_live,
                "freeze_authority_live": freeze_auth_live,
                "token_program": value.get("owner"),
            }
        except (SolanaError, ValueError, struct.error):
            return {}

    def holder_concentration(self, mint: str) -> dict:
        """Best-effort top-5 holder share.

        NOTE: public RPCs rate-limit getTokenLargestAccounts (429), so this
        usually returns {} on free endpoints. Kept for use with a dedicated
        RPC; the agent's core on-chain signal is get_mint_state().
        """
        try:
            supply = self.get_token_supply(mint)
            total = float(supply.get("uiAmount") or 0)
            if total <= 0:
                return {}
            holders = self.get_largest_accounts(mint)
            top5 = sum(float(h.get("uiAmount") or 0) for h in holders)
            return {
                "total_supply": total,
                "decimals": supply.get("decimals"),
                "top5_share_pct": round(100 * top5 / total, 2),
                "top5_holders": [
                    {"address": h.get("address"), "ui_amount": h.get("uiAmount")}
                    for h in holders
                ],
            }
        except SolanaError:
            return {}
