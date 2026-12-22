// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import {Test} from "forge-std/Test.sol";
import {ERC1967Proxy} from "@openzeppelin/contracts/proxy/ERC1967/ERC1967Proxy.sol";

import {EnygmaV1} from "../../../rayls-protocol/Enygma/Enygma-Payments/EnygmaV1.sol";
import {EnygmaCreationParams} from "../../../rayls-protocol/Enygma/Enygma-Payments/EnygmaCreator.sol";
import {EnygmaDvpIntegration} from "../../../rayls-protocol/Enygma/Enygma-Payments/EnygmaDvpIntegration.sol";
import {IEnygmaV1} from "../../../rayls-protocol/interfaces/IEnygmaV1.sol";
import {IEnygmaDvpIntegration} from "../../../rayls-protocol/interfaces/IEnygmaDvpIntegration.sol";
import {IEnygmaDepositToDvpVerifierk2} from "../../../rayls-protocol/interfaces/IEnygmaDepositToDvpVerifierk2.sol";
import {IEnygmaWithdrawFromDvpVerifierk2} from "../../../rayls-protocol/interfaces/IEnygmaWithdrawFromDvpVerifierk2.sol";
import {IEnygmaWithdrawFromDvpVerifierk3} from "../../../rayls-protocol/interfaces/IEnygmaWithdrawFromDvpVerifierk3.sol";
import {IEnygmaWithdrawFromDvpVerifierk4} from "../../../rayls-protocol/interfaces/IEnygmaWithdrawFromDvpVerifierk4.sol";
import {IEnygmaWithdrawFromDvpVerifierk5} from "../../../rayls-protocol/interfaces/IEnygmaWithdrawFromDvpVerifierk5.sol";
import {IEnygmaWithdrawFromDvpVerifierk6} from "../../../rayls-protocol/interfaces/IEnygmaWithdrawFromDvpVerifierk6.sol";
import {Dvp} from "../../../rayls-protocol/Enygma/Enygma-DVP/Dvp.sol";
import {DvpTeleport} from "../../../rayls-protocol/Enygma/Enygma-DVP/DvpTeleport.sol";
import {IDvp} from "../../../rayls-protocol/interfaces/IDvp.sol";
import {IAssetGroup} from "../../../rayls-protocol/interfaces/IAssetGroup.sol";
import {IAbstractCoinVault} from "../../../rayls-protocol/interfaces/IAbstractCoinVault.sol";
import {IPoseidonWrapper} from "../../../rayls-protocol/interfaces/IPoseidonWrapper.sol";
import {ParticipantStructs} from "../../../privateHub/ParticipantStorage/libraries/ParticipantStructs.sol";
import {TokenRegistryV1} from "../../../privateHub/TokenRegistry/TokenRegistryV1.sol";
import {RaylsAccessManagerV1} from "../../../privateHub/AccessControl/RaylsAccessManagerV1.sol";
import {TOKEN_OWNER} from "../../../privateHub/AccessControl/AccessManagerTypes.sol";

// ---------------------------------------------------------------------------
// Minimal Local Test Stubs (Scoped Strictly to Local Foundry EVM Checks)
// ---------------------------------------------------------------------------

contract LocalParticipantStorage {
    uint256 public constant BANK_A_CHAIN = 1001;
    uint256 public constant BANK_B_CHAIN = 2002;
    uint256 public constant PK_BANK_A = 11001;
    uint256 public constant PK_BANK_B = 22002;

    function getEnygmaAllParticipantsChainIds() external pure returns (uint256[] memory ids) {
        ids = new uint256[](2);
        ids[0] = BANK_A_CHAIN;
        ids[1] = BANK_B_CHAIN;
    }

    function getAllPaymentSpendPublicKeys()
        external
        pure
        returns (ParticipantStructs.PrivacyNodeSpendDataSafeReturn[] memory keys)
    {
        keys = new ParticipantStructs.PrivacyNodeSpendDataSafeReturn[](2);
        keys[0] = ParticipantStructs.PrivacyNodeSpendDataSafeReturn({
            paymentSpendPublicKey: PK_BANK_A,
            pnAddresses: new address[](0),
            chainId: BANK_A_CHAIN
        });
        keys[1] = ParticipantStructs.PrivacyNodeSpendDataSafeReturn({
            paymentSpendPublicKey: PK_BANK_B,
            pnAddresses: new address[](0),
            chainId: BANK_B_CHAIN
        });
    }

    function checkEnygmaAccountAllowed(address) external pure returns (bool) {
        return true;
    }

    function checkEnygmaIssuerAccountAllowed(address, uint256) external pure returns (bool) {
        return true;
    }
}

contract LocalEndpoint {
    uint256 public activeChainId = 1001;

    function setChainId(uint256 cid) external {
        activeChainId = cid;
    }

    function getChainId() external view returns (uint256) {
        return activeChainId;
    }

    function getAddressByResourceId(bytes32) external pure returns (address) {
        return address(0);
    }
}

contract LocalTokenRegistry {
    mapping(bytes32 => mapping(uint256 => bool)) public frozen;

    function setFrozen(bytes32 resourceId, uint256 chainId, bool status) external {
        frozen[resourceId][chainId] = status;
    }

    function isTokenFrozenForParticipant(bytes32 resourceId, uint256 chainId) external view returns (bool) {
        return frozen[resourceId][chainId];
    }
}

contract LocalEnygmaTeleport {
    function transfer(bytes32, bytes calldata, uint256, uint256, uint256[] calldata, uint256[] calldata, uint256) external {}
    function enygmaSupplyUpdated(bytes32, uint256, IEnygmaV1.SupplyUpdateTx calldata, uint256) external {}
    function finalizeBalances(bytes32, uint256, uint256, IEnygmaV1.EnygmaPointWithChainId[] calldata) external {}
    function enygmaDvpBalanceUpdated(bytes calldata) external {}
}

contract LocalTransferVerifierK2 {
    function verifyProof(
        uint256[2] calldata,
        uint256[2][2] calldata,
        uint256[2] calldata,
        uint256[18] calldata
    ) external pure returns (bool) {
        return true;
    }
}

contract LocalPoseidonStub {
    function poseidon(uint256[2] memory input) external pure returns (uint256) {
        return uint256(keccak256(abi.encodePacked(input[0], input[1])));
    }
}

contract LocalAssetGroupStub {
    bool public fungible;
    uint256 public groupId;
    string public groupName;

    function initializeAssetGroup(uint256 _groupId, string memory _name, bool _isFungible, uint256) external returns (bool) {
        groupId = _groupId;
        groupName = _name;
        fungible = _isFungible;
        return true;
    }

    function isFungible() external view returns (bool) {
        return fungible;
    }

    function isMemberFromProofReceipt(uint256, IDvp.ProofReceipt memory) external pure returns (bool) {
        return true;
    }
}

contract LocalStatefulCoinVault {
    uint256 public vaultId;
    address public assetAddress;
    mapping(uint256 => mapping(uint256 => bool)) public locked;
    mapping(uint256 => mapping(uint256 => bool)) public nullified;
    uint256[] public registeredCommitments;

    function initializeVault(
        uint256 _vaultId,
        address _assetContractAddress,
        uint256,
        address,
        address,
        address
    ) external returns (bool) {
        vaultId = _vaultId;
        assetAddress = _assetContractAddress;
        return true;
    }

    function checkReceiptConditions(IDvp.ProofReceipt memory receipt) external view returns (bool) {
        for (uint256 i = 0; i < receipt.nullifiers.length; i++) {
            require(!locked[receipt.treeNumbers[i]][receipt.nullifiers[i]], "Coin locked");
            require(!nullified[receipt.treeNumbers[i]][receipt.nullifiers[i]], "Coin nullified");
        }
        return true;
    }

    function lockCoin(uint256 treeNumber, uint256 nullifier) external returns (bool) {
        require(!locked[treeNumber][nullifier], "Already locked");
        locked[treeNumber][nullifier] = true;
        return true;
    }

    function unlockCoin(uint256 treeNumber, uint256 nullifier) external returns (bool) {
        require(locked[treeNumber][nullifier], "Not locked");
        locked[treeNumber][nullifier] = false;
        return true;
    }

    function nullifyCoin(uint256 treeNumber, uint256 nullifier) external returns (bool) {
        require(!nullified[treeNumber][nullifier], "Already nullified");
        nullified[treeNumber][nullifier] = true;
        return true;
    }

    function nullifyFromReceipt(IDvp.ProofReceipt memory receipt) external returns (bool) {
        for (uint256 i = 0; i < receipt.nullifiers.length; i++) {
            require(!locked[receipt.treeNumbers[i]][receipt.nullifiers[i]], "Still locked");
            require(!nullified[receipt.treeNumbers[i]][receipt.nullifiers[i]], "Already nullified");
            nullified[receipt.treeNumbers[i]][receipt.nullifiers[i]] = true;
        }
        return true;
    }

    function registerCoins(uint256[] memory commitments) external returns (bool) {
        for (uint256 i = 0; i < commitments.length; i++) {
            registeredCommitments.push(commitments[i]);
        }
        return true;
    }

    function insertCommitmentsFromReceipt(IDvp.ProofReceipt memory receipt) external returns (bool) {
        for (uint256 i = 0; i < receipt.commitments.length; i++) {
            registeredCommitments.push(receipt.commitments[i]);
        }
        return true;
    }

    function registeredCommitmentsCount() external view returns (uint256) {
        return registeredCommitments.length;
    }
}

// ---------------------------------------------------------------------------
// Week 5 Q7 Local Counterfactual Checks (Not a Third-Party Security Audit)
// ---------------------------------------------------------------------------

contract PrivateInterbankDvpChecks is Test {
    bytes32 internal constant RESOURCE_ID = bytes32(uint256(0xE705));
    uint256 internal constant BANK_A = 1001;
    uint256 internal constant BANK_B = 2002;
    uint256 internal constant PK_A = 11001;
    uint256 internal constant PK_B = 22002;

    event NullifierConsumed(bytes32 indexed resourceId, uint256 indexed nullifier, uint256 indexed blockNumber, IEnygmaV1.TxType txType);
    event Settled(uint256 indexed receiptId1, uint256 indexed receiptId2);
    event SwapInitiated(bytes32 indexed sharedId, bytes encryptedData, bytes ctxt, uint256 responderCommitment, uint256 expiresAt);
    event SwapCompleted(bytes32 indexed sharedId, bytes encryptedData);
    event SwapCancelled(bytes32 indexed sharedId);
    event SwapTimedOut(bytes32 indexed sharedId);

    EnygmaV1 internal enygma;
    LocalTokenRegistry internal tokenRegistry;
    LocalEndpoint internal endpoint;
    uint256 internal startBlock;

    function setUp() public {
        startBlock = 500;
        vm.roll(startBlock);

        LocalParticipantStorage ps = new LocalParticipantStorage();
        endpoint = new LocalEndpoint();
        tokenRegistry = new LocalTokenRegistry();
        LocalEnygmaTeleport teleport = new LocalEnygmaTeleport();
        LocalTransferVerifierK2 verifier = new LocalTransferVerifierK2();

        EnygmaCreationParams memory params = EnygmaCreationParams({
            name: "InterbankShieldedCash",
            symbol: "eBRL",
            decimals: 6,
            resourceId: RESOURCE_ID,
            owner: address(this),
            ownerChainId: BANK_A,
            participantStorageContract: address(ps),
            endpoint: address(endpoint),
            tokenRegistryContract: address(tokenRegistry),
            enygmaTeleport: address(teleport),
            factory: address(this)
        });

        enygma = new EnygmaV1(params);
        enygma.addTransferVerifier(address(verifier), 2);
    }

    function _buildK2Proof(
        uint256 deltaAx,
        uint256 deltaAy,
        uint256 deltaBx,
        uint256 deltaBy,
        uint256 nullifier,
        uint256 blk
    ) internal view returns (IEnygmaV1.TransferProof memory proof) {
        (uint256 balAx, uint256 balAy) = enygma.getBalanceFinalised(BANK_A);
        (uint256 balBx, uint256 balBy) = enygma.getBalanceFinalised(BANK_B);

        uint256[] memory sigs = new uint256[](18);
        sigs[0] = 101;
        sigs[1] = 202;
        sigs[2] = PK_A;
        sigs[3] = PK_B;
        sigs[4] = balAx;
        sigs[5] = balAy;
        sigs[6] = balBx;
        sigs[7] = balBy;
        sigs[8] = deltaAx;
        sigs[9] = deltaAy;
        sigs[10] = deltaBx;
        sigs[11] = deltaBy;
        sigs[12] = nullifier;
        sigs[13] = blk;
        sigs[14] = BANK_A;
        sigs[15] = BANK_B;
        sigs[16] = 1;
        sigs[17] = 2;

        proof.public_signal = sigs;
    }

    function _emptyEncryptedPair() internal pure returns (bytes[] memory msgs) {
        msgs = new bytes[](2);
        msgs[0] = hex"aa";
        msgs[1] = hex"bb";
    }

    /// @notice Check 1: Pedersen commitments on Baby Jubjub hide both bank balances as curve points
    ///         while checkTotalSumOfBalances proves homomorphic supply conservation on-chain.
    function test_01_EnygmaV1_PedersenBalanceHidingAndHomomorphicConservation() public {
        // 1. Mint 10,000,000 to Bank A and 25,000,000 to Bank B at block startBlock + 1.
        vm.roll(startBlock + 1);
        enygma.updateSupply(BANK_A, startBlock + 1, IEnygmaV1.SupplyUpdateTx({amount: 10_000_000, txType: IEnygmaV1.TxType.Mint}));
        enygma.updateSupply(BANK_B, startBlock + 1, IEnygmaV1.SupplyUpdateTx({amount: 25_000_000, txType: IEnygmaV1.TxType.Mint}));

        // 2. Execute a blinded interbank transfer of 2,500,000 from Bank A to Bank B at startBlock + 2.
        //    Finalises the block +1 mints, then applies homomorphic blinded deltas (+delta to B, -delta to A).
        vm.roll(startBlock + 2);
        uint256 blinding = 0x123456789abcdef0123456789abcdef;
        (uint256 dx, uint256 dy) = enygma.pedCom(2_500_000, blinding);
        uint256 negDx = enygma.negateOnCurve(dx);

        // First finalise mints by moving into block +2 transfer (mints at +1 are pending until +2 finalises them)
        // Because referenceBalance at lastblockNum (startBlock) is still (0,1), send zero-delta cover first to finalise +1 mints.
        assertTrue(
            enygma.transferBatch(
                _buildK2Proof(0, 1, 0, 1, uint256(keccak256("cover-finalise-mints")), startBlock + 2),
                _emptyEncryptedPair()
            )
        );

        // Now mints at +1 are finalised; apply the blinded 2,500,000 transfer at startBlock + 3.
        vm.roll(startBlock + 3);
        assertTrue(
            enygma.transferBatch(
                _buildK2Proof(negDx, dy, dx, dy, uint256(keccak256("interbank-transfer-2.5m")), startBlock + 3),
                _emptyEncryptedPair()
            )
        );

        // Finalise the +3 transfer at startBlock + 4 with a zero-delta cover tx.
        vm.roll(startBlock + 4);
        assertTrue(
            enygma.transferBatch(
                _buildK2Proof(0, 1, 0, 1, uint256(keccak256("cover-finalise-transfer")), startBlock + 4),
                _emptyEncryptedPair()
            )
        );

        // Inspect finalised balances on Hub: opaque Baby Jubjub coordinates, never plaintext integers.
        (uint256 bankAx, uint256 bankAy) = enygma.getBalanceFinalised(BANK_A);
        (uint256 bankBx, uint256 bankBy) = enygma.getBalanceFinalised(BANK_B);
        assertTrue(bankAx != 0 && bankAx != 7_500_000 && bankAy != 7_500_000, "Bank A balance must be a curve point");
        assertTrue(bankBx != 0 && bankBx != 27_500_000 && bankBy != 27_500_000, "Bank B balance must be a curve point");

        // Blinding unlinkability: identical balance with different blinding yields a distinct curve point.
        (uint256 c1x, uint256 c1y) = enygma.pedCom(7_500_000, 11111);
        (uint256 c2x, uint256 c2y) = enygma.pedCom(7_500_000, 22222);
        assertTrue(c1x != c2x || c1y != c2y, "Blinding factors must randomize identical balances");

        // Binding integrity: 1-unit tamper changes commitment coordinates.
        (uint256 tamX, uint256 tamY) = enygma.pedCom(7_500_001, 11111);
        assertTrue(c1x != tamX || c1y != tamY, "Single-unit balance tamper must break commitment equality");

        // Homomorphic conservation on-chain: C(Bank A) + C(Bank B) + C(DvP) == C(35_000_000, 0).
        assertEq(enygma.getTotalSupply(), 35_000_000);
        assertTrue(enygma.checkTotalSumOfBalances(enygma.lastblockNum()), "Homomorphic conservation must hold");
    }

    /// @notice Check 2: Guard OFF vs ON nullifier replay defense (same-window O(1) ledger + cross-window monotonicity).
    function test_02_EnygmaV1_GuardOffVsOn_NullifierReplayProtection() public {
        uint256 n1 = uint256(keccak256("bank-a-settlement-nullifier-1"));
        uint256 n2 = uint256(keccak256("bank-b-settlement-nullifier-2"));

        vm.roll(startBlock + 1);
        assertTrue(enygma.isNullifierUnspent(n1));

        IEnygmaV1.TransferProof memory firstProof = _buildK2Proof(0, 1, 0, 1, n1, startBlock + 1);
        vm.expectEmit(true, true, true, true, address(enygma));
        emit NullifierConsumed(RESOURCE_ID, n1, startBlock + 1, IEnygmaV1.TxType.Transfer);
        assertTrue(enygma.transferBatch(firstProof, _emptyEncryptedPair()));
        assertFalse(enygma.isNullifierUnspent(n1));

        // Same-window replay attempt: block check alone is blind, O(1) consumedNullifiers guard rejects it.
        IEnygmaV1.TransferProof memory sameWindowReplay = _buildK2Proof(0, 1, 0, 1, n1, startBlock + 1);
        vm.expectRevert(bytes("Nullifier already used in pending transaction."));
        enygma.transferBatch(sameWindowReplay, _emptyEncryptedPair());

        // Advance settlement window so pendingTransactions is cleared.
        vm.roll(startBlock + 2);
        assertTrue(enygma.transferBatch(_buildK2Proof(0, 1, 0, 1, n2, startBlock + 2), _emptyEncryptedPair()));

        // Cross-window replay with original finalised block: rejected by block monotonicity.
        vm.roll(startBlock + 3);
        IEnygmaV1.TransferProof memory oldBlkReplay = _buildK2Proof(0, 1, 0, 1, n1, startBlock + 1);
        vm.expectRevert(bytes("BlockNumber in Proof was already finalised."));
        enygma.transferBatch(oldBlkReplay, _emptyEncryptedPair());

        // Cross-window replay with forged fresh block: rejected by permanent consumedNullifiers backstop.
        IEnygmaV1.TransferProof memory forgedBlkReplay = _buildK2Proof(0, 1, 0, 1, n1, startBlock + 3);
        vm.expectRevert(bytes("Nullifier already used in pending transaction."));
        enygma.transferBatch(forgedBlkReplay, _emptyEncryptedPair());
    }

    /// @notice Check 3: EnygmaDvpIntegration payment-commitment binding & selective regulatory freeze counterfactuals.
    function test_03_EnygmaDvpIntegration_GuardOffVsOn_WithdrawBindingAndFreeze() public {
        address factoryAddr = makeAddr("factory");
        address mockEnygma = makeAddr("mockEnygma");
        address mockReg = makeAddr("mockReg");
        address mockDvp = makeAddr("mockDvp");
        address mockDepVer = makeAddr("mockDepVer");
        address mockWdVer = makeAddr("mockWdVer");

        vm.etch(mockEnygma, hex"fe");
        vm.etch(mockReg, hex"fe");
        vm.etch(mockDvp, hex"fe");
        vm.etch(mockDepVer, hex"fe");
        vm.etch(mockWdVer, hex"fe");

        EnygmaDvpIntegration integration = new EnygmaDvpIntegration(mockEnygma, factoryAddr);
        vm.startPrank(factoryAddr);
        integration.addDepositToDvpVerifier(mockDepVer, 2);
        integration.addWithdrawFromDvpVerifier(mockWdVer, 2);
        integration.addDvp(mockDvp);
        integration.setVaultId(1);
        vm.stopPrank();

        vm.mockCall(mockEnygma, abi.encodeWithSignature("tokenRegistryContract()"), abi.encode(mockReg));
        vm.mockCall(mockEnygma, abi.encodeWithSignature("resourceId()"), abi.encode(RESOURCE_ID));
        vm.mockCall(mockEnygma, abi.encodeWithSignature("ownerChainId()"), abi.encode(BANK_A));
        vm.mockCall(mockReg, abi.encodeWithSelector(TokenRegistryV1.isTokenFrozenForParticipant.selector), abi.encode(false));
        vm.mockCall(mockEnygma, abi.encodeWithSelector(EnygmaV1.dvpValidateTransferInputs.selector), "");
        vm.mockCall(mockEnygma, abi.encodeWithSelector(EnygmaV1.dvpFinalisePendingTransactions.selector), "");
        vm.mockCall(mockEnygma, abi.encodeWithSelector(EnygmaV1.dvpAddPendingTransaction.selector), "");
        vm.mockCall(mockEnygma, abi.encodeWithSelector(EnygmaV1.dvpSendEvents.selector), "");
        vm.mockCall(mockEnygma, abi.encodeWithSelector(EnygmaV1.dvpSetLastblockNumPending.selector), "");
        vm.mockCall(mockDepVer, abi.encodeWithSelector(IEnygmaDepositToDvpVerifierk2.verifyProof.selector), abi.encode(true));
        vm.mockCall(mockWdVer, abi.encodeWithSelector(IEnygmaWithdrawFromDvpVerifierk2.verifyProof.selector), abi.encode(true));
        vm.mockCall(mockDvp, abi.encodeWithSelector(IDvp.depositEnygma.selector), abi.encode(true));
        vm.mockCall(mockDvp, abi.encodeWithSelector(IDvp.withdrawEnygma.selector), abi.encode(true));

        uint256 validCommitment = 0xCAFEBABE1234;
        IEnygmaDvpIntegration.WithdrawOrDepositProof memory wdProof;
        wdProof.public_signal = new uint256[](19); // 8*2 + 3
        wdProof.public_signal[18] = validCommitment;

        IDvp.ProofReceipt memory receipt;
        receipt.commitments = new uint256[](2);
        receipt.commitments[0] = validCommitment;
        receipt.commitments[1] = 0x99;

        // 1. Inflated-credit counterfactual: proof claims validCommitment while burned DvP receipt holds different commitment.
        IDvp.ProofReceipt memory tamperedReceipt;
        tamperedReceipt.commitments = new uint256[](2);
        tamperedReceipt.commitments[0] = validCommitment + 1;
        tamperedReceipt.commitments[1] = 0x99;

        vm.expectRevert(EnygmaDvpIntegration.EnygmaDvpIntegration__PaymentCommitmentMismatch.selector);
        integration.withdrawFromDvp(wdProof, new bytes[](0), tamperedReceipt, "");

        // 2. Zero payment commitment & zero deposit hashCommitment guards.
        IEnygmaDvpIntegration.WithdrawOrDepositProof memory zeroProof;
        zeroProof.public_signal = new uint256[](19);
        IDvp.ProofReceipt memory zeroReceipt;
        zeroReceipt.commitments = new uint256[](1);
        zeroReceipt.commitments[0] = 0;

        vm.expectRevert(EnygmaDvpIntegration.EnygmaDvpIntegration__ZeroPaymentCommitment.selector);
        integration.withdrawFromDvp(zeroProof, new bytes[](0), zeroReceipt, "");

        vm.expectRevert(EnygmaDvpIntegration.EnygmaDvpIntegration__ZeroHashCommitment.selector);
        integration.depositToDvp(zeroProof, new bytes[](0), "");

        // 3. Empty public_signal guard (no underflow panic).
        IEnygmaDvpIntegration.WithdrawOrDepositProof memory emptyProof;
        vm.expectRevert(EnygmaDvpIntegration.EnygmaDvpIntegration__EmptyPublicSignals.selector);
        integration.withdrawFromDvp(emptyProof, new bytes[](0), receipt, "");

        // 4. Selective freeze ON: sanctioned participant blocked on both depositToDvp and withdrawFromDvp.
        vm.mockCall(mockReg, abi.encodeWithSelector(TokenRegistryV1.isTokenFrozenForParticipant.selector), abi.encode(true));

        vm.expectRevert(EnygmaDvpIntegration.EnygmaDvpIntegration__TokenFrozen.selector);
        integration.depositToDvp(wdProof, new bytes[](0), "");

        vm.expectRevert(EnygmaDvpIntegration.EnygmaDvpIntegration__TokenFrozen.selector);
        integration.withdrawFromDvp(wdProof, new bytes[](0), receipt, "");

        // 5. Freeze cleared (compliant peer): deposit & bound withdraw both succeed cleanly.
        vm.mockCall(mockReg, abi.encodeWithSelector(TokenRegistryV1.isTokenFrozenForParticipant.selector), abi.encode(false));
        assertTrue(integration.depositToDvp(wdProof, new bytes[](0), ""));
        assertTrue(integration.withdrawFromDvp(wdProof, new bytes[](0), receipt, ""));
    }

    struct DvpFixture {
        Dvp dvp;
        DvpTeleport teleport;
        LocalPoseidonStub poseidon;
        LocalStatefulCoinVault cashVault;
        LocalStatefulCoinVault bondVault;
        address cashToken;
        address bondToken;
    }

    function _deployDvpFixture() internal returns (DvpFixture memory fx) {
        address admin = makeAddr("ADMIN");
        fx.cashToken = makeAddr("CASH_ENYGMA_TOKEN");
        fx.bondToken = makeAddr("BOND_ERC721_TOKEN");

        RaylsAccessManagerV1 mgrImpl = new RaylsAccessManagerV1();
        RaylsAccessManagerV1 manager = RaylsAccessManagerV1(
            address(new ERC1967Proxy(address(mgrImpl), abi.encodeCall(RaylsAccessManagerV1.initialize, (admin))))
        );

        vm.startPrank(admin);
        uint64 enygmaCreatorRole = manager.registerRole("ENYGMA_CREATOR");
        uint64 coinVaultRole = manager.registerRole("COIN_VAULT");
        uint64 dvpContractRole = manager.registerRole("DVP_CONTRACT");
        uint64 factoryAdminRole = manager.registerRole("FACTORY_ADMIN");
        manager.setRoleAdmin(enygmaCreatorRole, factoryAdminRole);
        manager.setRoleAdmin(coinVaultRole, factoryAdminRole);
        vm.stopPrank();

        fx.poseidon = new LocalPoseidonStub();
        fx.teleport = new DvpTeleport(address(manager));

        vm.prank(admin);
        fx.dvp = new Dvp(
            address(fx.poseidon),
            makeAddr("ENYGMA_FACTORY"),
            makeAddr("DVP721_FACTORY"),
            makeAddr("DVP1155_FACTORY"),
            address(fx.teleport),
            address(manager)
        );

        bytes4[] memory tpSels = new bytes4[](4);
        tpSels[0] = DvpTeleport.emitSwapInitiated.selector;
        tpSels[1] = DvpTeleport.emitSwapCompleted.selector;
        tpSels[2] = DvpTeleport.emitSwapCancelled.selector;
        tpSels[3] = DvpTeleport.emitSwapTimedOut.selector;
        uint64[] memory tpRoles = new uint64[](1);
        tpRoles[0] = dvpContractRole;

        vm.startPrank(admin);
        manager.grantRole(factoryAdminRole, address(fx.dvp), 0);
        manager.grantRole(dvpContractRole, address(fx.dvp), 0);
        manager.addFunctionAllowedRoles(address(fx.teleport), tpSels, tpRoles);
        manager.grantContractScopedRole(TOKEN_OWNER, admin, address(fx.dvp), 0);

        fx.dvp.registerAssetGroup(address(new LocalAssetGroupStub()), "FUNGIBLES", true, 16);
        fx.dvp.registerAssetGroup(address(new LocalAssetGroupStub()), "NON_FUNGIBLES", false, 16);
        fx.dvp.registerSwapGroupPair(0, 1);

        fx.cashVault = new LocalStatefulCoinVault();
        fx.bondVault = new LocalStatefulCoinVault();
        fx.dvp.registerVault(address(fx.cashVault), fx.cashToken, 16);
        fx.dvp.registerVault(address(fx.bondVault), fx.bondToken, 16);
        vm.stopPrank();
    }

    function _runAtomicPath(DvpFixture memory fx, uint256 passphraseA) internal {
        bytes32 sharedIdA = keccak256("SWAP-BANK-A-BANK-B-001");
        IDvp.ProofReceipt memory cashReceipt = _makeSwapReceipt(0, 0x1111, 0xAA01, 0xBB01, 0xAA99);
        IDvp.ProofReceipt memory bondReceipt = _makeSwapReceipt(0, 0x2222, 0xBB01, 0xAA01, 0xBB99);

        // Input guards: zero revertCommitment and zero passphrase must revert.
        IDvp.ProofReceipt memory badRevertReceipt = _makeSwapReceipt(0, 0x1111, 0xAA01, 0xBB01, 0);
        vm.expectRevert(Dvp.Dvp__InvalidRevertCommitment.selector);
        fx.dvp.initiateSwap(sharedIdA, hex"01", hex"02", fx.cashToken, IDvp.SwapProofType.Payment, badRevertReceipt, 2 days, passphraseA);

        vm.expectRevert(Dvp.Dvp__InvalidPassphrase.selector);
        fx.dvp.initiateSwap(sharedIdA, hex"01", hex"02", fx.cashToken, IDvp.SwapProofType.Payment, cashReceipt, 2 days, 0);

        // Initiate swap (Step 3): locks Bank A cash nullifier without spending it yet.
        fx.dvp.initiateSwap(sharedIdA, hex"ae5256", hex"4d4c4b454d", fx.cashToken, IDvp.SwapProofType.Payment, cashReceipt, 2 days, passphraseA);
        assertTrue(fx.cashVault.locked(0, 0x1111), "Cash nullifier must be locked while swap is pending");
        assertFalse(fx.cashVault.nullified(0, 0x1111), "Cash nullifier must not be spent before completion");

        // Duplicate sharedId rejected.
        vm.expectRevert(Dvp.Dvp__SwapAlreadyExists.selector);
        fx.dvp.initiateSwap(sharedIdA, hex"01", hex"02", fx.cashToken, IDvp.SwapProofType.Payment, cashReceipt, 2 days, passphraseA);

        // Mismatched responder commitment/message fails cross-receipt dvpId lookup.
        IDvp.ProofReceipt memory wrongBondReceipt = _makeSwapReceipt(0, 0x2222, 0xBB02, 0xAA01, 0xBB99);
        vm.expectRevert(Dvp.Dvp__SwapNotFound.selector);
        fx.dvp.completeSwap(sharedIdA, fx.bondToken, IDvp.SwapProofType.Delivery, wrongBondReceipt, hex"ff");

        // Atomic completion (Step 4): unlocks cash nullifier, settles both commitments, nullifies both old coins in 1 tx.
        vm.expectEmit(true, true, false, false, address(fx.dvp));
        emit Settled(0xAA01, 0xBB01);
        fx.dvp.completeSwap(sharedIdA, fx.bondToken, IDvp.SwapProofType.Delivery, bondReceipt, hex"c0a1");

        assertFalse(fx.cashVault.locked(0, 0x1111), "Cash lock cleared after atomic settlement");
        assertTrue(fx.cashVault.nullified(0, 0x1111), "Cash input nullified atomically");
        assertTrue(fx.bondVault.nullified(0, 0x2222), "Bond input nullified atomically");
        assertEq(fx.cashVault.registeredCommitmentsCount(), 1);
        assertEq(fx.bondVault.registeredCommitmentsCount(), 1);

        // Replaying completeSwap on an already settled swap reverts.
        vm.expectRevert(Dvp.Dvp__SwapNotPending.selector);
        fx.dvp.completeSwap(sharedIdA, fx.bondToken, IDvp.SwapProofType.Delivery, bondReceipt, hex"c0a1");
    }

    function _runStallRecoveryPaths(DvpFixture memory fx, uint256 preimageA, uint256 passphraseA) internal {
        // Path B: Counterparty Stall Recovery via cancelSwap (Passphrase Guard)
        bytes32 sharedIdCancel = keccak256("SWAP-STALL-CANCEL-002");
        IDvp.ProofReceipt memory cancelReceipt = _makeSwapReceipt(0, 0x3333, 0xCC01, 0xDD01, 0xCC99);
        fx.dvp.initiateSwap(sharedIdCancel, hex"01", hex"02", fx.cashToken, IDvp.SwapProofType.Payment, cancelReceipt, 2 days, passphraseA);

        vm.expectRevert(Dvp.Dvp__InvalidPassphrase.selector);
        fx.dvp.cancelSwap(sharedIdCancel, preimageA + 1);

        vm.expectEmit(true, false, false, false, address(fx.teleport));
        emit SwapCancelled(sharedIdCancel);
        fx.dvp.cancelSwap(sharedIdCancel, preimageA);
        assertFalse(fx.cashVault.locked(0, 0x3333));
        assertTrue(fx.cashVault.nullified(0, 0x3333));
        assertEq(fx.cashVault.registeredCommitments(1), 0xCC99);

        // Path C: Counterparty Stall Recovery via expireSwap (Timeout Window)
        bytes32 sharedIdExpire = keccak256("SWAP-STALL-EXPIRE-003");
        IDvp.ProofReceipt memory expireReceipt = _makeSwapReceipt(0, 0x4444, 0xEE01, 0xFF01, 0xEE99);
        fx.dvp.initiateSwap(sharedIdExpire, hex"01", hex"02", fx.cashToken, IDvp.SwapProofType.Payment, expireReceipt, 2 days, passphraseA);

        vm.expectRevert(Dvp.Dvp__SwapNotExpired.selector);
        fx.dvp.expireSwap(sharedIdExpire);

        vm.warp(block.timestamp + 2 days);
        assertTrue(fx.dvp.isSwapExpired(sharedIdExpire));
        vm.expectEmit(true, false, false, false, address(fx.teleport));
        emit SwapTimedOut(sharedIdExpire);
        fx.dvp.expireSwap(sharedIdExpire);
        assertFalse(fx.cashVault.locked(0, 0x4444));
        assertTrue(fx.cashVault.nullified(0, 0x4444));
        assertEq(fx.cashVault.registeredCommitments(2), 0xEE99);
    }

    /// @notice Check 4: Real Dvp.sol atomic swap settlement (initiateSwap -> completeSwap)
    ///         plus counterparty stall recovery via cancelSwap and expireSwap.
    function test_04_Dvp_AtomicSwapLifecycleAndStallRecovery() public {
        DvpFixture memory fx = _deployDvpFixture();
        uint256 preimageA = 77777;
        uint256 passphraseA = fx.poseidon.poseidon([preimageA, preimageA]);
        _runAtomicPath(fx, passphraseA);
        _runStallRecoveryPaths(fx, preimageA, passphraseA);
    }

    function _makeSwapReceipt(
        uint256 treeNo,
        uint256 nullifier,
        uint256 outCommitment,
        uint256 expectedCounterpartyCommitment,
        uint256 revertCommitment
    ) internal pure returns (IDvp.ProofReceipt memory r) {
        r.treeNumbers = new uint256[](1);
        r.treeNumbers[0] = treeNo;
        r.nullifiers = new uint256[](1);
        r.nullifiers[0] = nullifier;
        r.commitments = new uint256[](1);
        r.commitments[0] = outCommitment;
        r.merkleRoots = new uint256[](1);
        r.merkleRoots[0] = 0x1234;
        r.message = expectedCounterpartyCommitment;
        r.revertCommitment = revertCommitment;
    }

    /// @notice Check 5: Verifies 8k + 3 Groth16 verifier dispatch across k = 2..6 and rejects invalid k/lengths.
    function test_05_EnygmaDvpIntegration_VerifierLayoutAndKBounds() public {
        address factoryAddr = makeAddr("factoryK");
        address mockEnygma = makeAddr("mockEnygmaK");
        address mockReg = makeAddr("mockRegK");
        address mockDvp = makeAddr("mockDvpK");

        vm.etch(mockEnygma, hex"fe");
        vm.etch(mockReg, hex"fe");
        vm.etch(mockDvp, hex"fe");

        EnygmaDvpIntegration integration = new EnygmaDvpIntegration(mockEnygma, factoryAddr);
        vm.startPrank(factoryAddr);
        integration.addDvp(mockDvp);
        integration.setVaultId(1);

        // Unsupported k bounds (< 2 or > 6) must revert.
        vm.expectRevert(abi.encodeWithSelector(EnygmaDvpIntegration.EnygmaDvpIntegration__UnsupportedK.selector, uint8(1)));
        integration.addWithdrawFromDvpVerifier(makeAddr("v1"), 1);

        vm.expectRevert(abi.encodeWithSelector(EnygmaDvpIntegration.EnygmaDvpIntegration__UnsupportedK.selector, uint8(7)));
        integration.addWithdrawFromDvpVerifier(makeAddr("v7"), 7);

        // Register verifiers for k = 2, 3, 5, 6 (intentionally omit k = 4 to test VerifierNotSet).
        address v2 = makeAddr("verK2");
        address v3 = makeAddr("verK3");
        address v5 = makeAddr("verK5");
        address v6 = makeAddr("verK6");
        vm.etch(v2, hex"fe");
        vm.etch(v3, hex"fe");
        vm.etch(v5, hex"fe");
        vm.etch(v6, hex"fe");

        integration.addWithdrawFromDvpVerifier(v2, 2);
        integration.addWithdrawFromDvpVerifier(v3, 3);
        integration.addWithdrawFromDvpVerifier(v5, 5);
        integration.addWithdrawFromDvpVerifier(v6, 6);
        vm.stopPrank();

        vm.mockCall(mockEnygma, abi.encodeWithSignature("tokenRegistryContract()"), abi.encode(mockReg));
        vm.mockCall(mockEnygma, abi.encodeWithSignature("resourceId()"), abi.encode(RESOURCE_ID));
        vm.mockCall(mockEnygma, abi.encodeWithSignature("ownerChainId()"), abi.encode(BANK_A));
        vm.mockCall(mockReg, abi.encodeWithSelector(TokenRegistryV1.isTokenFrozenForParticipant.selector), abi.encode(false));
        vm.mockCall(mockEnygma, abi.encodeWithSelector(EnygmaV1.dvpValidateTransferInputs.selector), "");
        vm.mockCall(mockEnygma, abi.encodeWithSelector(EnygmaV1.dvpFinalisePendingTransactions.selector), "");
        vm.mockCall(mockEnygma, abi.encodeWithSelector(EnygmaV1.dvpAddPendingTransaction.selector), "");
        vm.mockCall(mockEnygma, abi.encodeWithSelector(EnygmaV1.dvpSendEvents.selector), "");
        vm.mockCall(mockEnygma, abi.encodeWithSelector(EnygmaV1.dvpSetLastblockNumPending.selector), "");
        vm.mockCall(mockDvp, abi.encodeWithSelector(IDvp.withdrawEnygma.selector), abi.encode(true));

        vm.mockCall(v2, abi.encodeWithSelector(IEnygmaWithdrawFromDvpVerifierk2.verifyProof.selector), abi.encode(true));
        vm.mockCall(v3, abi.encodeWithSelector(IEnygmaWithdrawFromDvpVerifierk3.verifyProof.selector), abi.encode(true));
        vm.mockCall(v5, abi.encodeWithSelector(IEnygmaWithdrawFromDvpVerifierk5.verifyProof.selector), abi.encode(true));
        vm.mockCall(v6, abi.encodeWithSelector(IEnygmaWithdrawFromDvpVerifierk6.verifyProof.selector), abi.encode(true));

        uint256 payCom = 0x5555AA;
        IDvp.ProofReceipt memory rcpt;
        rcpt.commitments = new uint256[](1);
        rcpt.commitments[0] = payCom;

        // Verify exact 8k + 3 dispatch for k = 2 (19), 3 (27), 5 (43), 6 (51).
        uint256[4] memory lens = [uint256(19), uint256(27), uint256(43), uint256(51)];
        for (uint256 i = 0; i < lens.length; i++) {
            IEnygmaDvpIntegration.WithdrawOrDepositProof memory p;
            p.public_signal = new uint256[](lens[i]);
            p.public_signal[lens[i] - 1] = payCom;
            assertTrue(integration.withdrawFromDvp(p, new bytes[](0), rcpt, ""));
        }

        // k = 4 (35 signals) has no verifier registered -> VerifierNotSet(4).
        IEnygmaDvpIntegration.WithdrawOrDepositProof memory p4;
        p4.public_signal = new uint256[](35);
        p4.public_signal[34] = payCom;
        vm.expectRevert(abi.encodeWithSelector(EnygmaDvpIntegration.EnygmaDvpIntegration__VerifierNotSet.selector, uint8(4)));
        integration.withdrawFromDvp(p4, new bytes[](0), rcpt, "");

        // Non-(8k+3) signal length (20 -> 19 stripped) -> InvalidPublicSignalLength(19).
        IEnygmaDvpIntegration.WithdrawOrDepositProof memory pBad;
        pBad.public_signal = new uint256[](20);
        pBad.public_signal[19] = payCom;
        vm.expectRevert(abi.encodeWithSelector(EnygmaDvpIntegration.EnygmaDvpIntegration__InvalidPublicSignalLength.selector, uint256(19)));
        integration.withdrawFromDvp(pBad, new bytes[](0), rcpt, "");
    }
}
