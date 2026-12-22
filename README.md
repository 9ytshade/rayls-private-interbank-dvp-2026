# How can two banks settle tokenized assets on-chain without revealing their balances to each other?

Two banks can settle tokenized assets on-chain without exposing their total balances by separating bilateral trade settlement from global plaintext account state using stakeholder-partitioned ledgers, privacy-domain sidecars, gated Validiums, encrypted compute, or sovereign EVM balance sheets paired with zero-knowledge vaults. Across institutional networks as of December 22, 2026, Canton partitions Daml state by stakeholder, Hyperledger Besu with Paladin coordinates sidecar privacy domains, ZKsync Prividium gates off-chain Validium RPCs, Zama and Aztec run encrypted compute, Chainlink uses confidential hardware enclaves, and Rayls keeps each bank's internal ledger behind its firewall while settling cross-bank cash via Baby Jubjub Pedersen commitments and atomic swaps via Poseidon UTXO vaults without FHE.

Every claim below is backed by reproducible December 22, 2026 live RPC reads comparing public ERC-20 exposure against Rayls Testnet (`7295799`) shielded contracts plus 134 local Foundry tests I ran against pinned `raylsnetwork/rayls-sovereign-contracts` (`ed886388`), all 134 passing, archived with SHA-256 checksums in [`evidence/`](evidence/README.md).

![Cover overview summarizing six institutional private interbank DvP architectures, December 22 live telemetry, and 134 local Foundry checks](assets/cover.png)

> **Video Walkthrough & Preview:**  
> ![Animated preview of the 75-second private interbank DvP explainer video](assets/preview.gif)  
> Full mobile-first video explainer: [`assets/walkthrough.mp4`](assets/walkthrough.mp4) | Captions: [`assets/walkthrough.srt`](assets/walkthrough.srt)

---

## Institutional private DvP architecture matrix (as of December 22, 2026)

| Platform / Stack | Balance-Hiding Mechanism | VM / Contract Model | Auditor / Oversight Boundary | Verified Stage & Primary Sources | Trade-Offs |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Canton Network** | Sub-transaction encrypted stakeholder views (no global state replication) | Non-EVM natively (`Daml`) | Party-hosted validators; synchronizer sees encrypted blobs & routing metadata | **Live Commercial:** Broadridge DLR ($7.6T Oct 2026), DTCC live Oct 28, 2026 ([Canton Privacy Model](https://docs.canton.network/appdev/deep-dives/privacy-model)) | Requires Daml stack outside native EVM |
| **Hyperledger Besu + LFDT Paladin** | Sidecar privacy domains (`Zeto` ZK UTXOs, `Noto` notary tokens, `Pente` private EVM) | EVM (`Solidity` + Apache 2.0 sidecar) | Domain-specific endorsement / notary / privacy group membership | **Active Enterprise OSS:** Replaces deprecated Tessera ([Paladin Overview](https://lfdt-paladin.github.io/paladin/head/architecture/overview/), [Atomic Interop](https://lfdt-paladin.github.io/paladin/head/architecture/atomic_interop/)) | Consortium nodes must operate sidecar channels |
| **ZKsync Prividium** | Off-chain Validium ledger + OIDC/SIWE gated JSON-RPC (`Commander`) | EVM (`ZK Stack`) | Operator controls off-chain DB; ZK validity proofs verify transitions on L1 | **Pilot / Servicing:** Deutsche Bank DAMA 2 with Memento ([Prividium Overview](https://docs.zksync.io/zk-stack/prividium/overview)) | Deployment operator observes internal state DB |
| **Zama (`ERC-7984`)** | Fully Homomorphic Encryption (FHE) coprocessors over `bytes32` balance pointers | EVM (`Solidity`, Draft `ERC-7984` `0x4958f2a4`) | Programmable ACLs; wallet addresses stay public on-chain | **Draft Standard / Protocol:** [EIP-7984](https://eips.ethereum.org/EIPS/eip-7984), [Zama Litepaper](https://docs.zama.org/protocol/zama-protocol-litepaper) | FHE coprocessor overhead; **Rayls does not use FHE** |
| **Aztec Network** | Client-side ZK encrypted UTXO notes inside PXE + global nullifier trees | Non-EVM (`Noir` / Aztec.nr, AVM) | User-controlled note decryption; no network-wide viewing key by default | **Testnet / L2 Dev:** [Aztec Documentation](https://docs.aztec.network/) | Non-EVM; lacks turnkey bank operator oversight |
| **Chainlink Privacy Standard** | Confidential Workflows (`CRE`) inside hardware Trusted Execution Environments (TEEs) | Cross-chain middleware + oracle network | Enclave-attestation policy gates hiding balances and amounts across chains | **Enterprise Middleware:** [Chainlink Privacy](https://chain.link/privacy) | Relies on TEE hardware attestation & side-channel defense |
| **Rayls (`Sovereign` + `Enygma DvP`)** | Firewall `Rayls Sovereign` + Baby Jubjub Pedersen cash + Poseidon UTXO DvP + `ML-KEM-768` | EVM (`Solidity`, `Axyl / Reth` Sovereign, Besu Hub) | Read-only network-wide Hub operator view keys ("shielded from the public, not from the auditor"; check [Auditing Docs](https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade)) | **Production / Pilot / Testnet:** 4 Privacy Nodes ([Portal](https://dapp.rayls.com/transparency?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade): Caixa, [Núclea](https://www.rayls.com/case-studies/nuclea?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade), Nimofast, XP Inc.); [Drex pilot](https://www.rayls.com/case-studies/banco-central-do-brasil?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade); Project EPIC pilot; [Enygma Public testnet pilot](https://www.rayls.com/blog/rayls-enygma-public-testnet-pilot?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade) | Supported today: `Enygma <-> ERC-721` & fungible `ERC-1155`; BN254 migration planned early 2027 ([Rayls DvP](https://www.rayls.com/learn/delivery-versus-payment?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade)) |

![Architecture comparison diagram contrasting Canton, Besu with Paladin, ZKsync Prividium, Zama ERC-7984, Aztec, Chainlink Privacy Standard, and Rayls Enygma Private DvP](assets/diagram_1_dvp_models.png)

---

## Inside Rayls Enygma Sovereign Private DvP

Rayls keeps intra-bank accounts on each bank's firewall-hosted `Rayls Sovereign` chain (`0` gas) and coordinates cross-bank settlement on the Private Network Hub via two cryptographic state models ([How Enygma Works](https://docs.rayls.com/docs/how-enygma-works?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade); [Cryptographic Foundations](https://docs.rayls.com/docs/cryptographic-foundations-of-enygma?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade)):

1. **Cross-Bank Cash (`EnygmaV1.sol`):** Account-based Baby Jubjub Pedersen commitments (`C = v*G + r*H`). `getBalanceFinalised(chainId)` returns curve point `(x, y)`, updating across anonymity sets `k = 2..6` (up to 1,000 batched client transfers per block in [Rayls I, ePrint 2025/1639](https://eprint.iacr.org/2025/1639); 408 ms transfer proof benchmark in [Rayls II, ePrint 2025/1638](https://eprint.iacr.org/2025/1638), cited on [Enygma Sovereign](https://www.rayls.com/products/enygma-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade)).
2. **Atomic DvP Vaults (`Dvp.sol` + CoinVaults):** Poseidon-commitment UTXO coins (`C = H(pk_spend, salt, amount, token_id)`) in Merkle trees spent via nullifiers. `initiateSwap` locks input nullifiers with a 5h-14d validity window (2-day default), a pre-committed `revertCommitment`, and swap terms encrypted via post-quantum `ML-KEM-768` (FIPS 203, replaced CSIDH Feb 2026) + `HKDF-SHA3-256` + `AES-256-GCM`. `completeSwap` settles both legs atomically in one Hub transaction; stalled swaps recover via `cancelSwap` or `expireSwap` ([Enygma Private DvP Docs](https://docs.rayls.com/docs/enygma-private-dvp?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade)).

**Explicit boundaries verified in docs & contracts:**
- **Pairs:** Live today for `Enygma <-> ERC-721` and `Enygma <-> fungible ERC-1155`. PvP (`Enygma <-> Enygma`), non-fungible `ERC-1155`, programmable DvP, and auctions/brokers are not live product features today.
- **Atomicity & visibility:** Step 4 (`completeSwap`) is atomic on the Hub; Steps 2 (`Deposit`) and 5 (`Withdraw`) are separate cross-chain relayer calls. `ERC-721` deposits/withdrawals, mints/burns, and `sharedId` events remain visible on the Hub; in a 2-bank-only network, each bank knows its counterparty while balances stay hidden (`k = 4..6` hides receivers).
- **Oversight & cryptography:** Operator view access is read-only on the Hub without spend keys; check `docs.rayls.com` for exact view-key scope and fee-conversion timing. Groth16 proofs currently run on BN254 with migration planned for early 2027 ([Rayls DvP Notice](https://www.rayls.com/learn/delivery-versus-payment?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=9ytshade)).

![Five-step Enygma Private DvP flow diagram mapping Sovereign firewalls, Pedersen cash commitments, ML-KEM-768 encrypted swap terms, atomic completeSwap, and cancelSwap or expireSwap recovery](assets/diagram_2_enygma_dvp_flow.png)

---

## Track A: live public ERC-20 exposure vs. Enygma Public testnet pilot (`2026-12-22T10:02:59Z`)

Captured via [`evidence/verify_private_dvp_telemetry.py`](evidence/verify_private_dvp_telemetry.py) in Python `Decimal(prec=50)` with `--recheck` passing `6/6` ([`evidence/private_dvp_telemetry.json`](evidence/private_dvp_telemetry.json)):

| Network / Contract | Anchored Block | Observed State / Payload | Privacy & Scope Qualification |
| :--- | :--- | :--- | :--- |
| **Rayls Mainnet `72957` (`NF01`)** | `16,972,102` (`48 gwei USDr`) | `totalSupply = 10,000,000` (`7,395`B); mint tx [`0x6299...db27`](https://explorer.rayls.com/tx/0x6299688efdda42f10e7ea7a446b593f27180f4039f3b40860a39a88fe404db27) exposes `1` plaintext ERC-20 transfer | Public EVM baseline: `balanceOf()` and mint amounts readable openly |
| **Ethereum Mainnet Dual-RPC (`BUIDL` / `USDY`)** | `26,685,212` (`PublicNode` + `MEVBlocker`) | `BUIDL = 160,617,407.337549`; `USDY = 1,097,804,842.914286552238153012` (`EIP-1967` `0xea0f...7528`, `paused = false`) | `dual_rpc_total_supply_match: true`; public state and transfers open |
| **Rayls Testnet `7295799` (`SharedVaultProxy`)** | `29,722,766` (impl `0x9374...d3f0`, `22,703`B) | Live `EncryptedNote` tx [`0xcf7a...c9d5`](https://testnet-explorer.rayls.com/tx/0xcf7a92a97bfd5d4b3f6e07b299d8b058a194beaf4cd5f4990072caff11afc9d5) (`2026-12-22T09:25:22Z`, blk `29,718,633`): `ciphertextI = 1,088`B (`ML-KEM-768`), `ciphertextII = 108`B | **Enygma Public is currently a testnet pilot** (valueless test tokens); ciphertext size proves encrypted payload emission, not auditor decryption |
| **Rayls Testnet `7295799` (`transferV2`)** | `25,683,008` | Tx [`0x5771...cbd4`](https://testnet-explorer.rayls.com/tx/0x57713ea0c434d230468b745a535265aa927e43de3d2fa06f4d3f872836e4cbd4) (`0xaacd552c`): `token_transfers: null`, `fhe_operations_count: 0`, `10` Groth16 signals, `1,230,740` gas (`0.05907552 USDr`) | Confirms zero plaintext ERC-20 logs and zero FHE operations; relayer bills shielded test RLS |
| **Rayls Testnet `7295799` (`EnygmaDvp` & Verifiers)** | `29,722,766` | Verified [`EnygmaDvp`](https://testnet-explorer.rayls.com/address/0xF8B11Cdf9bC48F3308baf2CA8B2e812b8F5c8fD6) (`23,235`B, `solc v0.8.28`, `BSL 1.1`, `2026-12-21T15:26:07Z`), `DvpOfferV2Verifier` (`4,165`B), `DvpAcceptV2Verifier` (`4,048`B) | Testnet governance handoff via `registerVault` (`0x38ee...94ae`) and `renounceRole` (`0x5cfd...28b2`) |

![Live December 22 comparison showing public ERC-20 plaintext balance exposure on Ethereum and Rayls Mainnet versus 1,088-byte ML-KEM-768 EncryptedNote logs and zero plaintext transfers on Rayls Testnet 7295799](assets/diagram_4_public_vs_shielded.png)

---

## Track B: local Foundry counterfactual checks (`134/134` passed)

Executed locally in WSL Ubuntu (`forge 1.8.6`, `cast 1.8.6`) against unmodified upstream [raylsnetwork/rayls-sovereign-contracts](https://github.com/raylsnetwork/rayls-sovereign-contracts) pinned at `ed8863885c8ed5d5d317d47a34c063907192687a` ([`evidence/foundry_private_dvp_checks.json`](evidence/foundry_private_dvp_checks.json)):

- **Scope disclaimer:** These are my own local Foundry tests (not a third-party security audit). Passing them is a necessary verification of Solidity state transitions, commitment arithmetic, and guard reverts under tested payloads, not sufficient alone to prove Groth16 circuit soundness, off-chain key custody, or live bank validator operations.
- **Custom counterfactual suite ([`evidence/PrivateInterbankDvpChecks.t.sol`](evidence/PrivateInterbankDvpChecks.t.sol), `5/5` PASS):**
  1. `test_01_EnygmaV1_PedersenBalanceHidingAndHomomorphicConservation` (`4,571,352` gas): Verifies Baby Jubjub `(x, y)` curve hiding in `getBalanceFinalised`, blinding unlinkability, 1-unit tamper detection, and on-chain `checkTotalSumOfBalances` conservation (`35,000,000` supply).
  2. `test_02_EnygmaV1_GuardOffVsOn_NullifierReplayProtection` (`1,298,834` gas): Emits `NullifierConsumed`, blocks same-window duplicate nullifiers (`"Nullifier already used in pending transaction."`), and blocks cross-window replays via block monotonicity and `consumedNullifiers`.
  3. `test_03_EnygmaDvpIntegration_GuardOffVsOn_WithdrawBindingAndFreeze` (`3,602,580` gas): Rejects inflated-credit withdraw proofs (`EnygmaDvpIntegration__PaymentCommitmentMismatch` `0x02fe17ca`), zero commitments (`0x7f48669a` / `0x32a955e6`), empty signals (`0xf031642f`), and frozen participants (`EnygmaDvpIntegration__TokenFrozen` `0x8a432372`) while unfrozen peers settle.
  4. `test_04_Dvp_AtomicSwapLifecycleAndStallRecovery` (`17,793,584` gas): Drives real `Dvp.sol` `initiateSwap` -> `completeSwap` atomic settlement (`Settled`, dual nullification, replay guard `0x3c7e4d2a`, mismatch guard `0xa008ac16`) plus `cancelSwap` (`0xfabdd3b4`) and `expireSwap` (`0x55803c37`) timeout recovery.
  5. `test_05_EnygmaDvpIntegration_VerifierLayoutAndKBounds` (`3,894,647` gas): Confirms `8k + 3` (`19/27/35/43/51`) dispatch across `k = 2..6` and `UnsupportedK` (`0x10e70254`), `VerifierNotSet` (`0x9a38e1e7`), and `InvalidPublicSignalLength` (`0x81d8459e`).
- **Upstream Enygma & DvP suites (`14` suites, `129/129` PASS):** Covers nullifier replay, withdraw binding, deposit input validation, consolidate funds, verifier ABI, access control, idempotency, zero-amount checks, and F17 cross-contract role scoping.

![Guard OFF versus Guard ON counterfactual matrix summarizing 134 passing local Foundry checks across Pedersen conservation, nullifier replay, payment binding, freeze quarantine, and DvP timeout recovery](assets/diagram_3_guard_counterfactual.png)

---

## Regulatory alignment & reproduction

- **CPMI-IOSCO PFMI Principles 8 & 12** ([BIS PFMI](https://www.bis.org/publications/principles-financial-market-infrastructures)): Applies to systemically important FMIs requiring conditional DvP and legally irrevocable finality under national law.
- **EU CSDR Article 39** (`909/2014`) & **EU DORA Articles 5, 6, 24** ([EUR-Lex 2022/2554](https://eur-lex.europa.eu/eli/reg/2022/2554/oj)): Bind EU CSDs on DvP settlement and govern bank ICT risk resilience; **Basel Committee `SCO60`** sets bank capital risk weights from legal enforceability and operational risk controls.

```bash
python3 evidence/verify_private_dvp_telemetry.py
python3 evidence/verify_private_dvp_telemetry.py --recheck
python3 evidence/run_track_b_private_dvp.py
cd evidence && sha256sum -c CHECKSUMS.sha256
```

All live JSON outputs, Solidity checks, and hashes are pinned in [`evidence/CHECKSUMS.sha256`](evidence/CHECKSUMS.sha256).
