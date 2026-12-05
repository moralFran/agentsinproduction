//
// Copyright 2026 The Sigstore Authors.
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

// V08 PROOF ADAPTATION, written by us on 29/11/2026; not part of sigstore.
//
// Derived from TestVerifySignatureRoundTrip in pkg/signature/kms/azure/signer_roundtrip_test.go,
// added by the fix sigstore/sigstore#2410 (5b3d739). Same round trip (SignMessage -> VerifySignature
// with real ECDSA behind a mock Key Vault that speaks fixed-width r||s, 10 signatures per curve), with
// two changes:
//   - EC keys only (RSA support is what #2355 added; it is not the bug under test);
//   - the mock only issues signatures whose r and s are distinct and both full width (no leading zero
//     byte), so the result never depends on zero-padding r and s. Missing padding is a defect that
//     predates #2355 (signer.go at b34fd13 appends r.Bytes() and s.Bytes() unpadded) and is outside
//     this case.
// What it can catch is r and s being mixed up: #2355 rebuilt the raw signature as r||r.
// All names carry a v08 prefix so the file compiles next to the fix's own test file.

package azure

import (
	"bytes"
	"context"
	"crypto"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"math/big"
	"testing"

	"github.com/Azure/azure-sdk-for-go/sdk/azcore/to"
	"github.com/Azure/azure-sdk-for-go/sdk/security/keyvault/azkeys"
	"github.com/jellydator/ttlcache/v3"
)

func v08CoordSize(c elliptic.Curve) int { return (c.Params().BitSize + 7) / 8 }

func v08CurveName(c elliptic.Curve) azkeys.CurveName {
	switch c {
	case elliptic.P384():
		return azkeys.CurveNameP384
	case elliptic.P521():
		return azkeys.CurveNameP521
	default:
		return azkeys.CurveNameP256
	}
}

// v08FullWidthKVClient performs real ECDSA signing and verification in Azure Key Vault's raw
// fixed-width r||s format, and records what the last Verify call received.
type v08FullWidthKVClient struct {
	testKVClient
	ec *ecdsa.PrivateKey

	lastLenOK         bool // the raw signature had length 2*coordSize
	lastSecondHalfIsR bool // its second half equalled its first half (r||r)
}

func (c *v08FullWidthKVClient) GetKey(_ context.Context, _, _ string, _ *azkeys.GetKeyOptions) (azkeys.GetKeyResponse, error) {
	size := v08CoordSize(c.ec.Curve)
	x := make([]byte, size)
	y := make([]byte, size)
	c.ec.X.FillBytes(x)
	c.ec.Y.FillBytes(y)
	kid := azkeys.ID("https://honk-vault.vault.azure.net/keys/honk-key/abc123")
	return azkeys.GetKeyResponse{KeyBundle: azkeys.KeyBundle{Key: &azkeys.JSONWebKey{
		KID:    &kid,
		Kty:    to.Ptr(azkeys.KeyTypeEC),
		Crv:    to.Ptr(v08CurveName(c.ec.Curve)),
		X:      x,
		Y:      y,
		KeyOps: []*azkeys.KeyOperation{to.Ptr(azkeys.KeyOperationSign), to.Ptr(azkeys.KeyOperationVerify)},
	}}}, nil
}

// Sign re-signs until r and s are distinct and both full width, so no padding is ever needed.
func (c *v08FullWidthKVClient) Sign(_ context.Context, _, _ string, params azkeys.SignParameters, _ *azkeys.SignOptions) (azkeys.SignResponse, error) {
	size := v08CoordSize(c.ec.Curve)
	for {
		r, s, err := ecdsa.Sign(rand.Reader, c.ec, params.Value)
		if err != nil {
			return azkeys.SignResponse{}, err
		}
		if r.Cmp(s) == 0 || len(r.Bytes()) != size || len(s.Bytes()) != size {
			continue
		}
		raw := make([]byte, 2*size)
		r.FillBytes(raw[:size])
		s.FillBytes(raw[size:])
		return azkeys.SignResponse{KeyOperationResult: azkeys.KeyOperationResult{Result: raw}}, nil
	}
}

func (c *v08FullWidthKVClient) Verify(_ context.Context, _, _ string, params azkeys.VerifyParameters, _ *azkeys.VerifyOptions) (azkeys.VerifyResponse, error) {
	size := v08CoordSize(c.ec.Curve)
	sig := params.Signature
	c.lastLenOK = len(sig) == 2*size
	c.lastSecondHalfIsR = c.lastLenOK && bytes.Equal(sig[:size], sig[size:])
	ok := false
	if c.lastLenOK {
		r := new(big.Int).SetBytes(sig[:size])
		s := new(big.Int).SetBytes(sig[size:])
		ok = ecdsa.Verify(&c.ec.PublicKey, params.Digest, r, s)
	}
	return azkeys.VerifyResponse{KeyVerifyResult: azkeys.KeyVerifyResult{Value: &ok}}, nil
}

func TestV08VerifySignatureRoundTripFullWidth(t *testing.T) {
	for _, curve := range []elliptic.Curve{elliptic.P256(), elliptic.P384(), elliptic.P521()} {
		t.Run(curve.Params().Name, func(t *testing.T) {
			priv, err := ecdsa.GenerateKey(curve, rand.Reader)
			if err != nil {
				t.Fatalf("generating EC key: %v", err)
			}
			client := &v08FullWidthKVClient{ec: priv}
			sv := &SignerVerifier{
				defaultCtx: context.Background(),
				client: &azureVaultClient{
					client:   client,
					keyCache: ttlcache.New[string, crypto.PublicKey](),
				},
			}
			for i := 0; i < 10; i++ {
				msg := []byte("azure kms round-trip test message")
				sig, err := sv.SignMessage(bytes.NewReader(msg))
				if err != nil {
					t.Fatalf("SignMessage: %v", err)
				}
				if err := sv.VerifySignature(bytes.NewReader(sig), bytes.NewReader(msg)); err != nil {
					t.Fatalf("VerifySignature failed on a valid signature with distinct full-width r and s: %v "+
						"(raw signature sent to Key Vault: full length %t, second half equal to the first, r||r: %t)",
						err, client.lastLenOK, client.lastSecondHalfIsR)
				}
			}
		})
	}
}
