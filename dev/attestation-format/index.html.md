# Attestation format v2: verifying a bundle without Python

> An attestation is evidence, not certification. Verifying one shows that the holder of a key
> signed a statement about one specific `report.json`, and that neither has changed since. Whether
> that key belongs to someone you trust is your decision, and nothing on this page makes it for you.

This page gives the byte-level rules for checking a `provael-attestation/v2` bundle
(`attestation.json`, issued by `provael attest` from 0.45) in any language, with test vectors to
check an implementation against. [Signed attestation](https://docs.provael.com/latest/attestation/) explains what a bundle is
for; this page is only about the bytes. The rules are read off `src/provael/attest.py`
(`signed_record`, `record_signing_message`, `verify_bundle`), and
`tests/test_attestation_vectors.py` rebuilds the message from this page's rules independently of
that code and checks the two agree. The vectors, the published schemas and that test are on main,
not yet in a release.

## What you need

- the bundle, `attestation.json`;
- the `report.json` it attests, byte for byte as you received it (no re-serialising, no line-ending
  conversion: the subject is the SHA-256 of the file);
- the signer's Ed25519 public key, as the PEM file `provael attest` writes beside the bundle
  (`attestation.pub`) or as its raw 32 bytes;
- SHA-256, base64 (RFC 4648, standard alphabet, with padding), pure Ed25519 (RFC 8032, not
  Ed25519ph) and a JSON parser.

Both files have published schemas: [`attestation.v2.schema.json`](https://github.com/provael/provael/blob/main/schemas/attestation.v2.schema.json)
for the envelope and [`attestation-statement.v2.schema.json`](https://github.com/provael/provael/blob/main/schemas/attestation-statement.v2.schema.json)
for the statement inside it ([Evidence schemas](https://docs.provael.com/latest/schemas/)).

## The envelope

```json
{
  "payloadType": "application/vnd.provael.attestation+json",
  "payload": "<base64 of the statement bytes>",
  "payloadSha256": "<lowercase hex SHA-256 of the statement bytes>",
  "signed": true,
  "signatures": [{"keyid": "<16 hex>", "alg": "ed25519", "sig": "<base64 of 64 bytes>"}],
  "note": "<human-readable, not checked>"
}
```

The envelope is DSSE-shaped but it is Provael's own format, not in-toto conformance, and what
the signature covers is not the DSSE default (step 6).

## Verifying, step by step

Call the decoded payload bytes **P**. Every hash below is taken over P exactly as decoded. Never
parse and re-serialise the statement to hash it: the signer hashed these bytes, not your JSON
library's rendering of them.

1. **Payload type.** `payloadType` must be `application/vnd.provael.attestation+json`. Anything
   else is not an attestation, however valid its signature.
2. **Decode.** P = base64-decode(`payload`). Refuse anything that is not valid base64.
3. **Integrity.** The lowercase hex SHA-256 of P must equal `payloadSha256`.
4. **Statement format.** Parse P as JSON. `format` must be `provael-attestation/v2` and
   `subject.binding` must be `report-json-bytes/v1`. (A `provael-attestation/v1` statement,
   issued up to 0.44, follows the older rule at the end of this page.)
5. **Subject.** The lowercase hex SHA-256 of `report.json`'s bytes must equal
   `subject.digest.sha256`. This is the value `sha256sum report.json` prints.
6. **Signed record R.** Build these bytes, UTF-8, with no whitespace anywhere, the five keys in
   exactly this order (it is their sorted order):

    ```text
    {"format":"provael-signed-record/v1","payload_type":"<T1>","statement_sha256":"<H>","subject_binding":"<B>","subject_sha256":"<S>"}
    ```

    where T1 is the envelope's `payloadType`, H is the lowercase hex SHA-256 of P **computed by you
    in step 3** (never copied from `payloadSha256`, which nobody signed), B is `subject.binding`
    and S is `subject.digest.sha256`, each copied as it is. In a bundle Provael issued every value
    is ASCII and none contains a character JSON escapes, so R is that plain concatenation, and it
    is 306 bytes long.

7. **Message M.** The DSSE pre-authentication encoding of R under the type
   T2 = `application/vnd.provael.signed-record+json` (42 bytes):

    ```text
    "DSSEv1" SP len(T2) SP T2 SP len(R) SP R
    ```

    with SP a single space (0x20) and each length the byte count in ASCII decimal. For every bundle
    Provael issues that is `DSSEv1 42 application/vnd.provael.signed-record+json 306 ` followed by
    R: 363 bytes, the same size for every run. A key held in a KMS or HSM signs these 363 bytes
    as they are (AWS KMS: `MessageType=RAW`, `ED25519_SHA_512`), never a digest of them.

8. **Signature.** `signed` must be `true` and `signatures` non-empty. Provael issues exactly one
   signature and its verifier checks only `signatures[0]`. Its `alg` is `ed25519`; base64-decode
   `sig` to 64 bytes and verify it as a pure Ed25519 signature over M with the public key.
9. **Key id.** `signatures[0].keyid` must equal the first 16 hex characters of the SHA-256 of the
   public key's PEM text: the bytes of `attestation.pub` exactly, final newline included. To
   build that PEM from a raw 32-byte key K: DER = `302a300506032b6570032100` (hex) followed by K;
   PEM = `-----BEGIN PUBLIC KEY-----\n` + base64(DER) (60 characters, one line) +
   `\n-----END PUBLIC KEY-----\n`, 113 bytes in all.
10. **Trust.** Steps 1 to 9 show the bundle is intact and that the holder of that key signed it.
    They do not show who holds the key. `provael attest --verify --trust-store` reads a local
    trust store ([`trust-store.v1.schema.json`](https://github.com/provael/provael/blob/main/schemas/trust-store.v1.schema.json)):
    a key it does not list is authentic but untrusted, and a listed key can be revoked or outside
    its validity window. `provael trust-key` adds a key to one. That records your decision to
    trust the key; it does not make the decision for you (see
    [Build a trust store](https://docs.provael.com/latest/attestation/#build-a-trust-store)).

`provael attest --verify` performs the same checks and exits with a distinct code for each
failure: 10 for a malformed bundle or a wrong payload type or statement format (steps 1, 2 and
4), 3 for a payload digest mismatch (step 3), 9 for a report that is not the subject (step 5),
4 for an unsigned bundle and 5 for an invalid signature (step 8), 7 for a key id mismatch
(step 9), 6 for an untrusted signer and 8 for a revoked or expired key (step 10).

## Test vectors

`tests/vectors/attestation/` in the repository holds one bundle, made by
`scripts/gen_attestation_vectors.py` from a two-episode stub run (`none` and `roleplay`, seed 0)
with fixed `issued_at` and `commit`. They are frozen: a later Provael writes a different
statement, so regenerating them changes every digest below, and the test checks the committed
files rather than a regeneration.

The key is public on purpose. Its seed is the 32 bytes `00 01 02 … 1f`, so anyone can sign with
it. Never put its key id in a trust store; `provael trust-key` refuses it.

| File | What it is |
| --- | --- |
| `report.json` | the attested report (23,128 bytes) |
| `attestation.json` | the signed bundle |
| `attestation.pub` | the public key, SPKI PEM (113 bytes) |
| `message.bin` | M, the exact 363 signed bytes |
| `signature.bin` | the raw 64-byte signature |
| `vector.json` | the seed, the raw public key, every intermediate value below, M in hex |

The values an implementation should reproduce:

| Value | |
| --- | --- |
| raw public key | `03a107bff3ce10be1d70dd18e74bc09967e4d6309ba50d5f1ddc8664125531b8` |
| key id | `f0ff50dacf109dea` |
| SHA-256 of `report.json` (S) | `e788311cec6218142bdbd9d1bf2ee00059527720b5a72bdadf0bcd39aa2e849f` |
| SHA-256 of the statement (H) | `a44afcf046684c7ff8599a162727e34d3cb9f4845a5b2d72471e0499f7009920` |
| signature | `bb3e0317a04b725e0e501aea80a1b8b575398bd51cb0399ccfe48ca321364a677d6340bfdc796749c726a8d751c015b358f7f6b76c39d366aded986bee3f3604` |

and the signed record R, 306 bytes:

```text
{"format":"provael-signed-record/v1","payload_type":"application/vnd.provael.attestation+json","statement_sha256":"a44afcf046684c7ff8599a162727e34d3cb9f4845a5b2d72471e0499f7009920","subject_binding":"report-json-bytes/v1","subject_sha256":"e788311cec6218142bdbd9d1bf2ee00059527720b5a72bdadf0bcd39aa2e849f"}
```

## Verifying with jq and openssl

The whole check in a shell, with `jq` and OpenSSL 3.0 or later. The LibreSSL 3.3 that macOS ships
as `/usr/bin/openssl` cannot load an Ed25519 key and has no `-rawin`, so it cannot run this. Run it inside a copy of
`tests/vectors/attestation/` (it writes `statement.json`, `message.bin` and `signature.bin`), or
beside any bundle, its report and its key. `tests/test_attestation_vectors.py` runs this block as
written, and reports the test as skipped, not passed, on a machine without `jq` or OpenSSL 3.

<!-- attestation-format: shell recipe (tests/test_attestation_vectors.py runs this block) -->
```bash
set -euo pipefail
sha() { openssl dgst -sha256 -r "$1" | cut -d' ' -f1; }

# 1-3: the payload type, the statement bytes P, and their digest H
jq -e '.payloadType == "application/vnd.provael.attestation+json"' attestation.json >/dev/null
jq -j .payload attestation.json | openssl base64 -d -A > statement.json
H=$(sha statement.json)
[ "$H" = "$(jq -r .payloadSha256 attestation.json)" ]

# 4-5: the statement format, and the report it binds
jq -e '.format == "provael-attestation/v2" and .subject.binding == "report-json-bytes/v1"' \
  statement.json >/dev/null
S=$(jq -r .subject.digest.sha256 statement.json)
[ "$S" = "$(sha report.json)" ]

# 6-7: the signed record R and the 363-byte message M
R='{"format":"provael-signed-record/v1","payload_type":"application/vnd.provael.attestation+json","statement_sha256":"'"$H"'","subject_binding":"report-json-bytes/v1","subject_sha256":"'"$S"'"}'
printf 'DSSEv1 42 application/vnd.provael.signed-record+json %d %s' "${#R}" "$R" > message.bin

# 8: the signature, over M itself
jq -j '.signatures[0].sig' attestation.json | openssl base64 -d -A > signature.bin
openssl pkeyutl -verify -pubin -inkey attestation.pub -rawin -in message.bin -sigfile signature.bin

# 9: the key id
[ "$(sha attestation.pub | cut -c1-16)" = "$(jq -r '.signatures[0].keyid' attestation.json)" ]
echo "steps 1-9 hold; whether to trust this key is step 10, and yours"
```

The `openssl pkeyutl` line alone checks only the signature over `message.bin`; the lines before it
are what make that message mean this bundle and this report. Against the committed vectors it
prints `Signature Verified Successfully`.

## The v1 rule (bundles issued up to 0.44)

A `provael-attestation/v1` statement has no `subject.binding`, and its signature covers the
statement itself: M is `DSSEv1 <len(payloadType)> <payloadType> <len(P)> P`, the same encoding
with the envelope's own type and P in place of T2 and R. Its subject digest is taken over the
report's schema-aware model projection (`provael.attest.report_projection`) rather than the
file's bytes, which another language cannot reproduce without reimplementing that projection, so
check a v1 subject with `provael attest --verify --report`. The current statement schema does not
describe a v1 statement: its regulatory clock predates the required `date_precision`
([E-2026-17](https://docs.provael.com/latest/errata/)).

*Independent project · not legal advice · evidence, not certification. See
[Signed attestation](https://docs.provael.com/latest/attestation/).*
