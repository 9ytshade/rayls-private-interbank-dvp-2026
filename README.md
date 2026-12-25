# How can two banks settle tokenized assets on-chain without revealing their balances to each other?

[![GitHub Actions automated verification status badge for Week 5 evidence bundle](https://github.com/9ytshade/rayls-private-interbank-dvp-2026/actions/workflows/verify.yml/badge.svg)](https://github.com/9ytshade/rayls-private-interbank-dvp-2026/actions/workflows/verify.yml)

Two banks can settle tokenized assets on-chain without revealing their balances by keeping internal ledgers private and clearing bilateral trades with cryptographic commitments, stakeholder views, gated Validiums, FHE, or hardware enclaves instead of public balances. On Rayls, as of December 24, 2026, Enygma Private DvP settles Enygma tokens against ERC-721 or fungible ERC-1155 atomically on a Private Network Hub without FHE; I compare it with six other designs below.

I checked the design against official docs, dual-RPC live reads on Ethereum and Rayls, and local Solidity and Go tests. Scripts, raw JSON outputs, SHA-256 checksums, and GitHub Actions verification live in [`evidence/`](evidence/README.md): December 22 dual-RPC `totalSupply` and mint reads, a December 24 dual-RPC Ethereum EIP-6093 revert-leak and ERC-7984 encrypted-handle probe, an exhaustive December 24 Chain 7295799 `RelayedPrivateSwaps` census (93 offers, 48 settlements, 10 reclaims, 2 edits, 35 open/unreclaimed, and 420/420 encrypted notes at 1,088B + 108B), 134/134 local Foundry checks on pinned `raylsnetwork/rayls-sovereign-contracts` (`ed886388`), and 6/6 local Go `crypto/mlkem` outsider-vs-auditor checks importing Enygma Public's `raylsnetwork/Enygma` (`a9b06c00`) auditor package.

![Cover summary of seven private interbank DvP architectures, live Ethereum and Rayls reads, 134 Foundry checks, and 6 Go ML-KEM-768 checks](assets/cover.png)

> **Video Walkthrough & Preview:**  
> ![Animated preview of the 76-second private interbank DvP explainer video](assets/preview.gif)  
> Full mobile-first video explainer: [`assets/walkthrough.mp4`](assets/walkthrough.mp4) | Captions: [`assets/walkthrough.srt`](assets/walkthrough.srt)

---

## Seven institutional private DvP architectures (as of December 24, 2026)

| Platform / Stack | Balance-Hiding Mechanism | VM / Contract Model | Auditor / Oversight Boundary | Verified Stage & Primary Sources | Trade-Offs |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Canton Network** | Sub-transaction encrypted stakeholder views (no global state replication) | Non-EVM natively (Daml) | Party-hosted validators; synchronizer sees encrypted blobs & routing metadata | **Live Commercial:** [Broadridge DLR](https://www.broadridge.com/press-release/2026/broadridges-distributed-ledger-repo-processes-7-point-6-trillion-in-october) ($7.6T Oct 2026), [DTCC](https://www.dtcc.com/press-releases/2026/dtcc-tokenization-service-goes-live) live Oct 28, 2026 ([Canton Privacy Model](https://docs.canton.network/appdev/deep-dives/privacy-model)) | Requires Daml stack outside native EVM |
| **Hyperledger Besu + LFDT Paladin** | Sidecar privacy domains (Zeto ZK UTXOs, Noto notary tokens, Pente private EVM) | EVM (Solidity + Apache 2.0 sidecar) | Domain-specific endorsement / notary / privacy group membership | **Active Enterprise OSS:** Replaces Tessera ([Paladin Overview](https://lfdt-paladin.github.io/paladin/head/architecture/overview/)); Kaleido Noto/Pente supported [BIS Project Agorá](https://www.bis.org/about/bisih/topics/fmis/agora.htm) July 2026 RVT (28 institutions, ~CHF 800,000) | Consortium nodes must operate sidecar channels |
| **ZKsync Prividium (Commander, Ledger, Connect)** | Off-chain Validium + OIDC/SIWE gated RPCs + Prividium Connect atomic cross-chain ZK settlement | EVM (ZK Stack) | Operator controls off-chain DB; ZK validity proofs verify transitions on L1 | **Live Suite / Pilots:** [ZKsync Prividium](https://zksync.io/prividium) (Connect Nov 2026, Cari Network), [Deutsche Bank DAMA 2](https://ethereuminstitutional.org/deployments/deutsche-bank-dama-2-prividium) ([Prividium Docs](https://docs.zksync.io/zk-stack/prividium/overview)) | Deployment operator observes internal state DB |
| **Zama (ERC-7984)** | Fully Homomorphic Encryption (FHE) coprocessors over `bytes32` handles | EVM (Solidity, Draft ERC-7984 `0x4958f2a4`) | Programmable ACLs; wallet addresses stay public on-chain | **Live Tokens / Draft Standard:** Verified live `cUSDT` / `cUSDC` handles; [EIP-7984](https://eips.ethereum.org/EIPS/eip-7984), [Zama Litepaper](https://docs.zama.org/protocol/zama-protocol-litepaper) | FHE coprocessor overhead; wallet addresses remain public |
| **Aztec Network** | Client-side ZK encrypted UTXO notes inside PXE + global nullifier trees | Non-EVM (Noir / Aztec.nr, AVM) | User-controlled note decryption; no network-wide viewing key by default | **Testnet / L2 Dev:** [Aztec Documentation](https://docs.aztec.network/) | Non-EVM; no network-wide viewing key by default |
| **Chainlink Privacy Standard** | Confidential Workflows (CRE) inside hardware Trusted Execution Environments (TEEs) | Cross-chain middleware + oracle network | Enclave-attestation policy gates hiding balances and amounts across chains | **Enterprise Middleware:** [Chainlink Privacy](https://chain.link/privacy) | Relies on TEE hardware attestation & side-channel defense |
| **Rayls (Sovereign + Enygma DvP)** | Firewall Rayls Sovereign + Baby Jubjub Pedersen cash + Poseidon UTXO DvP + ML-KEM-768 | EVM (Solidity, Axyl / Reth Sovereign, Besu Hub) | Operator can read Hub transfers without spending (see [Auditing Docs](https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade)) | **Production / Pilot / Testnet:** 4 Privacy Nodes as of Dec 16, 2026 ([Portal](https://dapp.rayls.com/transparency?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade): Caixa, [Núclea](https://www.rayls.com/case-studies/nuclea?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade), Nimofast, [XP Inc.](https://www.rayls.com/blog/xp-launches-usdxp-stablecoin-on-rayls-infrastructure?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade)); [Drex](https://www.rayls.com/case-studies/banco-central-do-brasil?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade) & [Project EPIC](https://www.rayls.com/blog/rayls-selected-to-participate-in-kinexys-by-j-p-morgans-project?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade) pilots; Private Network DvP in current release (two-bank prod case study not published yet); [Enygma Public testnet pilot](https://www.rayls.com/blog/rayls-enygma-public-testnet-pilot?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade) | Live today: Enygma to ERC-721 & fungible ERC-1155 (no PvP); Public Chain moves off BN254 to hash-based proofs pre-mainnet ([PQAI Roadmap](https://www.rayls.com/blog/rayls-post-quantum-roadmap?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade)) |

![Seven institutional privacy architectures compared by balance-hiding mechanism, VM stack, auditor boundary, and trade-offs](assets/diagram_1_dvp_models.png)

---

## Why blocking `balanceOf()` alone fails & how Rayls Enygma Sovereign settles private DvP

Even if an RPC proxy blocks `balanceOf()`, standard [EIP-6093](https://eips.ethereum.org/EIPS/eip-6093) custom error `ERC20InsufficientBalance` (`0xe450d38c`) returns the sender's exact balance inside failed-trade revert bytes (verified live on Ethereum `RLUSD` below). Similarly, just-in-time single-bank minting on a shared Hub or clustered swap timeouts can leak sizing or liquidity stress.

Rayls keeps intra-bank accounts on each bank's firewall-hosted Rayls Sovereign chain (0 gas) and coordinates cross-bank settlement on the Private Network Hub via two cryptographic state models ([How Enygma Works](https://docs.rayls.com/docs/how-enygma-works?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade); [Cryptographic Foundations](https://docs.rayls.com/docs/cryptographic-foundations-of-enygma?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade)):

1. Cross-Bank Cash (`EnygmaV1.sol`): Account-based Baby Jubjub Pedersen commitments (`C = v*G + r*H`). `getBalanceFinalised(chainId)` returns curve point `(x, y)`, updating across participant sets `k = 2..6` (up to 1,000 batched client transfers per block in [Rayls I, ePrint 2025/1639](https://eprint.iacr.org/2025/1639); 408 ms transfer proof benchmark in [Rayls II, ePrint 2025/1638](https://eprint.iacr.org/2025/1638), cited on [Enygma Sovereign](https://www.rayls.com/products/enygma-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade)).
2. Atomic DvP Vaults (`Dvp.sol` + CoinVaults): Poseidon-commitment UTXO coins (`C = H(pk_spend, salt, amount, token_id)`) in Merkle trees spent via nullifiers. `initiateSwap` locks the initiator's input nullifier with a 5h-14d validity window (2-day default), a pre-committed `revertCommitment`, and swap terms encrypted via post-quantum ML-KEM-768 (FIPS 203) + HKDF-SHA3-256 (Enygma Sovereign; Enygma Public uses HKDF-SHA256 in its separate implementation per [How Enygma Public Works](https://docs.rayls.com/docs/how-enygma-public-works?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade)) + AES-256-GCM. `completeSwap` settles both legs atomically in one Hub transaction; if a swap stalls, either side can cancel through its token contract (`cancelSwap`) or let timeout trigger `expireSwap`, replacing the initiator's locked coin with its pre-committed coin ([Enygma Private DvP Docs](https://docs.rayls.com/docs/enygma-private-dvp?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade)).

Explicit boundaries verified in docs & contracts:
- Pairs: Live in the current Private Network release for Enygma to ERC-721 and Enygma to fungible ERC-1155 ([Private Networks DvP](https://docs.rayls.com/docs/delivery-vs-payment-on-rayls-private-networks?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade)). PvP (Enygma to Enygma), non-fungible ERC-1155, paying in a non-Enygma token across chains, programmable DvP, and auctions/brokers/DvP-specific auditors are not part of the current release.
- Atomicity & visibility: Step 4 (`completeSwap`) is atomic on the Hub; Steps 2 (Deposit) and 5 (Withdraw) are separate cross-chain relayer calls. ERC-721 deposits/withdrawals, mints/burns, and `sharedId` events remain visible on the Hub; pre-funding through multi-participant `k = 4..6` sets avoids sizing leaks.
- Oversight & PQAI roadmap: Privacy stays "shielded from the public, not from the auditor"; the operator can read Hub transfers without spending keys (check [docs.rayls.com](https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade) for exact view-key scope). In its December 23, 2026 [PQAI Roadmap](https://www.rayls.com/blog/rayls-post-quantum-roadmap?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade), Rayls describes ML-KEM-768 plus AES-256-GCM note and view-key encryption as "quantum-private", sets a pre-mainnet move for Enygma on the Rayls Public Chain from Groth16 on BN254 to mostly hash-based post-quantum proofs (similar to a STARK, ~130-150 KB) with no fixed dates, and migrates Axyl validators on both Public Chain and Sovereign from BLS to NIST ML-DSA (keeping Enygma Sovereign proofs separate).

![Five-step Enygma Private DvP flow keeping intra-bank ledgers behind firewalls while clearing atomic swaps in Hub UTXO vaults](assets/diagram_2_enygma_dvp_flow.png)

---

## Track A: live multi-chain EIP-6093 / ERC-7984 probes & Chain `7295799` census

Captured via [`verify_private_dvp_telemetry.py`](evidence/verify_private_dvp_telemetry.py) (`2026-12-22`), [`verify_indirect_leaks_and_erc7984.py`](evidence/verify_indirect_leaks_and_erc7984.py) (`2026-12-24`), and [`enygma_testnet_census_7295799.py`](evidence/enygma_testnet_census_7295799.py) (`2026-12-24`, tip block 30,096,528):

| Network / Contract | Anchored Block | Observed State / Census Result | Privacy & Scope Qualification |
| :--- | :--- | :--- | :--- |
| **Rayls Public Chain `72957` (`NF01`)** | `16,972,102` / `17,139,346` | [`0x36f4...e376`](https://explorer.rayls.com/address/0x36f480c489F4cF6AAcF91C7605504a840060e376): `totalSupply = 10,000,000`; mint tx [`0x6299...db27`](https://explorer.rayls.com/tx/0x6299688efdda42f10e7ea7a446b593f27180f4039f3b40860a39a88fe404db27); oversized transfer from [`0x9B17...9e10`](https://explorer.rayls.com/address/0x9B170C46e8f8B9E7706abca1045828dE45619e10) reverts `0xc92a080d` (`available = 0` unfrozen) | Standard public ERC-20 supply & custom-error revert (not private bank balance) |
| **Ethereum EIP-6093 Revert Probe (`RLUSD` / `BUIDL` / `USDY`)** | `26,703,076` (`PublicNode` + `MEVBlocker`) | [`0x8292...17eD`](https://etherscan.io/address/0x8292Bb45bf1Ee4d140127049757C2E0fF06317eD) (`RLUSD`, holder [`0x0000...8a90`](https://etherscan.io/address/0x000000000004444c5dc75cb358380d2e3de08a90)) reverts **`0xe450d38c`** leaking exact `30,035,665.088979` balance; [`0x7712...2AEc`](https://etherscan.io/address/0x7712c34205737192402172409a8F7ccef8aA2AEc) (`BUIDL`) & [`0x96F6...985C`](https://etherscan.io/address/0x96F6eF951840721AdBF46Ac996b59E0235CB985C) (`USDY`) return string reverts (`0x08c379a0`) | Dual-RPC match `true`; proves blocking `balanceOf()` fails against EIP-6093 reverts |
| **Ethereum ERC-7984 (`cUSDT` / `cUSDC`)** | `26,703,076` (`PublicNode` + `MEVBlocker`) | [`0xAe02...0c50`](https://etherscan.io/address/0xAe0207C757Aa2B4019Ad96edD0092ddc63EF0c50) (`cUSDT`) & [`0xe978...72B2`](https://etherscan.io/address/0xe978F22157048E5DB8E5d07971376e86671672B2) (`cUSDC`): `supportsInterface(0x4958f2a4) = true`, `balanceOf()` reverts, non-zero `bytes32` handles match across both RPCs | Live encrypted handles hide integer balances; holder addresses remain public |
| **Testnet `7295799` (`RelayedPrivateSwaps` Exhaustive)** | `30,096,528` | [`0x6980...dd40`](https://testnet-explorer.rayls.com/address/0x6980b68Ba0e43636dEcA7335360A8c2915acdd40) ([blog](https://www.rayls.com/blog/rayls-enygma-dvp-testnet?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade)): all 573/573 logs -> **93 `Offered`** ([`0x8e34...61ec`](https://testnet-explorer.rayls.com/tx/0x8e3473f8d62289fb0f520d67e78ca4d880047ff9982b29ea744e50898fe061ec)), **48 `Settled`** ([`0x87bf...6635`](https://testnet-explorer.rayls.com/tx/0x87bfd68797c980520e0a1576b5db13d8c160c51528ba4fef4f6460f609916635), only relayer test RLS fee transfer observed), **10 `Reclaimed`** ([`0x2f58...ad48`](https://testnet-explorer.rayls.com/tx/0x2f5864e5323f56f8ffd68ae7e14c3f3acf593fece7bb41e89ceb6b52d4f6ad48)), **2 `Edited`** ([`0xe995...7a86`](https://testnet-explorer.rayls.com/tx/0xe99524449a537e6fd1aa4353aa5679dbe8dcee200759aad928382826ad607a86)), **35 open/unreclaimed**, **420/420 `EncryptedNote` = 1,088B + 108B** | **Enygma Public is currently a testnet pilot** (valueless test tokens); relayer [`0x5702...B6c3`](https://testnet-explorer.rayls.com/address/0x57029f958917C80Db8cce0ab02d380fE9778B6c3) submits txs for users. Separate from Rayls Sovereign Hubs |
| **Testnet `7295799` (`SharedVaultProxy` & `transferV2`)** | `30,096,528` / `25,683,008` | [`0x9C5A...06c2`](https://testnet-explorer.rayls.com/address/0x9C5Ad5e5Ea5b5910E7fD1E1CC7b70ce0e4bF06c2) (impl [`0x9374...d3f0`](https://testnet-explorer.rayls.com/address/0x937471b6acdad0c77d6874d0546d6009e09cd3f0)): 300/300 recent logs = 73 `EncryptedNote` (1,088B+108B), 113 `Commitment`, 60 `Nullifier`, 25 `FeePaidOut`, 12 `CoinLocked`, 11 `CoinUnlocked`, 3 `PaidOut`, 3 `PartialWithdrawal`. `transferV2` [`0x5771...cbd4`](https://testnet-explorer.rayls.com/tx/0x57713ea0c434d230468b745a535265aa927e43de3d2fa06f4d3f872836e4cbd4): `token_transfers: null`, 1,230,740 gas | `RelayedPrivateSwaps` triggers `SharedVaultProxy` locks/unlocks; 1,088B proves encrypted emission, not decryption |
| **Testnet `7295799` (Separate Unused `EnygmaDvp`)** | `30,096,528` | [`0xF8B1...8fD6`](https://testnet-explorer.rayls.com/address/0xF8B11Cdf9bC48F3308baf2CA8B2e812b8F5c8fD6) (16 setup/role txs) & [`0x7eC5...8996`](https://testnet-explorer.rayls.com/address/0x7eC57A8F97B636a4B54633df826b2A4311018996) (13 setup/role txs) + verifiers [`0x95c1...e963`](https://testnet-explorer.rayls.com/address/0x95c1BcD4d9d40bFE39bCECa1F563c2C75458e963) & [`0x6d1b...9561`](https://testnet-explorer.rayls.com/address/0x6d1b51d844944074108931D935EB67Af88F99561) | Separate deployment unused by the Enygma Public testnet wallet |

![Public ERC-20 supply reads on Ethereum and Rayls Public Chain contrasted with 1,088-byte ML-KEM-768 ciphertexts on Chain 7295799](assets/diagram_4_public_vs_shielded.png)

![Settled swap transaction 0x87bf...6635 on Rayls Testnet Blockscout showing Success relay status and only the 20.16 test RLS fee transfer](assets/tx_0x87bf_settled_explorer.png)

---

## Track B: local Foundry counterfactual checks (134/134 passed)

Executed locally in WSL Ubuntu (`forge 1.8.6`, `cast 1.8.6`) against unmodified upstream [raylsnetwork/rayls-sovereign-contracts](https://github.com/raylsnetwork/rayls-sovereign-contracts) pinned at `ed8863885c8ed5d5d317d47a34c063907192687a` ([`evidence/foundry_private_dvp_checks.json`](evidence/foundry_private_dvp_checks.json)):

- Scope disclaimer: These are my own local Foundry tests (not a third-party security audit). Passing them is a necessary verification of Solidity state transitions, commitment arithmetic, and guard reverts under tested payloads, not sufficient alone to prove Groth16 circuit soundness, off-chain key custody, or live bank validator operations.
- Custom counterfactual suite ([`evidence/PrivateInterbankDvpChecks.t.sol`](evidence/PrivateInterbankDvpChecks.t.sol), 5/5 PASS):
  1. `test_01_EnygmaV1_PedersenBalanceHidingAndHomomorphicConservation` (4,571,352 gas): Baby Jubjub `(x, y)` curve hiding, blinding unlinkability, 1-unit tamper detection, and `checkTotalSumOfBalances` conservation (35,000,000 supply).
  2. `test_02_EnygmaV1_GuardOffVsOn_NullifierReplayProtection` (1,298,834 gas): Emits `NullifierConsumed` once, blocks same-window duplicate nullifiers (`"Nullifier already used in pending transaction."`), and blocks cross-window replays.
  3. `test_03_EnygmaDvpIntegration_GuardOffVsOn_WithdrawBindingAndFreeze` (3,602,580 gas): Rejects inflated-credit withdraw proofs (`0x02fe17ca`), zero commitments (`0x7f48669a` / `0x32a955e6`), empty signals (`0xf031642f`), and frozen participants (`0x8a432372`) while compliant peers settle.
  4. `test_04_Dvp_AtomicSwapLifecycleAndStallRecovery` (17,793,584 gas): Drives real `Dvp.sol` `initiateSwap` -> `completeSwap` atomic settlement (`Settled`, dual nullification, replay `0x3c7e4d2a`, mismatch `0xa008ac16`) plus `cancelSwap` (`0xfabdd3b4`) and `expireSwap` (`0x55803c37`) recovery.
  5. `test_05_EnygmaDvpIntegration_VerifierLayoutAndKBounds` (3,894,647 gas): Confirms `8k + 3` (19/27/35/43/51) dispatch across `k = 2..6` and `UnsupportedK` (`0x10e70254`), `VerifierNotSet` (`0x9a38e1e7`), and `InvalidPublicSignalLength` (`0x81d8459e`).
- Upstream Enygma & DvP suites (14 suites, 129/129 PASS): Covers nullifier replay, withdraw binding, deposit input validation, consolidate funds, verifier ABI, access control, idempotency, zero-amount checks, and F17 cross-contract role scoping.

![Guard OFF versus Guard ON counterfactual matrix summarizing 134 passing local Foundry checks on Rayls Enygma and DvP contracts](assets/diagram_3_guard_counterfactual.png)

---

## Track C: local Go ML-KEM-768 outsider-key vs. auditor checks (6/6 passed)

Explorer logs cannot show who can decrypt a note, so I ran a local Go test (`go1.27.4`) on December 24, 2026 importing Enygma Public's unmodified Go auditor package (`github.com/raylsnetwork/enygma_retail_payments/src/core/auditor`, not Enygma Sovereign's) from [raylsnetwork/Enygma](https://github.com/raylsnetwork/Enygma) pinned at `a9b06c00cc4076b035c2d9afd5e2ca70b7eae194` ([`evidence/track_c_mlkem_auditor_outsider_test.go`](evidence/track_c_mlkem_auditor_outsider_test.go) -> [`evidence/mlkem768_outsider_auditor_proof.json`](evidence/mlkem768_outsider_auditor_proof.json)). Scope: local cryptographic check with freshly generated keys; does not decrypt live third-party testnet keys and is not a third-party audit.

| Go Test (`core/auditor`) | Outcome | Key Verified Measurements |
| :--- | :--- | :--- |
| `TestTrackC_01_AuditorEscrowRoundTrip` | **PASS** (1,981 us) | `ek` = 1,184B, `mlKemCt` = 1,088B, `aesCt` = 92B (12B nonce + 64B seed + 16B tag); exact seed recovery |
| `TestTrackC_02_OutsiderBankCCannotRecoverViewKey` | **PASS** (1,764 us) | Competing Bank C keypair rejected: `decrypt view key: cipher: message authentication failed` |
| `TestTrackC_03_CiphertextBitFlipAndSwapBlockedByAAD` | **PASS** (1,508 us) | Both 1-bit capsule flip and Bank A/B capsule swap rejected by `AAD=mlKemCt` |
| `TestTrackC_04_BilateralDvPNoteWireFormat1088Plus108` | **PASS** (699 us) | 80B DvP note -> exact 1,088B `c1` + 108B `c2`, matching all 420/420 `RelayedPrivateSwaps` & 73/73 `SharedVaultProxy` logs |
| `TestTrackC_05_CounterpartyAndAuditorDecrypt_OutsiderBlocked` | **PASS** (2,105 us) | Bank B and Auditor both recover 2,500,000 cash & Bond #101; outsider Bank C fails authentication |
| `TestTrackC_06_AuditorViewKeySeparateFromSpendKey` | **PASS** (952 us) | Recovered 64B view seed holds zero spend-key bytes (`read_only_custody_boundary: true`) |

![Live Chain 7295799 census counts beside six passing local Go ML-KEM-768 outsider-versus-auditor decryption tests](assets/diagram_5_census_and_outsider.png)

---

## Regulatory alignment, constraint routing & CI reproduction

- CPMI-IOSCO PFMI Principles 8 & 12 ([BIS PFMI](https://www.bis.org/publications/principles-financial-market-infrastructures)): Applies to systemically important FMIs requiring conditional DvP and legally irrevocable finality under national law.
- EU CSDR Article 39 ([EU Reg 909/2014](https://eur-lex.europa.eu/eli/reg/2014/909/oj)) & EU DORA Articles 5, 6, 24 ([EUR-Lex 2022/2554](https://eur-lex.europa.eu/eli/reg/2022/2554/oj)): Cover EU CSD DvP settlement and bank ICT risk resilience; Basel Committee SCO60 ([BIS SCO60](https://www.bis.org/committees/bcbs/basel-framework/standard/sco?allChapters=true)) sets bank capital risk weights from legal enforceability and operational risk controls.
- Constraint routing: public Ethereum L1 asset -> ERC-7984 encrypted tokens; no central operator allowed -> Canton or Prividium Connect; shared EVM consortium sidecars -> Besu + Paladin; firewall-hosted bank EVM ledgers with atomic Poseidon UTXO DvP and read-only Hub oversight -> Rayls Sovereign + Enygma Private DvP.
- Compliance FAQ highlights: Rayls does not use FHE; Enygma Public is currently a testnet pilot (Chain 7295799, valueless test tokens); operator view keys are read-only without spending keys (check [docs.rayls.com](https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade) for exact view-key scope); either side can cancel stalled swaps (`cancelSwap`) or let timeout trigger `expireSwap`.

```bash
python3 evidence/verify_private_dvp_telemetry.py --recheck
python3 evidence/enygma_testnet_census_7295799.py --recheck
python3 evidence/verify_indirect_leaks_and_erc7984.py --recheck
python3 evidence/verify_bundle_ci.py
python3 evidence/run_track_b_private_dvp.py
python3 evidence/run_track_c_mlkem_proof.py
cd evidence && sha256sum -c CHECKSUMS.sha256
```

All live JSON outputs, Solidity/Go verification suites, and SHA-256 hashes are pinned in [`evidence/CHECKSUMS.sha256`](evidence/CHECKSUMS.sha256) and verified automatically in [`.github/workflows/verify.yml`](.github/workflows/verify.yml).
