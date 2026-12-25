#!/usr/bin/env python3
"""Week 5 Track A Addendum: Live Dual-RPC EIP-6093 Revert Leak & ERC-7984 Encrypted Pointer Probe.

Independently verifies across Ethereum Mainnet (PublicNode + MEVBlocker anchored at a shared block)
and Rayls Public Chain (Chain 72957):
1. Live Ethereum Mainnet ERC-7984 confidential tokens (cUSDT, cUSDC): confirms ERC-165
   interface 0x4958f2a4, opaque bytes32 confidentialBalanceOf handles, and absent plaintext balanceOf().
2. Live EIP-6093 (ERC20InsufficientBalance, selector 0xe450d38c) failed-trade revert balance leakage
   on Ethereum Mainnet institutional tokens (RLUSD, BUIDL, USDY) and Rayls Public Chain NF01.

Supports --recheck to re-verify archived evidence/indirect_leaks_and_erc7984.json offline.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import socket
import time
import urllib.error
import urllib.request
from decimal import Decimal, getcontext
from pathlib import Path

_orig_getaddrinfo = socket.getaddrinfo


def _ipv4_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    try:
        return _orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)
    except socket.gaierror:
        return _orig_getaddrinfo(host, port, family, type, proto, flags)


socket.getaddrinfo = _ipv4_getaddrinfo
getcontext().prec = 50

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "evidence" / "indirect_leaks_and_erc7984.json"

ETH_RPCS = [
    ("publicnode", "https://ethereum-rpc.publicnode.com"),
    ("mevblocker", "https://rpc.mevblocker.io"),
]
RAYLS_MAINNET_RPC = "https://mainnet-rpc.rayls.com"

ERC7984_CONTRACTS = {
    "cUSDT": "0xAe0207C757Aa2B4019Ad96edD0092ddc63EF0c50",
    "cUSDC": "0xe978F22157048E5DB8E5d07971376e86671672B2",
}
ETH_PUBLIC_ERC20 = {
    "RLUSD": "0x8292Bb45bf1Ee4d140127049757C2E0fF06317eD",
    "BUIDL": "0x7712c34205737192402172409a8F7ccef8aA2AEc",
    "USDY": "0x96F6eF951840721AdBF46Ac996b59E0235CB985C",
}
RAYLS_NF01 = "0x36f480c489F4cF6AAcF91C7605504a840060e376"
RAYLS_NF01_HOLDER = "0x9B178652F3fC443B0036F35A39B2D3975c3A9e10"

SEL_SYMBOL = "0x95d89b41"
SEL_DECIMALS = "0x313ce567"
SEL_BALANCE_OF = "0x70a08231"
SEL_TRANSFER = "0xa9059cbb"
SEL_SUPPORTS_INTERFACE = "0x01ffc9a7"
SEL_CONFIDENTIAL_BALANCE_OF = "0x344ff101"  # cast sig "confidentialBalanceOf(address)"
ERC7984_INTERFACE_ID = "4958f2a4"
EIP6093_INSUFFICIENT_BALANCE_SEL = "0xe450d38c"  # cast sig "ERC20InsufficientBalance(address,uint256,uint256)"
TRANSFER_TOPIC0 = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
DEAD_ADDR = "0x000000000000000000000000000000000000dEaD"
HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "User-Agent": "Rayls-Week5-Verification/1.0",
}


def rpc_call(url: str, method: str, params: list, timeout: int = 18) -> dict:
    payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    for attempt in range(4):
        try:
            time.sleep(0.25)
            req = urllib.request.Request(url, data=payload, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 429, 502, 503) and attempt < 3:
                time.sleep(1.8 * (attempt + 1))
                continue
            raise
        except (TimeoutError, urllib.error.URLError, socket.timeout):
            if attempt < 3:
                time.sleep(1.2 * (attempt + 1))
                continue
            raise
    raise RuntimeError(f"RPC call failed after retries: {url} {method}")


def pad_addr(addr: str) -> str:
    return addr.lower().replace("0x", "").rjust(64, "0")


def pad_u256(val: int) -> str:
    return f"{val:064x}"


def decode_abi_string(hex_data: str) -> str:
    raw = bytes.fromhex(hex_data.replace("0x", ""))
    if len(raw) >= 64:
        offset = int.from_bytes(raw[0:32], "big")
        if offset + 32 <= len(raw):
            length = int.from_bytes(raw[offset : offset + 32], "big")
            return raw[offset + 32 : offset + 32 + length].decode("utf-8", errors="replace").strip("\x00")
    return raw.decode("utf-8", errors="replace").strip("\x00")


def decode_revert_data(err_obj: dict) -> str:
    if not isinstance(err_obj, dict):
        return ""
    data = err_obj.get("data", "")
    if isinstance(data, dict):
        data = data.get("data", "")
    if isinstance(data, str) and data.startswith("0x"):
        return data
    msg = str(err_obj.get("message", ""))
    if "0x" in msg:
        idx = msg.find("0x")
        tok = msg[idx:].split()[0].strip(",;)'\"")
        if all(c in "0123456789abcdefABCDEFx" for c in tok):
            return tok
    return ""


def parse_revert_payload(rev_hex: str) -> dict:
    h = rev_hex.lower()
    if not h.startswith("0x") or len(h) < 10:
        return {"selector": None, "type": "empty_or_unparsed", "raw_hex": rev_hex}
    sel = h[:10]
    body = h[10:]
    if sel == EIP6093_INSUFFICIENT_BALANCE_SEL and len(body) >= 192:
        sender = "0x" + body[24:64]
        leaked_balance = int(body[64:128], 16)
        needed = int(body[128:192], 16)
        return {
            "selector": sel,
            "type": "EIP6093_ERC20InsufficientBalance",
            "leaks_exact_balance": True,
            "decoded_sender": sender,
            "decoded_balance_raw": str(leaked_balance),
            "decoded_needed_raw": str(needed),
        }
    if sel == "0xc92a080d" and len(body) >= 192:
        sender = "0x" + body[24:64]
        available = int(body[64:128], 16)
        needed = int(body[128:192], 16)
        return {
            "selector": sel,
            "type": "CompliantERC20_InsufficientUnfrozenBalance",
            "leaks_exact_balance": False,
            "leaks_unfrozen_available_balance": True,
            "decoded_sender": sender,
            "decoded_available_unfrozen_raw": str(available),
            "decoded_needed_raw": str(needed),
        }
    if sel == "0x08c379a0" and len(body) >= 128:
        try:
            reason = decode_abi_string("0x" + body)
        except Exception:
            reason = ""
        return {
            "selector": sel,
            "type": "Error_string",
            "leaks_exact_balance": False,
            "revert_string": reason,
        }
    return {
        "selector": sel,
        "type": "custom_error",
        "leaks_exact_balance": False,
        "raw_hex": rev_hex[:138],
    }


def discover_all_eth_holders(rpc_url: str, anchor: int) -> dict[str, list[str]]:
    all_addrs = list(ERC7984_CONTRACTS.values()) + list(ETH_PUBLIC_ERC20.values())
    by_addr: dict[str, list[str]] = {a.lower(): [] for a in all_addrs}

    # Single multi-address eth_getLogs call across recent 4,000 blocks
    res = rpc_call(
        rpc_url,
        "eth_getLogs",
        [{"address": all_addrs, "fromBlock": hex(anchor - 4000), "toBlock": hex(anchor)}],
    )
    logs = res.get("result") or []
    for lg in reversed(logs):
        a = (lg.get("address") or "").lower()
        if a not in by_addr or len(by_addr[a]) >= 8:
            continue
        topics = lg.get("topics") or []
        for t in reversed(topics[1:]):
            if isinstance(t, str) and len(t) == 66 and t[2:26] == "0" * 24:
                cand = "0x" + t[-40:]
                if cand.lower() != "0x" + "0" * 40 and cand not in by_addr[a]:
                    by_addr[a].append(cand)

    # Second lookback ONLY for quieter contracts with 0 logs in recent 4,000 blocks
    quiet = [a for a in all_addrs if not by_addr[a.lower()]]
    if quiet:
        time.sleep(1.5)
        res2 = rpc_call(
            rpc_url,
            "eth_getLogs",
            [{"address": quiet, "fromBlock": hex(anchor - 45000), "toBlock": hex(anchor - 4001)}],
        )
        for lg in reversed(res2.get("result") or []):
            a = (lg.get("address") or "").lower()
            if a not in by_addr or len(by_addr[a]) >= 8:
                continue
            topics = lg.get("topics") or []
            for t in reversed(topics[1:]):
                if isinstance(t, str) and len(t) == 66 and t[2:26] == "0" * 24:
                    cand = "0x" + t[-40:]
                    if cand.lower() != "0x" + "0" * 40 and cand not in by_addr[a]:
                        by_addr[a].append(cand)
    return by_addr


def probe_erc7984(anchor: int, cands_map: dict[str, list[str]]) -> dict:
    out = {}
    pn_url = ETH_RPCS[0][1]
    for sym, addr in ERC7984_CONTRACTS.items():
        holder = DEAD_ADDR
        for cand in cands_map.get(addr.lower(), []):
            cb = rpc_call(pn_url, "eth_call", [{"to": addr, "data": SEL_CONFIDENTIAL_BALANCE_OF + pad_addr(cand)}, hex(anchor)])
            val = cb.get("result", "0x")
            if isinstance(val, str) and len(val) == 66 and int(val, 16) != 0:
                holder = cand
                break
        per_rpc = {}
        for name, url in ETH_RPCS:
            code_res = rpc_call(url, "eth_getCode", [addr, hex(anchor)])
            code_bytes = len(bytes.fromhex(code_res["result"].replace("0x", "")))
            sym_res = rpc_call(url, "eth_call", [{"to": addr, "data": SEL_SYMBOL}, hex(anchor)])
            dec_res = rpc_call(url, "eth_call", [{"to": addr, "data": SEL_DECIMALS}, hex(anchor)])
            sup_res = rpc_call(
                url,
                "eth_call",
                [{"to": addr, "data": SEL_SUPPORTS_INTERFACE + ERC7984_INTERFACE_ID.ljust(64, "0")}, hex(anchor)],
            )
            bal_plain = rpc_call(url, "eth_call", [{"to": addr, "data": SEL_BALANCE_OF + pad_addr(holder)}, hex(anchor)])
            bal_conf = rpc_call(url, "eth_call", [{"to": addr, "data": SEL_CONFIDENTIAL_BALANCE_OF + pad_addr(holder)}, hex(anchor)])
            per_rpc[name] = {
                "code_bytes": code_bytes,
                "symbol": decode_abi_string(sym_res["result"]) if "result" in sym_res else None,
                "decimals": int(dec_res["result"], 16) if "result" in dec_res and dec_res["result"] != "0x" else None,
                "supports_erc7984_0x4958f2a4": (int(sup_res["result"], 16) == 1)
                if "result" in sup_res and sup_res["result"] != "0x"
                else False,
                "plaintext_balanceOf_reverts": "error" in bal_plain,
                "confidentialBalanceOf_handle": bal_conf.get("result"),
                "handle_is_nonzero_bytes32": bool(
                    isinstance(bal_conf.get("result"), str)
                    and len(bal_conf["result"]) == 66
                    and int(bal_conf["result"], 16) != 0
                ),
            }
        dual_match = (
            per_rpc["publicnode"]["confidentialBalanceOf_handle"] == per_rpc["mevblocker"]["confidentialBalanceOf_handle"]
            and per_rpc["publicnode"]["supports_erc7984_0x4958f2a4"] == per_rpc["mevblocker"]["supports_erc7984_0x4958f2a4"]
            and per_rpc["publicnode"]["plaintext_balanceOf_reverts"] == per_rpc["mevblocker"]["plaintext_balanceOf_reverts"]
        )
        out[sym] = {
            "address": addr,
            "sampled_holder": holder,
            "dual_rpc_match": dual_match,
            "rpcs": per_rpc,
        }
        print(f"      {sym}: holder={holder[:10]}.. erc7984={per_rpc['publicnode']['supports_erc7984_0x4958f2a4']} handle_nz={per_rpc['publicnode']['handle_is_nonzero_bytes32']} dual={dual_match}", flush=True)
    return out


def probe_eip6093_eth(anchor: int, cands_map: dict[str, list[str]]) -> dict:
    out = {}
    pn_url = ETH_RPCS[0][1]
    for sym, addr in ETH_PUBLIC_ERC20.items():
        holder = None
        bal = 0
        for cand in cands_map.get(addr.lower(), []):
            br = rpc_call(pn_url, "eth_call", [{"to": addr, "data": SEL_BALANCE_OF + pad_addr(cand)}, hex(anchor)])
            if "result" in br and br["result"] not in ("0x", None):
                b = int(br["result"], 16)
                if b > 0:
                    holder = cand
                    bal = b
                    break
        if not holder:
            out[sym] = {"address": addr, "error": "no_funded_holder_in_window"}
            continue
        dec = int(rpc_call(pn_url, "eth_call", [{"to": addr, "data": SEL_DECIMALS}, hex(anchor)])["result"], 16)
        needed = bal + 1
        calldata = SEL_TRANSFER + pad_addr(DEAD_ADDR) + pad_u256(needed)
        per_rpc = {}
        for name, url in ETH_RPCS:
            bal_chk = int(rpc_call(url, "eth_call", [{"to": addr, "data": SEL_BALANCE_OF + pad_addr(holder)}, hex(anchor)])["result"], 16)
            sim = rpc_call(url, "eth_call", [{"from": holder, "to": addr, "data": calldata}, hex(anchor)])
            rev_hex = decode_revert_data(sim.get("error", {}))
            parsed = parse_revert_payload(rev_hex)
            exact_match = parsed.get("leaks_exact_balance") and (parsed.get("decoded_balance_raw") == str(bal_chk))
            per_rpc[name] = {
                "ground_truth_balance_raw": str(bal_chk),
                "ground_truth_balance_formatted": str(Decimal(bal_chk) / (Decimal(10) ** dec)),
                "attempted_transfer_raw": str(needed),
                "revert_error_message": (sim.get("error") or {}).get("message"),
                "parsed_revert": parsed,
                "revert_leaks_exact_ground_truth_balance": bool(exact_match),
            }
        out[sym] = {
            "address": addr,
            "decimals": dec,
            "sampled_holder": holder,
            "dual_rpc_balance_match": per_rpc["publicnode"]["ground_truth_balance_raw"] == per_rpc["mevblocker"]["ground_truth_balance_raw"],
            "dual_rpc_revert_selector_match": per_rpc["publicnode"]["parsed_revert"].get("selector") == per_rpc["mevblocker"]["parsed_revert"].get("selector"),
            "rpcs": per_rpc,
        }
        print(f"      {sym}: sel={per_rpc['publicnode']['parsed_revert'].get('selector')} leaks_bal={per_rpc['publicnode']['revert_leaks_exact_ground_truth_balance']} dual={out[sym]['dual_rpc_revert_selector_match']}", flush=True)
    return out


def probe_rayls_nf01() -> dict:
    tip = int(rpc_call(RAYLS_MAINNET_RPC, "eth_blockNumber", [])["result"], 16)
    holder = RAYLS_NF01_HOLDER
    try:
        req = urllib.request.Request(
            f"https://explorer.rayls.com/api/v2/tokens/{RAYLS_NF01}/holders",
            headers=HEADERS,
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            items = json.loads(resp.read().decode("utf-8")).get("items") or []
            for it in items:
                h_addr = (it.get("address") or {}).get("hash")
                if h_addr and int(it.get("value") or "0") > 0:
                    holder = h_addr
                    break
    except Exception:
        pass
    dec = int(rpc_call(RAYLS_MAINNET_RPC, "eth_call", [{"to": RAYLS_NF01, "data": SEL_DECIMALS}, hex(tip)])["result"], 16)
    bal = int(rpc_call(RAYLS_MAINNET_RPC, "eth_call", [{"to": RAYLS_NF01, "data": SEL_BALANCE_OF + pad_addr(holder)}, hex(tip)])["result"], 16)
    needed = bal + 1
    calldata = SEL_TRANSFER + pad_addr(DEAD_ADDR) + pad_u256(needed)
    sim = rpc_call(RAYLS_MAINNET_RPC, "eth_call", [{"from": holder, "to": RAYLS_NF01, "data": calldata}, hex(tip)])
    rev_hex = decode_revert_data(sim.get("error", {}))
    parsed = parse_revert_payload(rev_hex)
    print(f"      NF01 (72957): holder={holder[:10]}.. bal={bal} sel={parsed.get('selector')} type={parsed.get('type')} leaks_bal={parsed.get('leaks_exact_balance')}", flush=True)
    return {
        "chain_id": 72957,
        "rpc_block": tip,
        "contract": RAYLS_NF01,
        "decimals": dec,
        "sampled_holder": holder,
        "ground_truth_balance_raw": str(bal),
        "ground_truth_balance_formatted": str(Decimal(bal) / (Decimal(10) ** dec)),
        "attempted_transfer_raw": str(needed),
        "revert_error_message": (sim.get("error") or {}).get("message"),
        "parsed_revert": parsed,
        "revert_leaks_exact_ground_truth_balance": bool(
            parsed.get("leaks_exact_balance") and parsed.get("decoded_balance_raw") == str(bal)
        ),
    }


def run_recheck() -> int:
    data = json.loads(OUT_PATH.read_text(encoding="utf-8"))
    checks = []
    checks.append(("anchor_block_positive", data["metadata"]["ethereum_shared_anchor_block"] > 26_000_000))
    for sym, obj in data["ethereum_erc7984_confidential_tokens"].items():
        first_rpc = next(iter(obj["rpcs"].values()))
        checks.append((f"{sym}_dual_rpc_match", bool(obj["dual_rpc_match"])))
        checks.append((f"{sym}_supports_erc7984", bool(first_rpc["supports_erc7984_0x4958f2a4"])))
        checks.append((f"{sym}_plaintext_balanceOf_reverts", bool(first_rpc["plaintext_balanceOf_reverts"])))
        checks.append((f"{sym}_nonzero_handle", bool(first_rpc["handle_is_nonzero_bytes32"])))
    rlusd = data["ethereum_eip6093_revert_probe"]["RLUSD"]
    rlusd_first = next(iter(rlusd["rpcs"].values()))
    checks.append(("RLUSD_dual_rpc_match", bool(rlusd["dual_rpc_balance_match"] and rlusd["dual_rpc_revert_selector_match"])))
    checks.append(("RLUSD_eip6093_leaks_exact_balance", bool(rlusd_first["revert_leaks_exact_ground_truth_balance"])))
    nf01 = data["rayls_public_chain_nf01_revert_probe"]
    checks.append(("NF01_probed_live", nf01["rpc_block"] > 16_000_000 and nf01["parsed_revert"].get("selector") is not None))

    passed = sum(1 for _, ok in checks if ok)
    for label, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {label}")
    print(f"Recheck summary: {passed}/{len(checks)} passed")
    return 0 if passed == len(checks) else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--recheck", action="store_true")
    args = ap.parse_args()
    if args.recheck:
        return run_recheck()

    print("[1/4] Fetching shared Ethereum anchor block (PublicNode + MEVBlocker)...", flush=True)
    tips = {name: int(rpc_call(url, "eth_blockNumber", [])["result"], 16) for name, url in ETH_RPCS}
    anchor = min(tips.values()) - 2
    print(f"      tips={tips} | shared_anchor={anchor}", flush=True)
    cands_map = discover_all_eth_holders(ETH_RPCS[0][1], anchor)
    print(f"      discovered holders: { {k[:10]: len(v) for k, v in cands_map.items()} }", flush=True)
    print("[2/4] Probing live Ethereum ERC-7984 (cUSDT, cUSDC)...", flush=True)
    erc7984 = probe_erc7984(anchor, cands_map)
    print("[3/4] Probing live Ethereum EIP-6093 (RLUSD, BUIDL, USDY)...", flush=True)
    eip6093 = probe_eip6093_eth(anchor, cands_map)
    print("[4/4] Probing live Rayls Mainnet 72957 NF01...", flush=True)
    nf01 = probe_rayls_nf01()

    result = {
        "metadata": {
            "captured_timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "ethereum_rpc_endpoints": [name for name, _ in ETH_RPCS],
            "ethereum_rpc_tips": tips,
            "ethereum_shared_anchor_block": anchor,
            "purpose": "Dual-RPC Ethereum Mainnet ERC-7984 confidential pointer check & EIP-6093 failed-trade balance-leak probe (plus Rayls Mainnet 72957 NF01 comparison)",
        },
        "ethereum_erc7984_confidential_tokens": erc7984,
        "ethereum_eip6093_revert_probe": eip6093,
        "rayls_public_chain_nf01_revert_probe": nf01,
    }
    OUT_PATH.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"WROTE {OUT_PATH}", flush=True)
    return run_recheck()


if __name__ == "__main__":
    raise SystemExit(main())
