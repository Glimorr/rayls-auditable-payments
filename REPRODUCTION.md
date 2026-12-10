# Reproduce the results

**December 10 research update:** start with [the extended research package](research-update-20261209/START-HERE.md). The instructions below describe the original December 9 baseline, preserved byte-for-byte inside the update at repo/ and at the pinned original commit.

This package contains only selected original evidence and scripts. The private research archive holds 27 fresh API files; this public subset contains 24 transaction and log responses (12 transactions), with their own filtered manifest. The separate source manifest points to official explorer verification bundles rather than redistributing third-party source. No private keys, passkeys or unrelated account directory screenshots are included.

## Live payment comparison
Run `python3 live-wallet-test/run-2026-12-09T09-47-22-893Z/verify_live.py` from the repository root. It validates the captured files and regenerates the six-case CSV and JSON. The two protocol files and LIVE_FINDINGS.md explain the pre-payment amendment and session timeout. The generic B-address detection columns apply to the matched transfers only; use event semantics for deposits/withdrawals.

## Local registry experiment
With curl installed, run `python3 fetch_registry_sources.py` to retrieve verified source from the explorer. This may return changed metadata; the original source response digests are in source-manifest.json. Use Node 22 and `cd local-registry-test && npm ci --ignore-scripts`. The runner refuses to overwrite results: rename portable-repeat-results.json in a working copy before `node test_registry_portable.cjs`. The runner uses separately compiled source bundles and compares their runtime bytecode with explorer-reported bytes. Original and repeated runs have 66/66 checks each. The failed first compile is preserved as text. No live auditor decryption is claimed. Later node cross-checks are separately recorded in recording/observed/.

## Local escrow experiment
In a working copy, install Python cryptography 46.0.5 and use OpenSSL 3.5.5 with ML-KEM-768. Rename the saved local-escrow-results.json before running `python3 research/test_local_escrow.py`. This is a synthetic cryptographic component model, not deployed client interoperability.

## Historical sample
research/historical-direct-vault-summary.csv summarizes the 91 unique direct-address transactions collected in two explorer pages on December 9. This is distinct from the 12 fresh receipts and uses direct vault calldata, not outer relay calldata. It is not a census of all activity. Every historical row carries its transaction hash for manual explorer lookup.

## Publication boundary
All amounts are test tokens. Only one account pair and three shielded transfers were tested live. The local experiments do not verify deployed auditor decryption. The archive records a pre-payment change from proposed USDr payments to test RLS; no stablecoin-specific results are claimed.


## Read-only recording checks
See [recording/README.md](recording/README.md). The official node and explorer were cross-checked for all 12 original receipts on December 9. A fresh clone reran the registry tests (66/66 additional checks, same host). The original two runs remain intact. Historical role state was pruned; do not treat current state as historical.

## Native wallet component and exact node archive
See [native-wallet-test/README.md](native-wallet-test/README.md) for the official hash-pinned binary and both offline test runtimes. See [recording/README.md](recording/README.md) for native and raw modes. The 52-response raw RPC archive is a saved snapshot. The recorder replays it without contacting the network or writing files; collect_rpc_evidence.py is a separate archival tool that writes a new timestamped directory. Do not run the collector when recording.
