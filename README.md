# Java Hybrid Encryption Lab

A Java command-line lab that shows how a digital envelope works. The sender encrypts a file with AES and wraps the AES key with the recipient’s RSA public key. The receiver unwraps the key, decrypts the file, and checks a keyed digest.

**Educational only. Do not use this code or its generated files to protect real data.**

## How it fits together

| Program | Role |
| --- | --- |
| `KeyGen` | Creates RSA key pairs and stores the 16-character AES key supplied at the prompt. |
| `Sender` | Reads a file, encrypts it in chunks, wraps the AES key, and writes the keyed digest. |
| `Receiver` | Recovers the AES key, decrypts the file, and reports whether the keyed digest matches. |

## Run the demo

On macOS or Linux, install a JDK and Python 3, then run this from the repository root:

```sh
python3 smoke_test.py
```

The script compiles the three programs and uses temporary files and freshly generated demo keys. It checks that a binary sample survives a normal round trip byte for byte, and that the sender’s built-in invalid-digest option produces a verification failure. Temporary files are removed when the script exits.

```text
PASS: Round trip recovered the original bytes; verification passed.
PASS: Invalid demo digest was reported as a verification failure.
```

## What I’d change today

The lab uses AES-ECB, 1024-bit RSA with PKCS#1 v1.5 padding, and a custom keyed SHA-256 construction, not standard HMAC. A matching digest is not proof of the sender’s identity. The receiver also writes plaintext before checking the digest, and the lab exposes key material in intermediate files and console output.

For a follow-up, I’d use a vetted authenticated-encryption library, remove key logging and key-bearing intermediate files, and make sure unauthenticated plaintext is never released. See [OWASP’s cryptographic storage guidance](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html).
