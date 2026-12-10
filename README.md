# How can a company let auditors see its on-chain payments but hide them from competitors?

A company can use shielded blockchain payments with separate viewing and spending keys, or permissioned disclosure on a private ledger, so authorized auditors can inspect payments without publishing their amounts and counterparties. Rayls Enygma Public is a public-chain testnet pilot that encrypts payment notes and escrows account viewing keys for its deployment's designated auditor, while ZKsync Prividium, Canton and Zama provide different access-control models ([Rayls documentation](https://docs.rayls.com/docs/enygma-public), [who sees what](https://docs.rayls.com/docs/enygma-public-who-sees-what)).

**Research update, December 10, 2026:** this README summarizes the extended December 9 study. The [original December 9 commit](https://github.com/Glimorr/rayls-auditable-payments/tree/5d873893e043b515d8cc0471e83374029befe6ca) and its original data are preserved unchanged. Start with the [updated research package and reproduction instructions](research-update-20261209/START-HERE.md), [claim ledger](research-update-20261209/CURRENT-CLAIM-LEDGER.md) and [exact transaction index](research-update-20261209/MATCHED-PAYMENTS.csv).

## Four approaches to auditable confidentiality

| Project and network | Use case | Audit model and documented status (checked December 10, 2026) |
|---|---|---|
| [ZKsync Prividium](https://docs.zksync.io/zk-stack/prividium/architecture), permissioned Validium | Private application execution | [Role-based read access and disclosure](https://docs.zksync.io/zk-stack/prividium/administration-user-management); commercial agreement required for production. Specific company adoption not assessed here. |
| [Canton Network](https://www.canton.network/faq), stakeholder-scoped ledger views | Confidential multi-party financial workflows | [Observer roles and explicit disclosure](https://github.com/canton-network/cf-docs/blob/main/docs-main/appdev/deep-dives/privacy-model.mdx); visibility depends on contract and transaction design. No specific company's deployment independently tested. |
| [Zama Protocol](https://docs.zama.org/protocol/protocol), encrypted smart-contract values | Application-specific encrypted data | [Access control lists](https://docs.zama.org/protocol/solidity-guides/smart-contract/acl) grant access to encrypted values; documented capability, not a customer-adoption claim. |
| [Rayls Enygma Public](https://docs.rayls.com/docs/enygma-public), public EVM testnet | Shielded payments | Deployment-wide designated auditor; Rayls is the auditor of the testnet deployment. Not a commercial production test. |

Enygma Sovereign has a different trust boundary: the Private Network operator can inspect decrypted inter-ledger transfers ([Rayls architecture](https://docs.rayls.com/docs/rayls-high-level-architecture)). A company should choose its audit and operational trust model before choosing the infrastructure.

![Matched public and shielded payments for two account pairs](research-update-20261209/figures/01-visibility.png)

## What the public evidence showed

On December 9, two separately controlled account pairs used faucet-funded test RLS. Each pair sent a public control and three shielded payments. Both public controls exposed the known sender, recipient and amount in raw calldata and event logs. The exact known fields were not detected in any of the six shielded cases. These are literal-field checks, not proof against timing or other inference methods; public fees, commitments, metadata and shielding/unshielding remain visible.

| Trial | Public control | Shielded payments |
|---|---|---|
| Original A/B | [17 RLS](https://testnet-explorer.rayls.com/tx/0x4d0536c55a8469ad0ef472a74345f298187d9e7c5710df75d04b1080e9220d27) | [17](https://testnet-explorer.rayls.com/tx/0x2b21f40097fd9a7a3a7b08f2b8b0479e7ab0d8859494ceb305ee30bbb8cd526c), [31](https://testnet-explorer.rayls.com/tx/0x5e6fe10fc44c7aed9b7654e34a1419b94fb7928e06a6c73650c937d3d862b3f9), [17](https://testnet-explorer.rayls.com/tx/0x4a7fb6ed537bcd6a6b729ff22e968227201bc4cfbda94bc3d161a7feebd2f509) RLS |
| Repeat C/D | [23 RLS](https://testnet-explorer.rayls.com/tx/0x667eb16120982df44f1671802061134dd43f3ceaa395e0de8953879d0620d249) | [23](https://testnet-explorer.rayls.com/tx/0xec656c9cc7b79d8e490afec1986f8656bc1a19c2925c552d4f5289ebb0457021), [41](https://testnet-explorer.rayls.com/tx/0x635b5d0ac263beb1506cf53c72151f8c6abc027307fb141341ed85e218d5684b), [23](https://testnet-explorer.rayls.com/tx/0x284f00834479545c33888f41f09a94f01ef5c8cd245bf026c2096a3dff62fdd4) RLS |

The [original raw checker](research-update-20261209/pre-video-audit-20261209/independent_raw_check.py), [new raw replay](research-update-20261209/research-final-checks/final-live-replay-report.json) and [hosted JavaScript repeat check](research-update-20261209/research-final-checks/hosted-second-trial-replay.json) reproduce these results. In total, 30 successful lifecycle receipts were checked against official RPC and explorer records: 12 original, 11 completed repeat and seven interrupted setup receipts. Eight are matched payments. The two official interfaces are not independently operated nodes.

The original recipient's shielded balance advanced 0→17→48→65 RLS ([original findings](live-wallet-test/run-2026-12-09T09-47-22-893Z/LIVE_FINDINGS.md)). The repeat recipient snapshots showed 0→0→64→64; the final expected 87 RLS was not captured. Its receipts succeeded, but full recipient reconciliation did not pass ([new replay report](research-update-20261209/research-final-checks/final-live-replay-report.json)). All amounts are test tokens.

## What an auditor can read, and what it cannot authorize

Rayls documents that each account escrows an encrypted copy of its viewing key in the registry for the deployment auditor. The auditor can read payments within that deployment, not just one company's exported records. The spending key remains separate ([Rayls wallet cryptography](https://docs.rayls.com/docs/how-enygma-public-works)). I tested the mechanism using controlled local deployments and the actual hash-pinned native wallet binaries, not the live deployment auditor's private keys.

![Local registry and wallet access model](research-update-20261209/figures/04-auditor.png)

The frozen study contains 264 registry authorization assertions, 192 simplified cryptographic model assertions, 720 native-wallet assertions and 132 integrated registry/native assertions. All 1,308 passed; these are assertions, not independent transactions. The integrated test used three local deployments, six synthetic accounts and 12 synthetic notes; both authorized local auditors recovered the note data, while wrong-key and tampering controls failed as expected ([integrated test results](research-update-20261209/pre-video-audit-20261209/registry-repeat/local-registry-test/integration-results.json)).

The actual native Transfer2in prover and an exact copy of the public [verifier runtime](https://testnet-explorer.rayls.com/address/0x17Cf44e127a0BF88c3a79d6F5DB5664F362d62b7) were tested on a local chain. In nine fresh synthetic sessions, the genuine owner key generated a valid proof bound to the expected root; the raw recovered view seed failed the spend-key length requirement, and an unrelated correctly formatted spend key failed circuit constraints. Six sessions additionally rejected a valid-format candidate derived from the view seed and an altered public root. Three saved positive proofs and altered-root controls can be replayed without private witnesses ([proof fixtures](research-update-20261209/research-final-checks/spend-proof-fixture-results.json), [replay script](research-update-20261209/research-final-checks/replay-spend-proof.cjs)). These are controlled local proof experiments, not full live vault settlement, universal security guarantees or deployed auditor access.

![Synthetic proof controls](research-update-20261209/figures/05-proof.png)

During evidence recording, three more local integration deployments (132/132) and three more proof sessions passed. The [additional recorded reproduction results](research-update-20261209/recording-reproduction/README.md) are deliberately separate from the frozen totals.

## Reproduce the evidence

The [research update](research-update-20261209/START-HERE.md) contains the original pinned package, the new selected raw responses, protocols, scripts, synthetic proofs, current figures and SHA-256 manifest. Its read-only package checker is:

```sh
cd research-update-20261209
python3 -B verify-reviewer.py
```

Follow START-HERE.md for the independent raw-data replay, fresh official endpoint checks, native registry and proof experiments in a separate scratch copy. There are 108 raw RPC responses (52 original, 56 additional) and 40 additional explorer responses. The original 91 historical direct-vault observations are a distinct sample, not a census or a matched-payment study. No separate public RPC operator was verified. A subsequent [GitHub-hosted reproduction on December 10](research-update-20261209/hosted-reproduction-20261210/README.md) independently passed the native-wallet checks (240/240), integrated registry and cryptography checks (132/132), three fresh proof sessions and the saved-proof replay. These are supplementary synthetic local-chain runs on another execution environment, not new live payments or another node operator. The current package includes the unsuccessful run and incomplete checkpoint; no live auditor decryption or security vulnerability is claimed.

## Sources

- [Rayls Enygma Public](https://docs.rayls.com/docs/enygma-public), [visibility](https://docs.rayls.com/docs/enygma-public-who-sees-what), [cryptography](https://docs.rayls.com/docs/how-enygma-public-works).
- [ZKsync Prividium overview](https://docs.zksync.io/zk-stack/prividium/overview) and [administration](https://docs.zksync.io/zk-stack/prividium/administration-user-management).
- [Canton Network FAQ](https://www.canton.network/faq) and [developer privacy model](https://github.com/canton-network/cf-docs/blob/main/docs-main/appdev/deep-dives/privacy-model.mdx).
- [Zama ACL](https://docs.zama.org/protocol/solidity-guides/smart-contract/acl).
- [Claim-specific evidence index](research-update-20261209/CURRENT-CLAIM-LEDGER.md) and [original pinned research](https://github.com/Glimorr/rayls-auditable-payments/tree/5d873893e043b515d8cc0471e83374029befe6ca).
