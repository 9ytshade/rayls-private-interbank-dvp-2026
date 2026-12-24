# Week 5 Evidence Package: Private Interbank DvP & Balance Confidentiality

**Track A Baseline Capture (UTC):** `2026-12-22T10:02:59.887400+00:00`  
**Track A Live Chain 7295799 Census (UTC):** `2026-12-24T08:36:40.375932+00:00`  
**Track B Local Foundry Execution (UTC):** `2026-12-21T18:04:31.974418+00:00`  
**Track C Go ML-KEM-768 Proof (UTC):** `2026-12-24T08:39:05+00:00`  
**Pinned Upstream Contracts Commit:** `raylsnetwork/rayls-sovereign-contracts @ ed8863885c8ed5d5d317d47a34c063907192687a`  
**Pinned Upstream Enygma Go Commit:** `raylsnetwork/Enygma @ a9b06c00cc4076b035c2d9afd5e2ca70b7eae194`

## Track A Summary (Public EVM Exposure + Live Chain 7295799 Census)

- **Public Rayls Mainnet (`72957`, block `16,972,102`, Dec 22):** Standard ERC-20 calls expose plaintext `totalSupply = 10,000,000` on TokenOne `NF01` (`0x36f4...e376`, `7,395` bytes), `balanceOf()` per holder, and plaintext `Transfer` logs (`tx 0x6299...db27`, block `12,229,473`); gas reads `48 gwei USDr` (`0.001008 USDr` per 21,000-gas transfer).
- **Public Ethereum Mainnet Dual-RPC (`PublicNode` + `MEVBlocker`, block `26,685,212`, Dec 22):** `ETH_BUIDL` (`160,617,407.337549`) and `ETH_USDY` (`1,097,804,842.914286552238153012`, `EIP-1967` impl `0xea0f...7528`, `paused = false`) match across both RPCs (`dual_rpc_total_supply_match: true`) and expose full holder and supply state openly.
- **Rayls Testnet (`7295799`, TESTNET PILOT ONLY, valueless test tokens):**
  - Baseline capture (Dec 22, block `29,722,766`): `SharedVaultProxy` (`0x9C5A...06c2`, `170`B) -> `SharedVault` (`0x9374...d3f0`, `22,703`B); live `EncryptedNote` tx `0xcf7a...c9d5` (`ciphertextI = 1,088`B, `ciphertextII = 108`B); live `transferV2` tx `0x5771...cbd4` (`token_transfers: null`, `fhe_operations_count: 0`, `10` Groth16 signals, `1,230,740` gas / `0.05907552 USDr`).
  - Live Dec 24 activity census (block `30,028,827`, [`enygma_testnet_census_7295799.json`](enygma_testnet_census_7295799.json)): Sampled `300` most recent `SharedVaultProxy` logs (`blocks 29,700,670..30,007,073`): `71/71` (`100%`) `EncryptedNote` emissions carry exact `1,088B` `ciphertextI` and `108B` `ciphertextII`, alongside `111` `Commitment`, `63` `Nullifier`, `27` `FeePaidOut`, `11` `CoinLocked`, `11` `CoinUnlocked`, `3` `PaidOut`, and `3` `PartialWithdrawal` events (latest `EncryptedNote` tx `0x17cb...8f57` at block `30,007,073`).
  - `EnygmaRelay` (`0x5702...B6c3`): `1,188` total transactions (`200/200` sampled `ok`: `176` `relay`, `24` `forward`, `0/200` plaintext ERC-20 `token_transfers`).
  - Exhaustive `EnygmaDvp` histories: `0xF8B1...8fD6` (`16/16` txs `ok`: `deploy`, `initializeDvp`, `7` `registerNewVerificationKey`, `3` `registerVault`, `2` `grantRole`, `2` `renounceRole`) and `0x7eC5...8996` (`13/13` txs `ok`: setup + governance handoff), with `0` live swap calls recorded on either `EnygmaDvp` address yet as of block `30,028,827`.

## Track B Summary (134/134 Local Foundry Checks Passed, 0 Failed, 0 Skipped)

Local Foundry contract checks executed in WSL Ubuntu (`forge 1.8.6`, `cast 1.8.6`) against unmodified upstream `raylsnetwork/rayls-sovereign-contracts @ ed886388`. Not a third-party security audit; does not prove Groth16 circuit soundness or live private bank validator runtime behavior.

- **Custom Counterfactual Suite ([`PrivateInterbankDvpChecks.t.sol`](PrivateInterbankDvpChecks.t.sol), `5/5` PASS):**
  - `test_01_EnygmaV1_PedersenBalanceHidingAndHomomorphicConservation` (`4,571,352` gas)
  - `test_02_EnygmaV1_GuardOffVsOn_NullifierReplayProtection` (`1,298,834` gas)
  - `test_03_EnygmaDvpIntegration_GuardOffVsOn_WithdrawBindingAndFreeze` (`3,602,580` gas)
  - `test_04_Dvp_AtomicSwapLifecycleAndStallRecovery` (`17,793,584` gas)
  - `test_05_EnygmaDvpIntegration_VerifierLayoutAndKBounds` (`3,894,647` gas)
- **Upstream Enygma & DvP Unit Suites (`14` suites, `129/129` PASS):** Exported with 14 `cast sig` selectors to [`foundry_private_dvp_checks.json`](foundry_private_dvp_checks.json).

## Track C Summary (6/6 Local Go `ML-KEM-768` Outsider & Auditor Proofs Passed)

Executed in WSL Ubuntu (`go1.27.4`) directly importing Rayls' unmodified upstream Go package `github.com/raylsnetwork/enygma_retail_payments/src/core/auditor` pinned at `raylsnetwork/Enygma @ a9b06c00cc4076b035c2d9afd5e2ca70b7eae194` ([`track_c_mlkem_auditor_outsider_test.go`](track_c_mlkem_auditor_outsider_test.go) -> [`mlkem768_outsider_auditor_proof.json`](mlkem768_outsider_auditor_proof.json)):

- `TestTrackC_01_AuditorEscrowRoundTrip`: `1,184B` encapsulation key, `1,088B` `ML-KEM-768` capsule, `92B` `AES-256-GCM` escrow (`12B` nonce + `64B` view seed + `16B` tag); exact seed recovery.
- `TestTrackC_02_OutsiderBankCCannotRecoverViewKey`: Competing outsider Bank C fails with `cipher: message authentication failed`.
- `TestTrackC_03_CiphertextBitFlipAndSwapBlockedByAAD`: Both 1-bit capsule mutation and cross-bank capsule swap fail `AAD=mlKemCt` tag authentication.
- `TestTrackC_04_BilateralDvPNoteWireFormat1088Plus108`: 80-byte structured DvP note produces exact `1,088B` `c1` + `108B` `c2`, matching all `71/71` live `7295799` `EncryptedNote` emissions.
- `TestTrackC_05_CounterpartyAndAuditorDecrypt_OutsiderBlocked`: Bank B and Authorized Auditor both recover `2,500,000` cash / Bond `#101`; outsider Bank C fails authentication.
- `TestTrackC_06_AuditorViewKeySeparateFromSpendKey`: Confirms recovered `64B` view seed contains zero spend-key bytes (read-only boundary).

## Reproducing Tracks A, B & C

```bash
python3 evidence/verify_private_dvp_telemetry.py --recheck
python3 evidence/enygma_testnet_census_7295799.py --recheck
python3 evidence/run_track_b_private_dvp.py
python3 evidence/run_track_c_mlkem_proof.py
cd evidence && sha256sum -c CHECKSUMS.sha256
```
