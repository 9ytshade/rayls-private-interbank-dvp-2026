#!/usr/bin/env python3
"""Week 5 Track A Upgrade: Live Rayls Testnet (Chain 7295799) Enygma Public Activity Census.

Read-only census querying testnet-rpc.rayls.com and testnet-explorer.rayls.com/api/v2
across SharedVaultProxy, EnygmaRelay, RelayedPrivateSwaps (active Enygma Public wallet DvP),
and separate unused EnygmaDvp deployments.
Explicit scope: Enygma Public on Chain 7295799 is currently a testnet pilot using valueless test tokens.
"""

from __future__ import annotations

import argparse
import json
import socket
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Force IPv4-first resolution for WSL environments where IPv6 egress is disabled
_orig_getaddrinfo = socket.getaddrinfo


def _ipv4_first_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    res = _orig_getaddrinfo(host, port, family, type, proto, flags)
    v4 = [r for r in res if r[0] == socket.AF_INET]
    return v4 if v4 else res


socket.getaddrinfo = _ipv4_first_getaddrinfo  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parent
OUT_JSON = ROOT / "enygma_testnet_census_7295799.json"

RPC_URL = "https://testnet-rpc.rayls.com"
API_BASE = "https://testnet-explorer.rayls.com/api/v2"
UA = "Rayls-Week5-Census/1.1"

CONTRACTS = {
    "SharedVaultProxy": "0x9C5Ad5e5Ea5b5910E7fD1E1CC7b70ce0e4bF06c2",
    "EnygmaRelay": "0x57029f958917C80Db8cce0ab02d380fE9778B6c3",
    "RelayedPrivateSwaps": "0x6980b68Ba0e43636dEcA7335360A8c2915acdd40",
    "EnygmaDvp_separate_dec21": "0xF8B11Cdf9bC48F3308baf2CA8B2e812b8F5c8fD6",
    "EnygmaDvp_separate_oct28": "0x7eC57A8F97B636a4B54633df826b2A4311018996",
}


def http_json(url: str, payload: dict[str, Any] | None = None, timeout: int = 25) -> Any:
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", "User-Agent": UA})
    else:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def rpc_call(method: str, params: list[Any]) -> Any:
    r = http_json(RPC_URL, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    if "error" in r:
        raise RuntimeError(f"RPC error on {method}: {r['error']}")
    return r["result"]


def fetch_paginated_items(base_url: str, max_pages: int = 12) -> tuple[list[dict[str, Any]], bool]:
    items: list[dict[str, Any]] = []
    next_params: dict[str, Any] | None = None
    truncated = False
    for page in range(max_pages):
        url = base_url
        if next_params:
            qs = "&".join(f"{k}={v}" for k, v in next_params.items() if v is not None)
            sep = "&" if "?" in url else "?"
            url = f"{url}{sep}{qs}"
        data = http_json(url)
        batch = data.get("items") or []
        items.extend(batch)
        next_params = data.get("next_page_params")
        if not next_params:
            break
        if page == max_pages - 1:
            truncated = True
    return items, truncated


def hex_byte_len(val: str) -> int:
    s = str(val or "")
    if s.startswith("0x") or s.startswith("0X"):
        s = s[2:]
    return len(s) // 2


def run_census() -> dict[str, Any]:
    now_utc = datetime.now(timezone.utc).isoformat()
    tip_block = int(rpc_call("eth_blockNumber", []), 16)
    chain_id = int(rpc_call("eth_chainId", []), 16)

    contract_counters: dict[str, Any] = {}
    for name, addr in CONTRACTS.items():
        counters = http_json(f"{API_BASE}/addresses/{addr}/counters")
        info = http_json(f"{API_BASE}/addresses/{addr}")
        contract_counters[name] = {
            "address": addr,
            "is_verified": bool(info.get("is_verified")),
            "name": info.get("name"),
            "transactions_count": int(counters.get("transactions_count") or 0),
            "token_transfers_count": int(counters.get("token_transfers_count") or 0),
            "gas_usage_count": str(counters.get("gas_usage_count") or "0"),
        }

    # Census 1: SharedVaultProxy recent logs (6 pages = up to 300 logs)
    vault_addr = CONTRACTS["SharedVaultProxy"]
    vault_logs, logs_truncated = fetch_paginated_items(f"{API_BASE}/addresses/{vault_addr}/logs", max_pages=6)
    event_counts: Counter[str] = Counter()
    enc_note_c1_lens: Counter[int] = Counter()
    enc_note_c2_lens: Counter[int] = Counter()
    enc_note_samples: list[dict[str, Any]] = []
    block_min: int | None = None
    block_max: int | None = None

    for lg in vault_logs:
        bn = lg.get("block_number")
        if isinstance(bn, int):
            block_min = bn if block_min is None else min(block_min, bn)
            block_max = bn if block_max is None else max(block_max, bn)
        dec = lg.get("decoded") or {}
        mcall = dec.get("method_call") or "unknown"
        ev_name = mcall.split("(")[0] if "(" in mcall else mcall
        event_counts[ev_name] += 1

        if ev_name == "EncryptedNote":
            params = {p.get("name"): p.get("value") for p in (dec.get("parameters") or [])}
            c1_len = hex_byte_len(params.get("ciphertextI", ""))
            c2_len = hex_byte_len(params.get("ciphertextII", ""))
            enc_note_c1_lens[c1_len] += 1
            enc_note_c2_lens[c2_len] += 1
            if len(enc_note_samples) < 5:
                enc_note_samples.append(
                    {
                        "tx_hash": lg.get("transaction_hash"),
                        "block_number": bn,
                        "vault_id": str(params.get("vaultId")),
                        "ciphertextI_bytes": c1_len,
                        "ciphertextII_bytes": c2_len,
                    }
                )

    total_enc_notes = sum(enc_note_c1_lens.values())
    fips203_1088_matches = enc_note_c1_lens.get(1088, 0)

    # Census 2: RelayedPrivateSwaps (0x6980...dd40) - ACTIVE Enygma Public wallet DvP contract!
    rps_addr = CONTRACTS["RelayedPrivateSwaps"]
    rps_logs, rps_truncated = fetch_paginated_items(f"{API_BASE}/addresses/{rps_addr}/logs", max_pages=16)
    rps_events: Counter[str] = Counter()
    rps_samples: dict[str, dict[str, Any]] = {}
    rps_bmin: int | None = None
    rps_bmax: int | None = None
    rps_enc_c1_lens: Counter[int] = Counter()
    rps_enc_c2_lens: Counter[int] = Counter()

    for lg in rps_logs:
        bn = lg.get("block_number")
        if isinstance(bn, int):
            rps_bmin = bn if rps_bmin is None else min(rps_bmin, bn)
            rps_bmax = bn if rps_bmax is None else max(rps_bmax, bn)
        dec = lg.get("decoded") or {}
        mcall = dec.get("method_call") or "unknown"
        ev_name = mcall.split("(")[0] if "(" in mcall else mcall
        rps_events[ev_name] += 1
        params = {p.get("name"): p.get("value") for p in (dec.get("parameters") or [])}
        if ev_name == "EncryptedNote":
            rps_enc_c1_lens[hex_byte_len(params.get("ciphertextI", params.get("c1", "")))] += 1
            rps_enc_c2_lens[hex_byte_len(params.get("ciphertextII", params.get("c2", "")))] += 1
        if ev_name in ("Offered", "Settled", "Reclaimed", "Edited") and ev_name not in rps_samples:
            rps_samples[ev_name] = {
                "tx_hash": lg.get("transaction_hash"),
                "block_number": bn,
                "method_call": mcall,
                "param_names": list(params.keys()),
            }

    # Check top-level plaintext ERC-20 transfers on our sampled Settled & Reclaimed txs
    for ev_k, sample in rps_samples.items():
        tx_info = http_json(f"{API_BASE}/transactions/{sample['tx_hash']}")
        sample["timestamp"] = tx_info.get("timestamp")
        sample["method"] = tx_info.get("method")
        sample["gas_used"] = int(tx_info.get("gas_used") or 0)
        sample["plaintext_erc20_transfers"] = len(tx_info.get("token_transfers") or [])

    # Census 3: EnygmaRelay method & status census (4 pages = up to 200 txs)
    relay_addr = CONTRACTS["EnygmaRelay"]
    relay_txs, relay_truncated = fetch_paginated_items(f"{API_BASE}/addresses/{relay_addr}/transactions", max_pages=4)
    relay_methods: Counter[str] = Counter()
    relay_statuses: Counter[str] = Counter()
    relay_plaintext_erc20_txs = 0
    for tx in relay_txs:
        relay_methods[str(tx.get("method") or "unknown")] += 1
        relay_statuses[str(tx.get("status") or "unknown")] += 1
        if tx.get("token_transfers"):
            relay_plaintext_erc20_txs += 1

    # Census 4: Separate unused EnygmaDvp contracts (documented explicitly as NOT used by Enygma Public wallet)
    separate_dvp_census: dict[str, Any] = {}
    for key in ("EnygmaDvp_separate_dec21", "EnygmaDvp_separate_oct28"):
        addr = CONTRACTS[key]
        txs, trunc = fetch_paginated_items(f"{API_BASE}/addresses/{addr}/transactions", max_pages=6)
        m_cnt = Counter(str(tx.get("method") or "deploy/call") for tx in txs)
        separate_dvp_census[key] = {
            "address": addr,
            "used_by_enygma_public_wallet": False,
            "fetched_tx_count": len(txs),
            "exhaustive": not trunc,
            "methods": dict(m_cnt),
        }

    result = {
        "metadata": {
            "captured_timestamp_utc": now_utc,
            "chain_id": chain_id,
            "rpc_tip_block": tip_block,
            "maturity_scope": (
                "TESTNET PILOT ONLY - Enygma Public on Chain 7295799 uses valueless test tokens. "
                "Per Rayls Dec 23, 2026 PQAI roadmap, Enygma on Rayls Public Chain will move from Groth16 on BN254 "
                "to mostly hash-based post-quantum proofs (similar to a STARK) before mainnet launch (no fixed dates). "
                "Enygma Private DvP for Rayls Sovereign runs on private network Hubs, not on Chain 7295799."
            ),
            "purpose": "Week 5 Track A Upgrade: Live Chain 7295799 Enygma Public & RelayedPrivateSwaps DvP Census",
        },
        "contract_counters": contract_counters,
        "relayed_private_swaps_dvp_census": {
            "address": rps_addr,
            "role": "Active Enygma Public testnet wallet DvP contract (called via EnygmaRelay; triggers SharedVaultProxy CoinLocked/CoinUnlocked)",
            "total_logs_fetched": len(rps_logs),
            "exhaustive": not rps_truncated,
            "block_range": {"min": rps_bmin, "max": rps_bmax},
            "event_counts": dict(rps_events),
            "encrypted_note_c1_lengths": {str(k): v for k, v in sorted(rps_enc_c1_lens.items())},
            "encrypted_note_c2_lengths": {str(k): v for k, v in sorted(rps_enc_c2_lens.items())},
            "live_lifecycle_samples": rps_samples,
        },
        "shared_vault_logs_census": {
            "address": vault_addr,
            "sampled_logs_count": len(vault_logs),
            "more_pages_available": logs_truncated,
            "block_range": {"min": block_min, "max": block_max},
            "event_counts": dict(event_counts),
            "encrypted_note_ciphertextI_lengths": {str(k): v for k, v in sorted(enc_note_c1_lens.items())},
            "encrypted_note_ciphertextII_lengths": {str(k): v for k, v in sorted(enc_note_c2_lens.items())},
            "encrypted_note_total_checked": total_enc_notes,
            "encrypted_note_1088_fips203_matches": fips203_1088_matches,
            "all_sampled_notes_match_1088_bytes": (total_enc_notes > 0 and fips203_1088_matches == total_enc_notes),
            "recent_samples": enc_note_samples,
            "scope_limit": "Sampling recent SharedVaultProxy logs proves uniform 1,088-byte ML-KEM-768 ciphertext emission across live testnet activity, not independent decryption of third-party users' keys.",
        },
        "enygma_relay_census": {
            "address": relay_addr,
            "sampled_tx_count": len(relay_txs),
            "more_pages_available": relay_truncated,
            "methods": dict(relay_methods),
            "statuses": dict(relay_statuses),
            "txs_with_plaintext_erc20_transfers_in_sample": relay_plaintext_erc20_txs,
        },
        "separate_unused_enygma_dvp_deployments": separate_dvp_census,
    }
    return result


def recheck(path: Path) -> int:
    data = json.loads(path.read_text(encoding="utf-8"))
    rps = data["relayed_private_swaps_dvp_census"]
    checks = [
        ("chain_id_7295799", data["metadata"]["chain_id"] == 7295799),
        ("relayed_private_swaps_offered_gt_0", rps["event_counts"].get("Offered", 0) > 0),
        ("relayed_private_swaps_settled_gt_0", rps["event_counts"].get("Settled", 0) > 0),
        ("relayed_private_swaps_reclaimed_gt_0", rps["event_counts"].get("Reclaimed", 0) > 0),
        ("encrypted_notes_checked_gt_0", data["shared_vault_logs_census"]["encrypted_note_total_checked"] > 0),
        ("all_sampled_notes_1088b", data["shared_vault_logs_census"]["all_sampled_notes_match_1088_bytes"] is True),
    ]
    failed = [k for k, ok in checks if not ok]
    for k, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {k}")
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--recheck", action="store_true")
    args = parser.parse_args()
    if args.recheck:
        return recheck(OUT_JSON)
    res = run_census()
    OUT_JSON.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    print(f"Saved census to {OUT_JSON}")
    print(f"  Chain 7295799 tip: {res['metadata']['rpc_tip_block']:,}")
    rps = res["relayed_private_swaps_dvp_census"]
    print(f"  RelayedPrivateSwaps ({rps['address']}): {rps['total_logs_fetched']} logs (exhaustive={rps['exhaustive']}) | events={rps['event_counts']}")
    print(f"  RelayedPrivateSwaps EncryptedNote c1={rps['encrypted_note_c1_lengths']} c2={rps['encrypted_note_c2_lengths']}")
    for ev_k, s in rps["live_lifecycle_samples"].items():
        print(f"    {ev_k}: tx={s['tx_hash']} blk={s['block_number']} gas={s['gas_used']:,} erc20_xfrs={s['plaintext_erc20_transfers']}")
    sv = res["shared_vault_logs_census"]
    print(f"  SharedVaultProxy logs: {sv['sampled_logs_count']} | EncryptedNotes: {sv['encrypted_note_1088_fips203_matches']}/{sv['encrypted_note_total_checked']} = 1,088B | events={sv['event_counts']}")
    return recheck(OUT_JSON)


if __name__ == "__main__":
    raise SystemExit(main())
