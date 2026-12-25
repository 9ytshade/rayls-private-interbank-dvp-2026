# Week 5 Evidence Package: Private Interbank DvP & Balance Confidentiality

**Track A Baseline Capture (UTC):** `2026-12-22T10:02:59.887400+00:00`  
**Track A Live Chain 7295799 Census (UTC):** `2026-12-24T18:54:39+00:00` (tip block `30,096,528`)  
**Track B Local Foundry Execution (UTC):** `2026-12-21T18:04:31.974418+00:00`  
**Track C Go ML-KEM-768 Proof (UTC):** `2026-12-24T08:39:05+00:00`  
**Pinned Upstream Contracts Commit:** `raylsnetwork/rayls-sovereign-contracts @ ed8863885c8ed5d5d317d47a34c063907192687a`  
**Pinned Upstream Enygma Go Commit:** `raylsnetwork/Enygma @ a9b06c00cc4076b035c2d9afd5e2ca70b7eae194`

## Track A Summary (Public EVM Exposure + Live Chain 7295799 `RelayedPrivateSwaps` Census)

- **Public Rayls Mainnet (`72957`, block `16,972,102`, Dec 22):** Standard ERC-20 calls expose plaintext `totalSupply = 10,000,000 NF01` on TokenOne `NF01` (`0x36f4...e376`, 6 decimals, `7,395` bytes), `balanceOf()` per holder, and plaintext `Transfer` logs (`tx 0x6299...db27`, block `12,229,473`); gas reads `48 gwei USDr` (`0.001008 USDr` per 21,000-gas transfer).
- **Public Ethereum Mainnet Dual-RPC (`PublicNode` + `MEVBlocker`, block `26,685,212`, Dec 22):** `ETH_BUIDL` (`160,617,407.337549 BUIDL`, 6 decimals) and `ETH_USDY` (`1,097,804,842.914286552238153012 USDY`, 18 decimals, `EIP-1967` impl `0xea0f...7528`, `paused = false`) match across both RPCs (`dual_rpc_total_supply_match: true`) and expose full holder and supply state openly.
- **Rayls Testnet (`7295799`, as of Dec 24, 2026 Enygma Public is currently a testnet pilot using valueless test tokens; separate from Rayls Sovereign Private Network Hubs):**
  - **Exhaustive `RelayedPrivateSwaps` DvP census (`0x6980b68Ba0e43636dEcA7335360A8c2915acdd40`, tip block `30,096,528`, [`enygma_testnet_census_7295799.json`](enygma_testnet_census_7295799.json)):** Active Enygma Public testnet wallet DvP contract (called via relayer `EnygmaRelay` `0x5702...B6c3` submitting transactions for users; invokes `SharedVaultProxy` emitting `CoinLocked`/`CoinUnlocked`). As of tip block `30,096,528`, all `573/573` logs fetched (`exhaustive=True`) include **`93` `Offered`** (`0x8e34...61ec`), **`48` `Settled`** (`0x87bf...6635`, blk `30,034,607`, `2,948,342` gas; only the relayer test `RLS` fee payout appears in Blockscout ERC-20 transfers), and **`10` `Reclaimed`** (`0x2f58...ad48`), leaving `93 - 48 - 10 = 35` offers open/unreclaimed; separately **`2` `Edited`** (`0xe995...7a86`) modified existing offers alongside **`420/420` (`100%`) `EncryptedNote`** logs carrying exact `1,088B` `ciphertextI` and `108B` `ciphertextII`.
  - **`SharedVaultProxy` (`0x9C5A...06c2` -> impl `0x9374...d3f0`, `22,703`B):** `300` most recent logs sampled -> `73/73` (`100%`) `EncryptedNote` emit `1,088B + 108B` alongside `113` `Commitment`, `60` `Nullifier`, `25` `FeePaidOut`, `12` `CoinLocked`, `11` `CoinUnlocked`, `3` `PaidOut`, and `3` `PartialWithdrawal`.
  - **Baseline shielded `transferV2` & `EncryptedNote` (Dec 22):** `EncryptedNote` tx `0xcf7a...c9d5` (`1,088B + 108B`) and `transferV2` tx `0x5771...cbd4` (`token_transfers: null`, `fhe_operations_count: 0`, `10` Groth16 signals, `1,230,740` gas / `0.05907552 USDr`).
  - **Separate unused `EnygmaDvp` deployments:** `0xF8B1...8fD6` (Dec 21, `16` setup/role txs) and `0x7eC5...8996` (Oct 28, `13` setup/role txs) belong to separate deployments not used by the Enygma Public testnet wallet.
  - **Live Multi-Chain EIP-6093 Revert Data & ERC-7984 Encrypted Handle Probe (Dec 24, [`indirect_leaks_and_erc7984.json`](indirect_leaks_and_erc7984.json), `12/12` recheck PASS):**
  - **Ethereum Mainnet Dual-RPC (`PublicNode` + `MEVBlocker`, shared anchor block `26,703,076`):**
    - Live ERC-7984 `cUSDT` (`0xAe02...0c50`, holder `0x7320...20ae`) and `cUSDC` (`0xe978...72B2`, holder `0xeb4f...e29d`) confirm `supportsInterface(0x4958f2a4) = true`, revert on plaintext `balanceOf()`, and return identical non-zero `bytes32` handles across both RPCs (`0x8905...0500` and `0xeb5d...0500`).
    - Simulating an oversized `transfer` on public `RLUSD` (`0x8292...17eD`, a public ERC-20 whose balances are already readable via `balanceOf()`, holder `0x0000...8a90`) returns intentional Final **EIP-6093** `ERC20InsufficientBalance` (`0xe450d38c`), decoding the holder's exact `30,035,665.08897861371134796 RLUSD` balance inside revert bytes across both RPCs. By contrast, `BUIDL` (`"Not enough tokens"`) and `USDY` (`"ERC20: transfer amount exceeds balance"`) revert with `Error(string)` (`0x08c379a0`) without embedding the balance figure.
  - **Rayls Public Chain (`72957`, block `17,139,346`):** Simulating an oversized transfer on TokenOne `NF01` (`0x36f4...e376`, holder `0x9B17...9e10` holding `10,000,000 NF01`) reverts with `CompliantERC20` custom error `0xc92a080d` (`InsufficientUnfrozenBalance`), returning `available = 0` unfrozen units.
- **PQAI roadmap scope (Dec 23, 2026):** Enygma on Rayls Public Chain replaces Groth16 on BN254 with mostly hash-based post-quantum proofs (similar to a STARK, ~130-150 KB) before mainnet launch, and Axyl validators on Public Chain and Sovereign are planned to move from BLS to ML-DSA-44, both with no committed dates.

## Track B Summary (134/134 Local Foundry Checks Passed, 0 Failed, 0 Skipped)

Local Foundry contract checks executed in WSL Ubuntu (`forge 1.8.6`, `cast 1.8.6`) against unmodified upstream `raylsnetwork/rayls-sovereign-contracts @ ed886388` (Enygma Sovereign Private Network Hub contracts). Not a third-party security audit; does not prove Groth16 circuit soundness or live private bank validator runtime behavior.

- **Custom Counterfactual Suite ([`PrivateInterbankDvpChecks.t.sol`](PrivateInterbankDvpChecks.t.sol), `5/5` PASS):**
  - `test_01_EnygmaV1_PedersenBalanceHidingAndHomomorphicConservation` (`4,571,352` gas)
  - `test_02_EnygmaV1_GuardOffVsOn_NullifierReplayProtection` (`1,298,834` gas)
  - `test_03_EnygmaDvpIntegration_GuardOffVsOn_WithdrawBindingAndFreeze` (`3,602,580` gas)
  - `test_04_Dvp_AtomicSwapLifecycleAndStallRecovery` (`17,793,584` gas)
  - `test_05_EnygmaDvpIntegration_VerifierLayoutAndKBounds` (`3,894,647` gas)
- **Upstream Enygma & DvP Unit Suites (`14` suites, `129/129` PASS):** Exported with 14 `cast sig` selectors to [`foundry_private_dvp_checks.json`](foundry_private_dvp_checks.json).

## Track C Summary (6/6 Local Go `ML-KEM-768` Outsider & Auditor Proofs Passed)

Executed in WSL Ubuntu (`go1.27.4`) directly importing Rayls' unmodified upstream Go package `github.com/raylsnetwork/enygma_retail_payments/src/core/auditor` (`HKDF-SHA256`, Enygma Public stack; Enygma Sovereign uses `HKDF-SHA3-256`) pinned at `raylsnetwork/Enygma @ a9b06c00cc4076b035c2d9afd5e2ca70b7eae194` ([`track_c_mlkem_auditor_outsider_test.go`](track_c_mlkem_auditor_outsider_test.go) -> [`mlkem768_outsider_auditor_proof.json`](mlkem768_outsider_auditor_proof.json)):

- `TestTrackC_01_AuditorEscrowRoundTrip`: `1,184B` encapsulation key, `1,088B` `ML-KEM-768` capsule, `92B` `AES-256-GCM` escrow (`12B` nonce + `64B` view seed + `16B` tag); exact seed recovery.
- `TestTrackC_02_OutsiderBankCCannotRecoverViewKey`: Competing outsider Bank C fails with `cipher: message authentication failed`.
- `TestTrackC_03_CiphertextBitFlipAndSwapBlockedByAAD`: Both 1-bit capsule mutation and cross-bank capsule swap fail `AAD=mlKemCt` tag authentication.
- `TestTrackC_04_BilateralDvPNoteWireFormat1088Plus108`: 80-byte structured DvP note produces exact `1,088B` `c1` + `108B` `c2`, matching all `420/420` live `RelayedPrivateSwaps` and `73/73` `SharedVaultProxy` `EncryptedNote` emissions.
- `TestTrackC_05_CounterpartyAndAuditorDecrypt_OutsiderBlocked`: Bank B and Authorized Auditor both recover `2,500,000` cash / Bond `#101`; outsider Bank C fails authentication.
- `TestTrackC_06_AuditorViewKeySeparateFromSpendKey`: Confirms recovered `64B` view seed contains zero spend-key bytes (read-only boundary).

## Reproducing Tracks A, B & C

```bash
python3 evidence/verify_private_dvp_telemetry.py --recheck
python3 evidence/enygma_testnet_census_7295799.py --recheck
python3 evidence/verify_indirect_leaks_and_erc7984.py --recheck
python3 evidence/verify_bundle_ci.py
python3 evidence/run_track_b_private_dvp.py
python3 evidence/run_track_c_mlkem_proof.py
cd evidence && sha256sum -c CHECKSUMS.sha256
```
