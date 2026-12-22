#!/usr/bin/env python3
"""Track B Reproducible Foundry Runner & JSON Exporter (WSL Ubuntu).

Runs local Foundry counterfactual checks (PrivateInterbankDvpChecks.t.sol) plus
14 unmodified upstream Enygma & DvP test suites against pinned
raylsnetwork/rayls-sovereign-contracts @ ed8863885c8ed5d5d317d47a34c063907192687a.

Exports evidence/foundry_private_dvp_checks.json.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

EVIDENCE_DIR = Path(__file__).resolve().parent
CUSTOM_TEST_SRC = EVIDENCE_DIR / "PrivateInterbankDvpChecks.t.sol"
OUT_JSON = EVIDENCE_DIR / "foundry_private_dvp_checks.json"

WORK_ROOT = Path.home() / "w5_audit"
UPSTREAM_DIR = WORK_ROOT / "rayls-sovereign-contracts"
TARGET_COMMIT = "ed8863885c8ed5d5d317d47a34c063907192687a"
UPSTREAM_URL = "https://github.com/raylsnetwork/rayls-sovereign-contracts.git"

SUITES = [
    ("PrivateInterbankDvpChecks_Custom", "src/test/unit/security/PrivateInterbankDvpChecks.t.sol"),
    ("EnygmaV1_NullifierReplay", "src/test/unit/security/EnygmaV1_NullifierReplay.t.sol"),
    ("EnygmaDvpIntegration_WithdrawBinding", "src/test/unit/enygma/EnygmaDvpIntegration_WithdrawBinding.t.sol"),
    ("EnygmaDvpIntegration_DepositInput", "src/test/unit/enygma/EnygmaDvpIntegration_DepositInput.t.sol"),
    ("EnygmaDvpIntegration_ConsolidateFunds", "src/test/unit/enygma/EnygmaDvpIntegration_ConsolidateFunds.t.sol"),
    ("EnygmaDvpIntegration_VerifierAbi", "src/test/unit/enygma/EnygmaDvpIntegration_VerifierAbi.t.sol"),
    ("EnygmaDvpIntegration_AccessControl", "src/test/unit/enygma/EnygmaDvpIntegration_AccessControl.t.sol"),
    ("RaylsEnygmaHandler_Idempotency", "src/test/unit/enygma/RaylsEnygmaHandler_Idempotency.t.sol"),
    ("RaylsEnygmaHandler_ZeroAmount", "src/test/unit/enygma/RaylsEnygmaHandler_ZeroAmount.t.sol"),
    ("EnygmaFactorySettings_AccessControl", "src/test/unit/enygma/EnygmaFactorySettings_AccessControl.t.sol"),
    ("EnygmaTeleport_AccessControl", "src/test/unit/enygma/EnygmaTeleport_AccessControl.t.sol"),
    ("Dvp_CheckAndRegisterChallenge_AccessControl", "src/test/unit/atomic/Dvp_CheckAndRegisterChallenge_AccessControl.t.sol"),
    ("Dvp_MixFundsERC1155_AccessControl", "src/test/unit/atomic/Dvp_MixFundsERC1155_AccessControl.t.sol"),
    ("Dvp_RegisterBroker_AccessControl", "src/test/unit/atomic/Dvp_RegisterBroker_AccessControl.t.sol"),
    ("F17_Dvp_GlobalRoleGrant_CrossContractLeak", "src/test/unit/security/F17_Dvp_GlobalRoleGrant_CrossContractLeak.t.sol"),
]

ERROR_SIGS = [
    "EnygmaDvpIntegration__PaymentCommitmentMismatch()",
    "EnygmaDvpIntegration__ZeroPaymentCommitment()",
    "EnygmaDvpIntegration__ZeroHashCommitment()",
    "EnygmaDvpIntegration__EmptyPublicSignals()",
    "EnygmaDvpIntegration__TokenFrozen()",
    "EnygmaDvpIntegration__UnsupportedK(uint8)",
    "EnygmaDvpIntegration__VerifierNotSet(uint8)",
    "EnygmaDvpIntegration__InvalidPublicSignalLength(uint256)",
    "Dvp__SwapAlreadyExists()",
    "Dvp__SwapNotFound()",
    "Dvp__SwapNotPending()",
    "Dvp__SwapNotExpired()",
    "Dvp__InvalidPassphrase()",
    "Dvp__InvalidRevertCommitment()",
]


def run_cmd(cmd: list[str], cwd: Path | None = None) -> tuple[int, str, str]:
    env = os.environ.copy()
    env["PATH"] = f"{Path.home()}/.foundry/bin:{Path.home()}/.local/bin:" + env.get("PATH", "")
    res = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    return res.returncode, res.stdout, res.stderr


def cast_sig(sig: str) -> str:
    rc, out, err = run_cmd(["cast", "sig", sig])
    if rc == 0 and out.strip().startswith("0x"):
        return out.strip()
    raise RuntimeError(f"cast sig failed for {sig}: {err}")


def parse_forge_json(raw_stdout: str) -> dict:
    start = raw_stdout.find("{")
    if start == -1:
        raise ValueError(f"No JSON found in forge output: {raw_stdout[:400]}")
    return json.loads(raw_stdout[start:])


def summarize_forge_json(parsed: dict) -> dict:
    suite_summary = {}
    for contract_key, contract_data in parsed.items():
        test_results = {}
        passed = failed = skipped = 0
        for tname, tinfo in contract_data.get("test_results", {}).items():
            status = tinfo.get("status")
            if status == "Success":
                passed += 1
            elif status == "Skipped":
                skipped += 1
            else:
                failed += 1
            gas = None
            kind = tinfo.get("kind", {})
            if isinstance(kind, dict) and "Unit" in kind:
                gas = kind["Unit"].get("gas")
            test_results[tname] = {
                "status": status,
                "gas": gas,
                "reason": tinfo.get("reason"),
            }
        suite_summary[contract_key] = {
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "tests": test_results,
        }
    return suite_summary


def ensure_upstream_repo() -> str:
    if not UPSTREAM_DIR.exists():
        UPSTREAM_DIR.mkdir(parents=True)
        run_cmd(["git", "init"], cwd=UPSTREAM_DIR)
        run_cmd(["git", "remote", "add", "origin", UPSTREAM_URL], cwd=UPSTREAM_DIR)
    rc, head_out, _ = run_cmd(["git", "rev-parse", "HEAD"], cwd=UPSTREAM_DIR)
    if rc != 0 or head_out.strip() != TARGET_COMMIT:
        rc, _, err = run_cmd(["git", "fetch", "--depth", "1", "origin", TARGET_COMMIT], cwd=UPSTREAM_DIR)
        if rc != 0:
            raise RuntimeError(f"Failed to fetch pinned commit {TARGET_COMMIT}: {err}")
        rc, _, err = run_cmd(["git", "checkout", "--detach", "FETCH_HEAD"], cwd=UPSTREAM_DIR)
        if rc != 0:
            raise RuntimeError(f"Failed to checkout pinned commit {TARGET_COMMIT}: {err}")
        rc, head_out, _ = run_cmd(["git", "rev-parse", "HEAD"], cwd=UPSTREAM_DIR)
    head_sha = head_out.strip()
    if head_sha != TARGET_COMMIT:
        raise RuntimeError(f"Expected {TARGET_COMMIT}, got {head_sha}")
    return head_sha


def main() -> int:
    head_sha = ensure_upstream_repo()
    dest_test = UPSTREAM_DIR / "src" / "test" / "unit" / "security" / "PrivateInterbankDvpChecks.t.sol"
    shutil.copy2(CUSTOM_TEST_SRC, dest_test)

    _, forge_ver, _ = run_cmd(["forge", "--version"])
    _, cast_ver, _ = run_cmd(["cast", "--version"])

    suite_results = {}
    total_passed = total_failed = total_skipped = 0

    for label, path in SUITES:
        rc, out, err = run_cmd(["forge", "test", "--match-path", path, "--json"], cwd=UPSTREAM_DIR)
        if rc != 0:
            print(f"[FAIL] {label} ({path})\nSTDOUT:\n{out}\nSTDERR:\n{err}")
            return 1
        contracts = summarize_forge_json(parse_forge_json(out))
        for cinfo in contracts.values():
            total_passed += cinfo["passed"]
            total_failed += cinfo["failed"]
            total_skipped += cinfo["skipped"]
        suite_results[label] = {
            "exit_code": rc,
            "path": path,
            "contracts": contracts,
        }

    _, custom_trace, _ = run_cmd(
        ["forge", "test", "--match-path", "src/test/unit/security/PrivateInterbankDvpChecks.t.sol", "-vv"],
        cwd=UPSTREAM_DIR,
    )

    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "track": "Track B - Local Foundry Private Interbank DvP Counterfactual Checks",
        "scope_disclaimer": (
            "These are local Foundry contract checks executed against unmodified upstream "
            f"raylsnetwork/rayls-sovereign-contracts at commit {TARGET_COMMIT}. They verify Solidity state "
            "transitions, Baby Jubjub Pedersen commitment conservation, nullifier replay guards, withdraw payment "
            "binding, freeze controls, and DvP swap lifecycle semantics locally with stub verifiers. They are not "
            "a third-party security audit, do not prove Groth16 circuit soundness or zero-knowledge privacy, and "
            "do not represent live production bank validator telemetry."
        ),
        "pinned_upstream_commit": head_sha,
        "custom_test_sha256": hashlib.sha256(CUSTOM_TEST_SRC.read_bytes()).hexdigest(),
        "toolchain": {
            "forge_version": forge_ver.strip().splitlines()[0] if forge_ver else "",
            "cast_version": cast_ver.strip().splitlines()[0] if cast_ver else "",
        },
        "summary": {
            "suites_executed": len(SUITES),
            "total_passed": total_passed,
            "total_failed": total_failed,
            "total_skipped": total_skipped,
        },
        "custom_error_selectors": {sig: cast_sig(sig) for sig in ERROR_SIGS},
        "suites": suite_results,
        "custom_suite_trace": custom_trace,
    }

    OUT_JSON.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"TRACK B COMPLETE: {total_passed}/{total_passed + total_failed + total_skipped} passed "
          f"(failed={total_failed}, skipped={total_skipped}) -> {OUT_JSON}")
    return 0 if (total_failed == 0 and total_skipped == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
