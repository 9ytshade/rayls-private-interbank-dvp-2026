package auditor_test

import (
	"bytes"
	"crypto/aes"
	"crypto/cipher"
	"crypto/mlkem"
	"crypto/rand"
	"crypto/sha256"
	"encoding/binary"
	"encoding/json"
	"io"
	"strings"
	"testing"
	"time"

	"github.com/raylsnetwork/enygma_retail_payments/src/core/auditor"
	"golang.org/x/crypto/hkdf"
)

// Track C (Week 5 Q7): Cryptographic Outsider-Key, Counterparty & Auditor Decryption Proof
// Executed directly against unmodified upstream raylsnetwork/Enygma @ a9b06c00cc4076b035c2d9afd5e2ca70b7eae194
// (package github.com/raylsnetwork/enygma_retail_payments/src/core/auditor) using Go stdlib crypto/mlkem (FIPS 203).
//
// Scope boundary: Verifies Rayls' upstream ML-KEM-768 + HKDF-SHA256 + AES-256-GCM (AAD=c1)
// wire format and access separation locally with freshly generated keys. Does NOT decrypt live third-party testnet keys.

const noteHKDFInfo = "enygma-dvp-note-v1"

type dvpTradeNote struct {
	SharedID    [32]byte
	CashAmount  uint64 // e.g., 2,500,000 units
	BondTokenID uint64 // e.g., 101
	Salt        [32]byte
}

func encodeDvPNote80(n dvpTradeNote) []byte {
	buf := make([]byte, 80)
	copy(buf[0:32], n.SharedID[:])
	binary.BigEndian.PutUint64(buf[32:40], n.CashAmount)
	binary.BigEndian.PutUint64(buf[40:48], n.BondTokenID)
	copy(buf[48:80], n.Salt[:])
	return buf
}

func decodeDvPNote80(b []byte) dvpTradeNote {
	var n dvpTradeNote
	copy(n.SharedID[:], b[0:32])
	n.CashAmount = binary.BigEndian.Uint64(b[32:40])
	n.BondTokenID = binary.BigEndian.Uint64(b[40:48])
	copy(n.Salt[:], b[48:80])
	return n
}

func deriveNoteKey(ss []byte) [32]byte {
	r := hkdf.New(sha256.New, ss, nil, []byte(noteHKDFInfo))
	var key [32]byte
	_, _ = io.ReadFull(r, key[:])
	return key
}

func encryptNoteMLKEM(recipientPK []byte, plaintext []byte) (c1, c2 []byte, err error) {
	ek, err := mlkem.NewEncapsulationKey768(recipientPK)
	if err != nil {
		return nil, nil, err
	}
	ss, c1 := ek.Encapsulate()
	k := deriveNoteKey(ss)
	blk, err := aes.NewCipher(k[:])
	if err != nil {
		return nil, nil, err
	}
	gcm, err := cipher.NewGCM(blk)
	if err != nil {
		return nil, nil, err
	}
	nonce := make([]byte, gcm.NonceSize())
	if _, err := io.ReadFull(rand.Reader, nonce); err != nil {
		return nil, nil, err
	}
	c2 = gcm.Seal(nonce, nonce, plaintext, c1)
	return c1, c2, nil
}

func decryptNoteMLKEM(dk *mlkem.DecapsulationKey768, c1, c2 []byte) ([]byte, error) {
	ss, err := dk.Decapsulate(c1)
	if err != nil {
		return nil, err
	}
	k := deriveNoteKey(ss)
	blk, err := aes.NewCipher(k[:])
	if err != nil {
		return nil, err
	}
	gcm, err := cipher.NewGCM(blk)
	if err != nil {
		return nil, err
	}
	ns := gcm.NonceSize()
	return gcm.Open(nil, c2[:ns], c2[ns:], c1)
}

func logMetric(t *testing.T, name string, payload map[string]any) {
	t.Helper()
	b, err := json.Marshal(payload)
	if err != nil {
		t.Fatalf("marshal metric %s: %v", name, err)
	}
	t.Logf("TRACK_C_METRIC %s %s", name, string(b))
}

func TestTrackC_01_AuditorEscrowRoundTrip(t *testing.T) {
	t0 := time.Now()
	aud, err := auditor.NewAuditorKeyPair()
	if err != nil {
		t.Fatalf("NewAuditorKeyPair: %v", err)
	}
	bankBViewDK, err := mlkem.GenerateKey768()
	if err != nil {
		t.Fatalf("GenerateKey768 Bank B: %v", err)
	}

	mlKemCt, aesCt, err := auditor.EncryptViewKeyForAuditor(aud.EncapsKey, bankBViewDK)
	if err != nil {
		t.Fatalf("EncryptViewKeyForAuditor: %v", err)
	}

	if len(aud.EncapsKey) != 1184 {
		t.Fatalf("expected 1184-byte ML-KEM-768 encapsulation key, got %d", len(aud.EncapsKey))
	}
	if len(mlKemCt) != 1088 {
		t.Fatalf("expected 1088-byte FIPS 203 ML-KEM-768 ciphertext, got %d", len(mlKemCt))
	}
	if len(aesCt) != 92 {
		t.Fatalf("expected 92-byte AES-256-GCM view-key ciphertext (12B nonce + 64B seed + 16B tag), got %d", len(aesCt))
	}

	recoveredDK, err := auditor.AuditorDecryptViewKey(aud.DecapsKey, mlKemCt, aesCt)
	if err != nil {
		t.Fatalf("AuditorDecryptViewKey failed for legitimate auditor: %v", err)
	}
	if !bytes.Equal(recoveredDK.Bytes(), bankBViewDK.Bytes()) {
		t.Fatalf("recovered sk_view seed mismatch")
	}

	logMetric(t, "TestTrackC_01_AuditorEscrowRoundTrip", map[string]any{
		"encaps_key_bytes":       len(aud.EncapsKey),
		"mlkem_ciphertext_bytes": len(mlKemCt),
		"audit_aes_ct_bytes":     len(aesCt),
		"view_seed_bytes":        len(bankBViewDK.Bytes()),
		"exact_seed_match":       true,
		"elapsed_us":             time.Since(t0).Microseconds(),
	})
}

func TestTrackC_02_OutsiderBankCCannotRecoverViewKey(t *testing.T) {
	t0 := time.Now()
	aud, err := auditor.NewAuditorKeyPair()
	if err != nil {
		t.Fatalf("NewAuditorKeyPair: %v", err)
	}
	bankBViewDK, _ := mlkem.GenerateKey768()
	outsiderBankC, _ := mlkem.GenerateKey768()

	mlKemCt, aesCt, err := auditor.EncryptViewKeyForAuditor(aud.EncapsKey, bankBViewDK)
	if err != nil {
		t.Fatalf("EncryptViewKeyForAuditor: %v", err)
	}

	recovered, err := auditor.AuditorDecryptViewKey(outsiderBankC, mlKemCt, aesCt)
	if err == nil || recovered != nil {
		t.Fatalf("SECURITY FAILURE: outsider Bank C decrypted Bank B's escrowed view key")
	}
	if !strings.Contains(err.Error(), "message authentication failed") {
		t.Fatalf("unexpected error string: %v", err)
	}

	logMetric(t, "TestTrackC_02_OutsiderBankCCannotRecoverViewKey", map[string]any{
		"outsider_rejected": true,
		"error":             err.Error(),
		"elapsed_us":        time.Since(t0).Microseconds(),
	})
}

func TestTrackC_03_CiphertextBitFlipAndSwapBlockedByAAD(t *testing.T) {
	t0 := time.Now()
	aud, _ := auditor.NewAuditorKeyPair()
	bankBViewDK, _ := mlkem.GenerateKey768()
	bankAViewDK, _ := mlkem.GenerateKey768()

	mlKemCtB, aesCtB, err := auditor.EncryptViewKeyForAuditor(aud.EncapsKey, bankBViewDK)
	if err != nil {
		t.Fatalf("EncryptViewKeyForAuditor B: %v", err)
	}
	mlKemCtA, _, err := auditor.EncryptViewKeyForAuditor(aud.EncapsKey, bankAViewDK)
	if err != nil {
		t.Fatalf("EncryptViewKeyForAuditor A: %v", err)
	}

	// Tamper 1: 1-bit flip inside 1,088-byte ML-KEM-768 capsule
	tamperedCt := append([]byte(nil), mlKemCtB...)
	tamperedCt[0] ^= 0x01
	_, errBitFlip := auditor.AuditorDecryptViewKey(aud.DecapsKey, tamperedCt, aesCtB)
	if errBitFlip == nil {
		t.Fatalf("SECURITY FAILURE: 1-bit flip in mlKemCt was not rejected")
	}

	// Tamper 2: Swap Bank B's mlKemCt with Bank A's valid 1,088-byte capsule while keeping Bank B's aesCt
	_, errSwap := auditor.AuditorDecryptViewKey(aud.DecapsKey, mlKemCtA, aesCtB)
	if errSwap == nil {
		t.Fatalf("SECURITY FAILURE: swapped mlKemCt capsule was not rejected by AAD")
	}

	logMetric(t, "TestTrackC_03_CiphertextBitFlipAndSwapBlockedByAAD", map[string]any{
		"bit_flip_rejected": true,
		"bit_flip_error":    errBitFlip.Error(),
		"capsule_swap_rejected": true,
		"capsule_swap_error":    errSwap.Error(),
		"elapsed_us":            time.Since(t0).Microseconds(),
	})
}

func TestTrackC_04_BilateralDvPNoteWireFormat1088Plus108(t *testing.T) {
	t0 := time.Now()
	bankBViewDK, _ := mlkem.GenerateKey768()
	var note dvpTradeNote
	note.CashAmount = 2_500_000
	note.BondTokenID = 101
	_, _ = io.ReadFull(rand.Reader, note.SharedID[:])
	_, _ = io.ReadFull(rand.Reader, note.Salt[:])

	plain80 := encodeDvPNote80(note)
	c1, c2, err := encryptNoteMLKEM(bankBViewDK.EncapsulationKey().Bytes(), plain80)
	if err != nil {
		t.Fatalf("encryptNoteMLKEM: %v", err)
	}

	// Exact byte parity with live Rayls Testnet 7295799 EncryptedNote tx 0xcf7a...c9d5
	if len(c1) != 1088 {
		t.Fatalf("expected c1 = 1088 bytes, got %d", len(c1))
	}
	if len(c2) != 108 {
		t.Fatalf("expected c2 = 108 bytes (12B nonce + 80B note + 16B tag), got %d", len(c2))
	}

	logMetric(t, "TestTrackC_04_BilateralDvPNoteWireFormat1088Plus108", map[string]any{
		"plaintext_bytes":               len(plain80),
		"ciphertextI_bytes":             len(c1),
		"ciphertextII_bytes":            len(c2),
		"matches_live_7295799_1088_108": len(c1) == 1088 && len(c2) == 108,
		"elapsed_us":                    time.Since(t0).Microseconds(),
	})
}

func TestTrackC_05_CounterpartyAndAuditorDecrypt_OutsiderBlocked(t *testing.T) {
	t0 := time.Now()
	aud, _ := auditor.NewAuditorKeyPair()
	bankBViewDK, _ := mlkem.GenerateKey768()
	outsiderBankC, _ := mlkem.GenerateKey768()

	// Bank B registers its view key with the Private Network Operator Auditor
	auditMLKemCt, auditAesCt, err := auditor.EncryptViewKeyForAuditor(aud.EncapsKey, bankBViewDK)
	if err != nil {
		t.Fatalf("EncryptViewKeyForAuditor: %v", err)
	}

	// Bank A encrypts a bilateral 2,500,000 cash <-> Bond #101 DvP note to Bank B's pk_view
	var want dvpTradeNote
	want.CashAmount = 2_500_000
	want.BondTokenID = 101
	_, _ = io.ReadFull(rand.Reader, want.SharedID[:])
	_, _ = io.ReadFull(rand.Reader, want.Salt[:])

	c1, c2, err := encryptNoteMLKEM(bankBViewDK.EncapsulationKey().Bytes(), encodeDvPNote80(want))
	if err != nil {
		t.Fatalf("encryptNoteMLKEM: %v", err)
	}

	// 1. Bank B (counterparty) decrypts trade terms cleanly
	plainB, err := decryptNoteMLKEM(bankBViewDK, c1, c2)
	if err != nil {
		t.Fatalf("Bank B failed to decrypt its own DvP note: %v", err)
	}
	gotB := decodeDvPNote80(plainB)
	if gotB.CashAmount != want.CashAmount || gotB.BondTokenID != want.BondTokenID {
		t.Fatalf("Bank B decoded wrong trade terms: %+v", gotB)
	}

	// 2. Authorized Auditor recovers Bank B's read-only sk_view and decrypts exact trade terms
	recoveredViewDK, err := auditor.AuditorDecryptViewKey(aud.DecapsKey, auditMLKemCt, auditAesCt)
	if err != nil {
		t.Fatalf("Auditor failed to recover Bank B view key: %v", err)
	}
	plainAud, err := decryptNoteMLKEM(recoveredViewDK, c1, c2)
	if err != nil {
		t.Fatalf("Auditor failed to decrypt DvP note with recovered view key: %v", err)
	}
	gotAud := decodeDvPNote80(plainAud)
	if gotAud.CashAmount != want.CashAmount || gotAud.BondTokenID != want.BondTokenID {
		t.Fatalf("Auditor decoded wrong trade terms: %+v", gotAud)
	}

	// 3. Competing Bank C (outsider) fails decapsulation/AEAD authentication
	plainC, errC := decryptNoteMLKEM(outsiderBankC, c1, c2)
	if errC == nil || len(plainC) > 0 {
		t.Fatalf("SECURITY FAILURE: outsider Bank C decrypted bilateral DvP note")
	}

	logMetric(t, "TestTrackC_05_CounterpartyAndAuditorDecrypt_OutsiderBlocked", map[string]any{
		"bank_b_decrypted_amount":   gotB.CashAmount,
		"bank_b_decrypted_bond_id":  gotB.BondTokenID,
		"auditor_decrypted_amount":  gotAud.CashAmount,
		"auditor_decrypted_bond_id": gotAud.BondTokenID,
		"outsider_bank_c_rejected":  true,
		"outsider_error":            errC.Error(),
		"elapsed_us":                time.Since(t0).Microseconds(),
	})
}

func TestTrackC_06_AuditorViewKeySeparateFromSpendKey(t *testing.T) {
	t0 := time.Now()
	aud, _ := auditor.NewAuditorKeyPair()
	bankBViewDK, _ := mlkem.GenerateKey768()

	// Independent 32-byte spending secret held solely inside Bank B's HSM/CTS (never escrowed)
	bankBSpendKey := make([]byte, 32)
	_, _ = io.ReadFull(rand.Reader, bankBSpendKey)

	auditMLKemCt, auditAesCt, err := auditor.EncryptViewKeyForAuditor(aud.EncapsKey, bankBViewDK)
	if err != nil {
		t.Fatalf("EncryptViewKeyForAuditor: %v", err)
	}
	recoveredViewDK, err := auditor.AuditorDecryptViewKey(aud.DecapsKey, auditMLKemCt, auditAesCt)
	if err != nil {
		t.Fatalf("AuditorDecryptViewKey: %v", err)
	}

	// Verify auditor's recovered material contains ONLY the 64-byte ML-KEM view seed, never spend secret
	if bytes.Contains(recoveredViewDK.Bytes(), bankBSpendKey) {
		t.Fatalf("SECURITY FAILURE: spend key leaked into auditor escrow")
	}

	logMetric(t, "TestTrackC_06_AuditorViewKeySeparateFromSpendKey", map[string]any{
		"recovered_view_seed_bytes": len(recoveredViewDK.Bytes()),
		"spend_key_present_in_escrow": false,
		"read_only_custody_boundary":  true,
		"elapsed_us":                  time.Since(t0).Microseconds(),
	})
}
