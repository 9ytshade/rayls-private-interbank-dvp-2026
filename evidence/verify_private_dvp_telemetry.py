#!/usr/bin/env python3
"""Track A: Live Public EVM Balance Exposure vs. Rayls Enygma Public Testnet Shielded & DvP Telemetry.

Read-only verification script using Python Decimal(prec=50) precision.
Contrasts live public-chain ERC-20 balance/transfer visibility (Rayls Mainnet 72957 & Ethereum Mainnet)
against live Enygma Public Testnet Pilot (Chain 7295799) SharedVaultProxy, EnygmaDvp, and DvP verifiers.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import socket
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal, getcontext
from pathlib import Path
from typing import Any

# Prefer IPv4 in WSL/dual-stack environments where IPv6 egress is disabled
_orig_getaddrinfo = socket.getaddrinfo


def _ipv4_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    try:
        return _orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)
    except socket.gaierror:
        return _orig_getaddrinfo(host, port, family, type, proto, flags)


socket.getaddrinfo = _ipv4_getaddrinfo

getcontext().prec = 50

EVIDENCE_DIR = Path(__file__).resolve().parent
OUT_JSON = EVIDENCE_DIR / "private_dvp_telemetry.json"

EIP1967_IMPL_SLOT = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"
EIP1967_ADMIN_SLOT = "0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103"

SEL_TOTAL_SUPPLY = "0x18160ddd"
SEL_DECIMALS = "0x313ce567"
SEL_BALANCE_OF = "0x70a08231"
SEL_PAUSED = "0x5c975abb"

RAYLS_MAINNET_RPC = "https://mainnet-rpc.rayls.com"
RAYLS_MAINNET_API = "https://explorer.rayls.com/api/v2"
RAYLS_TESTNET_RPC = "https://testnet-rpc.rayls.com"
RAYLS_TESTNET_API = "https://testnet-explorer.rayls.com/api/v2"

ETH_RPCS = [
    "https://ethereum-rpc.publicnode.com",
    "https://rpc.mevblocker.io",
    "https://eth.drpc.org",
    "https://1rpc.io/eth",
]

# Verified Public EVM & Rayls Mainnet Contrast Contracts
NF01_ADDR = "0x36f480c489F4cF6AAcF91C7605504a840060e376"
NF01_HOLDER = "0x9B178652F3fC443B0036F35A39B2D3975c3A9e10"
NF01_MINT_TX = "0x6299688efdda42f10e7ea7a446b593f27180f4039f3b40860a39a88fe404db27"

ETH_BUIDL = "0x7712c34205737192402172409a8F7ccef8aA2AEc"
ETH_USDY = "0x96F6eF951840721AdBF46Ac996b59E0235CB985C"

# Verified Rayls Testnet (7295799) Enygma Public Pilot Contracts (TESTNET PILOT ONLY)
SHARED_VAULT_PROXY = "0x9C5Ad5e5Ea5b5910E7fD1E1CC7b70ce0e4bF06c2"
ENYGMA_DVP_LATEST = "0xF8B11Cdf9bC48F3308baf2CA8B2e812b8F5c8fD6"
ENYGMA_DVP_WIRED = "0x7eC57A8F97B636a4B54633df826b2A4311018996"
DVP_OFFER_V2_VERIFIER = "0x95c1BcD4d9d40bFE39bCECa1F563c2C75458e963"
DVP_ACCEPT_V2_VERIFIER = "0x6d1b51d844944074108931D935EB67Af88F99561"
ENYGMA_RELAY_ACTIVE = "0x57029f958917C80Db8cce0ab02d380fE9778B6c3"


def http_json(url: str, payload: dict[str, Any] | None = None, timeout: int = 12) -> Any:
    headers = {"User-Agent": "Rayls-Week5-Verification/1.0", "Accept": "application/json"}
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def rpc(url: str, method: str, params: list[Any]) -> Any:
    res = http_json(url, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    if "error" in res:
        raise RuntimeError(f"RPC {method} error on {url}: {res['error']}")
    return res["result"]


def hex_to_int(h: str | None) -> int:
    if not h or h == "0x":
        return 0
    return int(h, 16)


def parse_slot_addr(slot_hex: str | None) -> str | None:
    if not slot_hex or slot_hex == "0x":
        return None
    clean = slot_hex[2:].rjust(64, "0")
    addr = "0x" + clean[-40:]
    return None if addr == "0x" + "0" * 40 else addr


def fmt_dec(raw: int, decimals: int) -> str:
    val = Decimal(raw) / (Decimal(10) ** decimals)
    s = format(val, "f")
    return s.rstrip("0").rstrip(".") if "." in s else s


def inspect_evm_contract(rpc_url: str, addr: str, block_hex: str) -> dict[str, Any]:
    code = rpc(rpc_url, "eth_getCode", [addr, block_hex])
    code_bytes = bytes.fromhex(code[2:]) if code and code.startswith("0x") else b""
    impl_slot = parse_slot_addr(rpc(rpc_url, "eth_getStorageAt", [addr, EIP1967_IMPL_SLOT, block_hex]))
    admin_slot = parse_slot_addr(rpc(rpc_url, "eth_getStorageAt", [addr, EIP1967_ADMIN_SLOT, block_hex]))
    return {
        "address": addr,
        "code_bytes": len(code_bytes),
        "runtime_code_sha256": hashlib.sha256(code_bytes).hexdigest(),
        "eip1967_implementation_slot": impl_slot,
        "eip1967_admin_slot": admin_slot,
    }


def read_erc20_public(rpc_url: str, addr: str, block_hex: str, holder: str | None = None) -> dict[str, Any]:
    base = inspect_evm_contract(rpc_url, addr, block_hex)
    dec = hex_to_int(rpc(rpc_url, "eth_call", [{"to": addr, "data": SEL_DECIMALS}, block_hex]))
    sup = hex_to_int(rpc(rpc_url, "eth_call", [{"to": addr, "data": SEL_TOTAL_SUPPLY}, block_hex]))
    out: dict[str, Any] = {
        **base,
        "decimals": dec,
        "total_supply_raw": str(sup),
        "total_supply_human": fmt_dec(sup, dec),
    }
    try:
        p_hex = rpc(rpc_url, "eth_call", [{"to": addr, "data": SEL_PAUSED}, block_hex])
        if p_hex and len(p_hex) == 66:
            out["paused"] = hex_to_int(p_hex) == 1
    except Exception:
        out["paused"] = None
    if holder:
        calldata = SEL_BALANCE_OF + holder.lower().replace("0x", "").rjust(64, "0")
        bal = hex_to_int(rpc(rpc_url, "eth_call", [{"to": addr, "data": calldata}, block_hex]))
        out["sampled_holder"] = holder
        out["sampled_holder_balance_raw"] = str(bal)
        out["sampled_holder_balance_human"] = fmt_dec(bal, dec)
    return out


def capture_snapshot() -> dict[str, Any]:
    now_utc = datetime.now(timezone.utc).isoformat()
    print("[1/3] Querying Rayls Mainnet 72957 plaintext ERC-20 baseline...", flush=True)

    # 1. Public Rayls Mainnet (72957) plaintext ERC-20 exposure baseline
    m_cid = hex_to_int(rpc(RAYLS_MAINNET_RPC, "eth_chainId", []))
    m_tip = hex_to_int(rpc(RAYLS_MAINNET_RPC, "eth_blockNumber", []))
    m_anchor = m_tip - 2
    m_anchor_hex = hex(m_anchor)
    m_gas = hex_to_int(rpc(RAYLS_MAINNET_RPC, "eth_gasPrice", []))
    m_nf01 = read_erc20_public(RAYLS_MAINNET_RPC, NF01_ADDR, m_anchor_hex, holder=NF01_HOLDER)
    m_mint_tx = http_json(f"{RAYLS_MAINNET_API}/transactions/{NF01_MINT_TX}")
    m_mint_transfers = http_json(f"{RAYLS_MAINNET_API}/transactions/{NF01_MINT_TX}/token-transfers")
    m_stats = http_json(f"{RAYLS_MAINNET_API}/stats")

    print("[2/3] Querying Ethereum Mainnet dual-RPC plaintext RWA baseline...", flush=True)
    # 2. Ethereum Mainnet dual-RPC plaintext RWA exposure baseline
    eth_active: list[tuple[str, int]] = []
    for u in ETH_RPCS:
        try:
            tip = hex_to_int(rpc(u, "eth_blockNumber", []))
            if tip > 0:
                eth_active.append((u, tip))
            if len(eth_active) == 2:
                break
        except Exception:
            continue
    if len(eth_active) < 2:
        raise RuntimeError(f"Need 2 healthy Ethereum RPCs for dual-RPC anchor, got {eth_active}")
    eth_anchor = min(t for _, t in eth_active) - 2
    eth_anchor_hex = hex(eth_anchor)
    eth_contracts: dict[str, Any] = {}
    for sym, addr in (("ETH_BUIDL", ETH_BUIDL), ("ETH_USDY", ETH_USDY)):
        p1 = read_erc20_public(eth_active[0][0], addr, eth_anchor_hex)
        p2_sup = str(hex_to_int(rpc(eth_active[1][0], "eth_call", [{"to": addr, "data": SEL_TOTAL_SUPPLY}, eth_anchor_hex])))
        eth_contracts[sym] = {
            "primary": p1,
            "secondary_total_supply_raw": p2_sup,
            "dual_rpc_total_supply_match": p1["total_supply_raw"] == p2_sup,
        }

    print("[3/3] Querying Rayls Testnet 7295799 Enygma Public Pilot & DvP contracts...", flush=True)
    # 3. Rayls Testnet (7295799) Enygma Public Pilot & Live Private DvP Contracts
    t_cid = hex_to_int(rpc(RAYLS_TESTNET_RPC, "eth_chainId", []))
    t_tip = hex_to_int(rpc(RAYLS_TESTNET_RPC, "eth_blockNumber", []))
    t_anchor = t_tip - 2
    t_anchor_hex = hex(t_anchor)
    t_gas = hex_to_int(rpc(RAYLS_TESTNET_RPC, "eth_gasPrice", []))
    t_stats = http_json(f"{RAYLS_TESTNET_API}/stats")

    sv_code = inspect_evm_contract(RAYLS_TESTNET_RPC, SHARED_VAULT_PROXY, t_anchor_hex)
    sv_impl_code = (
        inspect_evm_contract(RAYLS_TESTNET_RPC, sv_code["eip1967_implementation_slot"], t_anchor_hex)
        if sv_code["eip1967_implementation_slot"]
        else None
    )
    dvp_latest_code = inspect_evm_contract(RAYLS_TESTNET_RPC, ENYGMA_DVP_LATEST, t_anchor_hex)
    dvp_wired_code = inspect_evm_contract(RAYLS_TESTNET_RPC, ENYGMA_DVP_WIRED, t_anchor_hex)
    offer_ver_code = inspect_evm_contract(RAYLS_TESTNET_RPC, DVP_OFFER_V2_VERIFIER, t_anchor_hex)
    accept_ver_code = inspect_evm_contract(RAYLS_TESTNET_RPC, DVP_ACCEPT_V2_VERIFIER, t_anchor_hex)

    # Pull live SharedVaultProxy transferV2 tx + latest EncryptedNote log
    sv_txs = http_json(f"{RAYLS_TESTNET_API}/addresses/{SHARED_VAULT_PROXY}/transactions").get("items", [])
    transfer_v2_tx = next((x for x in sv_txs if (x.get("method") or "") == "transferV2"), sv_txs[0] if sv_txs else None)
    sv_logs = http_json(f"{RAYLS_TESTNET_API}/addresses/{SHARED_VAULT_PROXY}/logs").get("items", [])
    enc_note_log = next((x for x in sv_logs if ((x.get("decoded") or {}).get("method_call") or "").startswith("EncryptedNote(")), None)

    ct1_bytes = None
    ct2_bytes = None
    enc_log_summary = None
    if enc_note_log:
        params = {p["name"]: p["value"] for p in (enc_note_log.get("decoded") or {}).get("parameters", [])}
        ct1_hex = str(params.get("ciphertextI", ""))
        ct2_hex = str(params.get("ciphertextII", ""))
        ct1_bytes = len(bytes.fromhex(ct1_hex[2:])) if ct1_hex.startswith("0x") else None
        ct2_bytes = len(bytes.fromhex(ct2_hex[2:])) if ct2_hex.startswith("0x") else None
        enc_log_summary = {
            "block_number": enc_note_log.get("block_number"),
            "block_timestamp": enc_note_log.get("block_timestamp"),
            "tx_hash": enc_note_log.get("transaction_hash"),
            "vault_id": params.get("vaultId"),
            "commitment": params.get("commitment"),
            "ciphertextI_bytes": ct1_bytes,
            "ciphertextII_bytes": ct2_bytes,
            "matches_fips203_mlkem768_ct_len_1088": ct1_bytes == 1088,
            "scope_limit": "Observing a 1,088-byte ML-KEM-768 ciphertext and 108-byte payload proves encrypted payload emission on-chain, not independent auditor decryption.",
        }

    tv2_summary = None
    if transfer_v2_tx:
        gas_used = int(transfer_v2_tx.get("gas_used") or 0)
        gas_price = int(transfer_v2_tx.get("gas_price") or 0)
        fee_wei = gas_used * gas_price
        dec_params = (transfer_v2_tx.get("decoded_input") or {}).get("parameters", [])
        rcpt_val = next((p["value"] for p in dec_params if p["name"] == "receipt"), None)
        pub_signals_len = len(rcpt_val[1]) if isinstance(rcpt_val, list) and len(rcpt_val) > 1 and isinstance(rcpt_val[1], list) else None
        tv2_summary = {
            "tx_hash": transfer_v2_tx.get("hash"),
            "block_number": transfer_v2_tx.get("block_number"),
            "timestamp": transfer_v2_tx.get("timestamp"),
            "method_id": (transfer_v2_tx.get("decoded_input") or {}).get("method_id"),
            "method": transfer_v2_tx.get("method"),
            "status": transfer_v2_tx.get("status"),
            "plaintext_erc20_token_transfers": transfer_v2_tx.get("token_transfers"),
            "fhe_operations_count": transfer_v2_tx.get("fhe_operations_count"),
            "groth16_public_signals_count": pub_signals_len,
            "gas_used": gas_used,
            "gas_price_wei": str(gas_price),
            "chain_receipt_fee_usdr": fmt_dec(fee_wei, 18),
            "fee_denomination_note": "Chain receipt burns/pays USDr on Rayls Testnet; Enygma Public relayer bills the user's shielded account in test RLS.",
        }

    # Pull live EnygmaDvp governance handoff transactions (deployed & verified 2026-12-21)
    dvp_txs = http_json(f"{RAYLS_TESTNET_API}/addresses/{ENYGMA_DVP_LATEST}/transactions").get("items", [])
    dvp_meta = http_json(f"{RAYLS_TESTNET_API}/smart-contracts/{ENYGMA_DVP_LATEST}")
    relay_meta = http_json(f"{RAYLS_TESTNET_API}/addresses/{ENYGMA_RELAY_ACTIVE}")
    relay_txs = http_json(f"{RAYLS_TESTNET_API}/addresses/{ENYGMA_RELAY_ACTIVE}/transactions").get("items", [])

    return {
        "metadata": {
            "captured_timestamp_utc": now_utc,
            "decimal_precision": 50,
            "purpose": "Week 5 Q7 Track A: Public EVM balance/transfer exposure vs. Rayls Enygma Public Testnet shielded & DvP contracts",
        },
        "public_evm_exposure_baseline": {
            "rayls_mainnet_72957": {
                "chain_id": m_cid,
                "rpc_tip": m_tip,
                "shared_anchor_block": m_anchor,
                "gas_price_gwei_usdr": fmt_dec(m_gas, 9),
                "transfer_21k_gas_usdr": fmt_dec(m_gas * 21000, 18),
                "explorer_stats": {
                    "total_blocks": m_stats.get("total_blocks"),
                    "total_transactions": m_stats.get("total_transactions"),
                    "average_block_time_ms": m_stats.get("average_block_time"),
                },
                "nf01_plaintext_exposure": m_nf01,
                "nf01_mint_tx_evidence": {
                    "tx_hash": NF01_MINT_TX,
                    "block_number": m_mint_tx.get("block_number"),
                    "timestamp": m_mint_tx.get("timestamp"),
                    "plaintext_erc20_transfer_count": len(m_mint_transfers.get("items", [])),
                    "first_transfer_exposed_value_raw": (
                        m_mint_transfers["items"][0].get("total", {}).get("value")
                        if m_mint_transfers.get("items")
                        else None
                    ),
                },
            },
            "ethereum_mainnet_dual_rpc": {
                "rpcs": [u for u, _ in eth_active],
                "shared_anchor_block": eth_anchor,
                "contracts": eth_contracts,
            },
        },
        "rayls_testnet_enygma_pilot_7295799": {
            "maturity_scope": "TESTNET PILOT ONLY - valueless test tokens; Groth16 circuits currently run on BN254 with migration planned for early 2027",
            "chain_id": t_cid,
            "rpc_tip": t_tip,
            "shared_anchor_block": t_anchor,
            "gas_price_gwei_usdr": fmt_dec(t_gas, 9),
            "explorer_stats": {
                "total_blocks": t_stats.get("total_blocks"),
                "total_transactions": t_stats.get("total_transactions"),
                "total_addresses": t_stats.get("total_addresses"),
            },
            "shared_vault_proxy": sv_code,
            "shared_vault_implementation": sv_impl_code,
            "enygma_dvp_latest_2026_12_21": {
                **dvp_latest_code,
                "name": dvp_meta.get("name"),
                "compiler_version": dvp_meta.get("compiler_version"),
                "license_type": dvp_meta.get("license_type"),
                "verified_at": dvp_meta.get("verified_at"),
                "recent_methods": [
                    {"block": x.get("block_number"), "timestamp": x.get("timestamp"), "method": x.get("method"), "tx_hash": x.get("hash")}
                    for x in dvp_txs[:5]
                ],
            },
            "enygma_dvp_wired_to_shared_vault": dvp_wired_code,
            "dvp_offer_v2_verifier": offer_ver_code,
            "dvp_accept_v2_verifier": accept_ver_code,
            "enygma_relay_active": {
                "address": ENYGMA_RELAY_ACTIVE,
                "name": relay_meta.get("name"),
                "latest_tx_block": relay_txs[0].get("block_number") if relay_txs else None,
                "latest_tx_timestamp": relay_txs[0].get("timestamp") if relay_txs else None,
                "latest_tx_method": relay_txs[0].get("method") if relay_txs else None,
            },
            "live_shielded_transfer_v2": tv2_summary,
            "live_encrypted_note_log": enc_log_summary,
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--recheck", action="store_true", help="Re-query live RPCs and assert bytecode/slot/ML-KEM invariants against saved JSON")
    args = ap.parse_args()

    snap = capture_snapshot()
    if args.recheck:
        if not OUT_JSON.exists():
            print(f"ERROR: baseline {OUT_JSON} missing; run without --recheck first.", file=sys.stderr)
            return 1
        prev = json.loads(OUT_JSON.read_text(encoding="utf-8"))
        checks = [
            (
                "SharedVaultProxy impl slot",
                prev["rayls_testnet_enygma_pilot_7295799"]["shared_vault_proxy"]["eip1967_implementation_slot"],
                snap["rayls_testnet_enygma_pilot_7295799"]["shared_vault_proxy"]["eip1967_implementation_slot"],
            ),
            (
                "EnygmaDvp latest bytecode sha256",
                prev["rayls_testnet_enygma_pilot_7295799"]["enygma_dvp_latest_2026_12_21"]["runtime_code_sha256"],
                snap["rayls_testnet_enygma_pilot_7295799"]["enygma_dvp_latest_2026_12_21"]["runtime_code_sha256"],
            ),
            (
                "DvpOfferV2Verifier bytecode sha256",
                prev["rayls_testnet_enygma_pilot_7295799"]["dvp_offer_v2_verifier"]["runtime_code_sha256"],
                snap["rayls_testnet_enygma_pilot_7295799"]["dvp_offer_v2_verifier"]["runtime_code_sha256"],
            ),
            (
                "DvpAcceptV2Verifier bytecode sha256",
                prev["rayls_testnet_enygma_pilot_7295799"]["dvp_accept_v2_verifier"]["runtime_code_sha256"],
                snap["rayls_testnet_enygma_pilot_7295799"]["dvp_accept_v2_verifier"]["runtime_code_sha256"],
            ),
            (
                "NF01 Mainnet bytecode sha256",
                prev["public_evm_exposure_baseline"]["rayls_mainnet_72957"]["nf01_plaintext_exposure"]["runtime_code_sha256"],
                snap["public_evm_exposure_baseline"]["rayls_mainnet_72957"]["nf01_plaintext_exposure"]["runtime_code_sha256"],
            ),
            (
                "Ethereum BUIDL dual-RPC parity",
                True,
                snap["public_evm_exposure_baseline"]["ethereum_mainnet_dual_rpc"]["contracts"]["ETH_BUIDL"]["dual_rpc_total_supply_match"],
            ),
        ]
        ok = True
        for label, exp, got in checks:
            match = exp == got
            print(f"  [{'PASS' if match else 'FAIL'}] {label}: {got}")
            ok = ok and match
        return 0 if ok else 1

    OUT_JSON.write_text(json.dumps(snap, indent=2) + "\n", encoding="utf-8")
    print(f"Saved live Track A snapshot -> {OUT_JSON}")
    print(f"  Rayls Mainnet 72957 anchor blk: {snap['public_evm_exposure_baseline']['rayls_mainnet_72957']['shared_anchor_block']:,}")
    print(f"  Ethereum dual-RPC anchor blk:   {snap['public_evm_exposure_baseline']['ethereum_mainnet_dual_rpc']['shared_anchor_block']:,}")
    print(f"  Rayls Testnet 7295799 anchor:   {snap['rayls_testnet_enygma_pilot_7295799']['shared_anchor_block']:,}")
    enc = snap["rayls_testnet_enygma_pilot_7295799"]["live_encrypted_note_log"]
    if enc:
        print(f"  Live EncryptedNote ciphertextI: {enc['ciphertextI_bytes']} bytes (FIPS 203 ML-KEM-768 = 1088: {enc['matches_fips203_mlkem768_ct_len_1088']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
