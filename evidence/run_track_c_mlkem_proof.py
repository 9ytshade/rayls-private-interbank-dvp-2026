#!/usr/bin/env python3
"""Week 5 Track C Runner: Execute Go ML-KEM-768 Outsider & Auditor Proof against Rayls Enygma @ a9b06c0.

Copies unmodified upstream ~/rayls_src/Enygma/enygma_retail_payments/src into an isolated
working directory ~/w5_audit/enygma_auditor_test, drops in track_c_mlkem_auditor_outsider_test.go,
runs `go test -v -count=1 ./core/auditor`, and saves structured results to
evidence/mlkem768_outsider_auditor_proof.json.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
TEST_SRC = ROOT / "track_c_mlkem_auditor_outsider_test.go"
OUT_JSON = ROOT / "mlkem768_outsider_auditor_proof.json"

UPSTREAM_REPO = Path.home() / "rayls_src" / "Enygma"
UPSTREAM_MOD = UPSTREAM_REPO / "enygma_retail_payments" / "src"
ISOLATED_MOD = Path.home() / "w5_audit" / "enygma_auditor_test"


def find_go_bin() -> str:
    for cand in [
        Path.home() / ".local" / "go" / "bin" / "go",
        Path("/usr/local/go/bin/go"),
        Path("/usr/bin/go"),
    ]:
        if cand.exists():
            return str(cand)
    return "go"


def main() -> int:
    go_bin = find_go_bin()
    go_ver = subprocess.check_output([go_bin, "version"], text=True).strip()
    commit_sha = subprocess.check_output(
        ["git", "-C", str(UPSTREAM_REPO), "rev-parse", "HEAD"], text=True
    ).strip()

    if ISOLATED_MOD.exists():
        shutil.rmtree(ISOLATED_MOD)
    shutil.copytree(UPSTREAM_MOD, ISOLATED_MOD)
    shutil.copy2(TEST_SRC, ISOLATED_MOD / "core" / "auditor" / TEST_SRC.name)

    env = os.environ.copy()
    env["PATH"] = f"{Path(go_bin).parent}:{env.get('PATH', '')}"

    proc = subprocess.run(
        [go_bin, "test", "-v", "-count=1", "-run", "TestTrackC_", "./core/auditor"],
        cwd=ISOLATED_MOD,
        env=env,
        capture_output=True,
        text=True,
    )
    out = proc.stdout + "\n" + proc.stderr
    if proc.returncode != 0:
        print(out)
        raise SystemExit(proc.returncode)

    passed = re.findall(r"--- PASS:\s+(TestTrackC_\S+)\s+\(([^)]+)\)", out)
    failed = re.findall(r"--- FAIL:\s+(TestTrackC_\S+)", out)
    metrics: dict[str, Any] = {}
    for line in out.splitlines():
        m = re.search(r"TRACK_C_METRIC\s+(\S+)\s+(\{.*\})", line)
        if m:
            metrics[m.group(1)] = json.loads(m.group(2))

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "go_version": go_ver,
        "upstream_repository": "https://github.com/raylsnetwork/Enygma",
        "pinned_commit_sha": commit_sha,
        "tested_upstream_package": "github.com/raylsnetwork/enygma_retail_payments/src/core/auditor",
        "scope_disclaimer": (
            "Local cryptographic verification importing Rayls' unmodified upstream Go auditor package "
            "(crypto/mlkem NIST FIPS 203 + HKDF-SHA256 + AES-256-GCM with AAD=mlKemCt) using freshly generated keys. "
            "Proves the documented ML-KEM-768 wire format (1,088B + 108B) and outsider rejection locally; "
            "does not decrypt live third-party testnet users' keys and is not a third-party security audit."
        ),
        "summary": {
            "total_passed": len(passed),
            "total_failed": len(failed),
            "all_passed": len(failed) == 0 and len(passed) == 6,
        },
        "tests": [
            {
                "name": name,
                "status": "PASS",
                "duration": dur,
                "metrics": metrics.get(name, {}),
            }
            for name, dur in passed
        ],
    }

    OUT_JSON.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Saved Track C proof to {OUT_JSON}")
    print(f"  Go: {go_ver} | Commit: {commit_sha[:12]} | Passed: {len(passed)}/6 | Failed: {len(failed)}")
    for t in report["tests"]:
        print(f"  [PASS] {t['name']} ({t['duration']}) -> {t['metrics']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
