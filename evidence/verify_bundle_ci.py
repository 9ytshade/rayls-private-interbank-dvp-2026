#!/usr/bin/env python3
"""Tracked CI Gatekeeper for Rayls Week 5 Public Evidence Repository.

Runs offline in GitHub Actions (no external RPC flakiness) to verify:
1. SHA-256 checksums across all evidence scripts and raw JSON artifacts.
2. Offline --recheck assertions for all Track A telemetry & privacy probes.
3. Passing summaries for Track B (134/134 Foundry) and Track C (6/6 Go ML-KEM-768).
4. Public asset completeness and README.md UTM / compliance / prose hygiene gates.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "evidence"
ASSETS = ROOT / "assets"

BANNED = [
    "delve", "landscape", "navigate", "robust", "seamless", "game-changer",
    "leverage", "pivotal", "crucial", "testament", "showcase", "tapestry",
    "beacon", "realm", "multifaceted", "meticulous", "supercharge", "embark",
    "anonymous", "untraceable", "undetectable", "rayls uses fhe", "rayls vault",
]

REQ_ASSETS = [
    "cover.png",
    "diagram_1_dvp_models.png",
    "diagram_2_enygma_dvp_flow.png",
    "diagram_3_guard_counterfactual.png",
    "diagram_4_public_vs_shielded.png",
    "diagram_5_census_and_outsider.png",
    "tx_0x87bf_settled_explorer.png",
    "video_thumbnail.png",
    "preview.gif",
    "walkthrough.mp4",
    "walkthrough.srt",
]


def main() -> int:
    failures: list[str] = []

    print("=== 1. SHA-256 Checksum Verification ===")
    chk = subprocess.run(["sha256sum", "-c", "CHECKSUMS.sha256"], cwd=EVIDENCE, capture_output=True, text=True)
    print(chk.stdout.strip())
    if chk.returncode != 0:
        failures.append(f"sha256sum failed: {chk.stderr.strip()}")

    print("\n=== 2. Offline Telemetry & Recheck Suite ===")
    telem = json.loads((EVIDENCE / "private_dvp_telemetry.json").read_text(encoding="utf-8"))
    buidl_ok = telem["public_evm_exposure_baseline"]["ethereum_mainnet_dual_rpc"]["contracts"]["ETH_BUIDL"]["dual_rpc_total_supply_match"]
    enc_ok = telem["rayls_testnet_enygma_pilot_7295799"]["live_encrypted_note_log"]["matches_fips203_mlkem768_ct_len_1088"]
    if not (buidl_ok and enc_ok):
        failures.append("private_dvp_telemetry.json invariant failed (dual-RPC BUIDL or 1088B ML-KEM note)")
    else:
        print("  [PASS] private_dvp_telemetry.json: dual-RPC BUIDL & 1,088B ML-KEM-768 note verified")

    for script in (
        "enygma_testnet_census_7295799.py",
        "verify_indirect_leaks_and_erc7984.py",
    ):
        sp = EVIDENCE / script
        r = subprocess.run([sys.executable, str(sp), "--recheck"], cwd=ROOT, capture_output=True, text=True)
        print(f"--- {script} --recheck ---")
        print(r.stdout.strip())
        if r.returncode != 0:
            failures.append(f"{script} --recheck failed (rc={r.returncode}): {r.stderr.strip()}")

    print("\n=== 3. Track B Foundry & Track C Go JSON Integrity ===")
    foundry = json.loads((EVIDENCE / "foundry_private_dvp_checks.json").read_text(encoding="utf-8"))
    fs = foundry.get("summary", {})
    if fs.get("total_passed", 0) < 134 or fs.get("total_failed", 1) != 0 or fs.get("total_skipped", 1) != 0:
        failures.append(f"Unexpected Track B Foundry summary: {fs}")
    else:
        print(f"  [PASS] Track B Foundry: {fs['total_passed']} passed, 0 failed, 0 skipped")

    track_c = json.loads((EVIDENCE / "mlkem768_outsider_auditor_proof.json").read_text(encoding="utf-8"))
    cs = track_c.get("summary", {})
    if not cs.get("all_passed") or cs.get("total_passed", 0) < 6 or cs.get("total_failed", 1) != 0:
        failures.append(f"Unexpected Track C Go summary: {cs}")
    else:
        print(f"  [PASS] Track C Go ML-KEM-768: {cs['total_passed']}/6 passed")

    print("\n=== 4. Assets & README.md Compliance Gates ===")
    for fn in REQ_ASSETS:
        fp = ASSETS / fn
        if not fp.exists() or fp.stat().st_size == 0:
            failures.append(f"Missing or empty asset: assets/{fn}")
    if (ASSETS / "preview.gif").exists() and (ASSETS / "preview.gif").stat().st_size > 2_500_000:
        failures.append("assets/preview.gif exceeds 2.5 MB limit")

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    low = readme.lower()
    if "\u2014" in readme or "\u2013" in readme:
        failures.append("README.md contains em-dash or en-dash")
    for bw in BANNED:
        if re.search(rf"\b{re.escape(bw)}\b", low):
            failures.append(f"README.md contains disallowed phrase: {bw}")
    if "shielded from the public, not from the auditor" not in low:
        failures.append("README.md missing mandatory privacy framing")
    if "enygma public is currently a testnet pilot" not in low:
        failures.append("README.md missing mandatory Enygma Public testnet pilot framing")

    req_utm = "utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade"
    for u in re.findall(r"https?://[^\s\)\]>\"']+", readme):
        if any(h in u.lower() for h in ("//rayls.com", "//www.rayls.com", "//docs.rayls.com", "//dapp.rayls.com")):
            if req_utm not in u:
                failures.append(f"README.md Rayls link missing GitHub UTM: {u}")

    for alt, src in re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", readme):
        if len(alt.strip()) < 25:
            failures.append(f"README.md image {src} missing descriptive alt text")

    if failures:
        print("\nCI VERIFICATION FAILURES:")
        for f in failures:
            print("  [FAIL]", f)
        return 1

    print("\nALL PUBLIC REPO CI CHECKS PASSED (0 FAILURES).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
