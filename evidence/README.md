# Week 5 Evidence Package: Private Interbank DvP & Balance Confidentiality

**Track A Live Telemetry Capture (UTC):** `2026-12-22T10:02:59.887400+00:00`  
**Track B Local Foundry Execution (UTC):** `2026-12-21T18:04:31.974418+00:00`  
**Pinned Upstream Contracts Commit:** `raylsnetwork/rayls-sovereign-contracts @ ed8863885c8ed5d5d317d47a34c063907192687a`

## Track A Summary (Public EVM Balance Exposure vs. Enygma Public Testnet Pilot)

- **Public Rayls Mainnet (`72957`, block `16,972,102`):** Standard `ERC-20` calls expose plaintext `totalSupply = 10,000,000` on TokenOne `NF01` (`0x36f4...e376`, `7,395` bytes), `balanceOf()` per holder, and plaintext `Transfer` logs (`tx 0x6299...db27`, block `12,229,473`); gas reads `48 gwei USDr` (`0.001008 USDr` per 21,000-gas transfer).
- **Public Ethereum Mainnet Dual-RPC (`PublicNode` + `MEVBlocker`, block `26,685,212`):** `ETH_BUIDL` (`160,617,407.337549`) and `ETH_USDY` (`1,097,804,842.914286552238153012`, `EIP-1967` impl `0xea0f...7528`, `paused = false`) match across both RPCs (`dual_rpc_total_supply_match: true`) and expose full holder and supply state openly.
- **Rayls Testnet (`7295799`, block `29,722,766`, TESTNET PILOT ONLY, valueless test tokens):**
  - `SharedVaultProxy` (`0x9C5A...06c2`, `170` bytes) delegates via `EIP-1967` to `SharedVault` (`0x9374...d3f0`, `22,703` bytes).
  - Live `EncryptedNote` log at block `29,718,633` (`2026-12-22T09:25:22Z`, tx `0xcf7a...c9d5`, relayed by `EnygmaRelay` `0x5702...B6c3`) emits `ciphertextI = 1,088 bytes` (matching NIST FIPS 203 `ML-KEM-768` ciphertext length) and `ciphertextII = 108 bytes`. Scope limit: proves encrypted payload emission on-chain, not independent auditor decryption.
  - Live `transferV2` tx `0x5771...cbd4` (block `25,683,008`, method `0xaacd552c`) records `token_transfers: null` (`0` plaintext ERC-20 transfers), `fhe_operations_count: 0`, `10` Groth16 public signals, and `1,230,740` gas (`0.05907552 USDr` receipt fee; Enygma Public relayer bills shielded test RLS).
  - Verified `EnygmaDvp` (`0xF8B1...8fD6`, `23,235` bytes, `solc v0.8.28`, `BSL 1.1`, verified `2026-12-21T15:26:07Z`, governance handoff via `registerVault` `0x38ee...94ae` and `renounceRole` `0x5cfd...28b2`) alongside wired `EnygmaDvp` (`0x7eC5...8996`), `DvpOfferV2Verifier` (`0x95c1...e963`, `4,165` bytes), and `DvpAcceptV2Verifier` (`0x6d1b...561`, `4,048` bytes).

## Track B Summary (134/134 Local Foundry Checks Passed, 0 Failed, 0 Skipped)

These are local Foundry contract checks executed in WSL Ubuntu (`forge 1.8.6`, `cast 1.8.6`) against unmodified upstream `raylsnetwork/rayls-sovereign-contracts @ ed886388`. They are not a third-party security audit, do not prove Groth16 circuit soundness or zero-knowledge privacy, and do not represent live private bank validator runtime telemetry.

- **Custom Counterfactual Suite ([`PrivateInterbankDvpChecks.t.sol`](PrivateInterbankDvpChecks.t.sol), `5/5` PASS):**
  - `test_01_EnygmaV1_PedersenBalanceHidingAndHomomorphicConservation` (`4,571,352` gas)
  - `test_02_EnygmaV1_GuardOffVsOn_NullifierReplayProtection` (`1,298,834` gas)
  - `test_03_EnygmaDvpIntegration_GuardOffVsOn_WithdrawBindingAndFreeze` (`3,602,580` gas)
  - `test_04_Dvp_AtomicSwapLifecycleAndStallRecovery` (`17,793,584` gas)
  - `test_05_EnygmaDvpIntegration_VerifierLayoutAndKBounds` (`3,894,647` gas)
- **Upstream Enygma & DvP Unit Suites (`14` suites, `129/129` PASS):** Full results and 14 `cast sig` custom error selectors exported to [`foundry_private_dvp_checks.json`](foundry_private_dvp_checks.json).

## Reproducing Track A & Track B

```bash
python3 evidence/verify_private_dvp_telemetry.py
python3 evidence/verify_private_dvp_telemetry.py --recheck
python3 evidence/run_track_b_private_dvp.py
cd evidence && sha256sum -c CHECKSUMS.sha256
```
