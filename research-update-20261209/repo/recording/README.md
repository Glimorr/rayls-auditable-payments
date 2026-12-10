# Read-only recording guide

Use Python 3 and curl. Run from the repository root (or use the full path).
The recorder is deliberately separate from the experimental runners. It only
reads files and uses official explorer HTTPS GETs or allowlisted JSON-RPC
read methods; no wallet, keys, signing, transaction creation, local deployment
or writes. Use python3 -B to disable Python bytecode caches.

## Commands (one scene at a time)

| Command | What to record |
|---|---|
| python3 -B recording/verify_read_only.py rpc-all | Fresh official node verification of 12 original transactions: chain ID, receipt, block inclusion, calldata, addresses, gas, raw logs; official node vs explorer, not independent node operators |
| python3 -B recording/verify_read_only.py live-all | Fresh explorer retrieval vs captured stable records, all 12; known-field comparison |
| python3 -B recording/verify_read_only.py archived | Saved transaction and log file hashes, recomputed matched payment visibility |
| python3 -B recording/verify_read_only.py registration | Saved registration events, 1184/1088/92-byte field lengths |
| python3 -B recording/verify_read_only.py recipient | Saved recipient wallet observations, 0/17/48/65 RLS and screenshot hashes |
| python3 -B recording/verify_read_only.py boundary | Saved shielding and withdrawal event fields |
| python3 -B recording/verify_read_only.py deployment | Fresh node check at a newly selected fixed block: implementation slot, exact deployed code, current public auditor role count |
| python3 -B recording/verify_read_only.py deployment --block 27692553 | Recheck the recorded fixed block if historical state remains available |
| python3 -B recording/verify_read_only.py registry | Saved protocol-linked local registry results, original two runs and fresh public-clone repeat; 198/198 checks |
| python3 -B recording/verify_read_only.py crypto | Saved protocol-linked local escrow results; 192/192 checks |
| python3 -B recording/verify_read_only.py history | Saved 91-row historical summary (not a full historical chain verification) |
| python3 -B recording/verify_read_only.py selftest | In-memory verifier sensitivity fixtures; not attack-resistance tests |
| python3 -B recording/verify_read_only.py integrity | Public package SHA-256 integrity, not chain authentication |
| python3 -B recording/verify_read_only.py summary | All offline modes in one run, no network |

Do not represent archived results, screenshots, or local experiments as fresh
transactions or deployed auditor decryption. Show the heading and final
PASS/NOT VERIFIED line. If a source is unavailable, retain that result and do
not substitute a saved record under a live label. Older node state can be
pruned; receipt checks may still work. Do not infer auditor identities from
the number of listed/active accounts. Capture at readable terminal size and
pause after results. Exact receipt hashes remain available through the
linked explorer and public evidence files.

Recorded terminal outputs (not fresh until you rerun): observed/*.txt.
Original payment execution was on 2026-12-09; this guide records later
read-only verification, not new payments. The screenshots are testnet-only.

## Additional recording commands

| Command | Purpose |
|---|---|
| python3 -B recording/verify_read_only.py receipt --case public-control | Fresh public receipt, event counts and exact-field results |
| python3 -B recording/verify_read_only.py receipt --case shielded-17-1 | Fresh matched shielded receipt |
| python3 -B recording/verify_read_only.py saved-receipt --case shielded-17-1 | Explicitly saved receipt, no network |
| python3 -B recording/verify_read_only.py native | Recompute 480 recorded native-component checks from both protocols/results |
| python3 -B recording/verify_read_only.py raw | Replay 52 saved RPC responses and recheck 12 receipts, code and registry role counts |

The public control also contains shielded fee-settlement events. Do not claim that the presence of encrypted notes alone distinguishes the two modes. Use the matched payment fields. Native-component tests and raw replay do not make fresh payments or access a live auditor key. The separate collector is not a recording command.
