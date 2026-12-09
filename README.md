# How can a company let auditors see its on-chain payments but hide them from competitors?

A company can use shielded blockchain payments with separate spending and viewing keys, or a private ledger with permissioned disclosure, so auditors can inspect payment records without making supplier names and amounts public. Rayls Enygma Public (currently a testnet pilot) uses encrypted payment notes and an escrowed view key for its designated auditor; ZKsync Prividium, Canton and Zama offer different ways to restrict access to transaction data.

## What the company needs to protect

Imagine a company paying two suppliers whose prices are commercially sensitive. Its finance team needs to reconcile invoices, its auditor needs the payment records, and competitors should not be able to reconstruct the company's purchasing relationships just by opening a block explorer.

The design requirement is not anonymity. It is controlled visibility: separate the ability to inspect payments from the ability to spend funds, and decide who is trusted to see the records.

## Four ways to provide confidential, auditable payments

| Option | How information is restricted | How an auditor gets access |
| --- | --- | --- |
| [ZKsync Prividium](https://docs.zksync.io/zk-stack/prividium/overview) | Private execution environment with permissioned RPC access | Assigned auditor roles and approved selective disclosure |
| [Canton](https://docs.digitalasset.com/overview/3.5/explanations/ledger-model/ledger-privacy.html) | Need-to-know visibility at the subtransaction level | Relevant contract observer or choice-observer rights, or explicit disclosure; ordinary observers do not see every action |
| [Zama](https://docs.zama.org/protocol/solidity-guides/smart-contract/acl) | Encrypted contract values with configurable access rights | Application grants decryption permissions to authorized parties |
| [Rayls Enygma Public](https://docs.rayls.com/docs/enygma-public-who-sees-what) | Shielded payments on a public EVM chain | Deployment auditor receives an encrypted copy of each registered account's view key |

These are not interchangeable: Prividium restricts access to a private chain, Canton distributes transaction visibility by stakeholder, Zama controls access to encrypted values, and Enygma Public shields individual payments while retaining public settlement evidence.

Rayls also offers [Enygma Sovereign](https://docs.rayls.com/docs/enygma-privacy-and-auditing) for payments between Sovereign chains in a Rayls Private Network. The network operator can inspect decrypted transfers. That is a different deployment and trust model from the Public testnet studied below.

![Four confidentiality and disclosure models](figures/06-alternatives.png)

## What competitors can actually see: a matched test

On December 9, 2026, I used two newly created accounts in separate browser contexts on the [Enygma Public testnet](https://enygma-testnet.rayls.com/), with faucet-funded test RLS. The original protocol and subsequent pre-payment amendment are preserved in the [evidence repository](https://github.com/Glimorr/rayls-auditable-payments).

The sender first shielded [1,194.5 RLS](https://testnet-explorer.rayls.com/tx/0x05008a48ec51b4ca3af1d09bdfb80f92f488ee5055137551dadfe4253b02e38f). I then sent the same amount between the same two accounts in public and shielded modes, followed by two more shielded payments. For each, I retrieved the explorer transaction and logs and checked whether the known addresses and payment amount appeared literally in calldata or as exact decoded event values.

| Payment | Known amount | Sender detected | Recipient detected | Amount detected |
| --- | ---: | --- | --- | --- |
| [Public control](https://testnet-explorer.rayls.com/tx/0x4d0536c55a8469ad0ef472a74345f298187d9e7c5710df75d04b1080e9220d27) | 17 RLS | Yes | Yes | Yes |
| [Shielded 1](https://testnet-explorer.rayls.com/tx/0x2b21f40097fd9a7a3a7b08f2b8b0479e7ab0d8859494ceb305ee30bbb8cd526c) | 17 RLS | No | No | No |
| [Shielded 2](https://testnet-explorer.rayls.com/tx/0x5e6fe10fc44c7aed9b7654e34a1419b94fb7928e06a6c73650c937d3d862b3f9) | 31 RLS | No | No | No |
| [Shielded 3](https://testnet-explorer.rayls.com/tx/0x4a7fb6ed537bcd6a6b729ff22e968227201bc4cfbda94bc3d161a7feebd2f509) | 17 RLS | No | No | No |

![Matched public and shielded payment comparison](figures/01-visibility.png)

The public positive control contains explicit Transfer and Sent events. The shielded transactions contain nullifiers, commitments and encrypted notes; the outer transaction sender is the relayer. Fee amounts, timing and transaction structure remain visible. The recipient's separate wallet showed its shielded balance rise from 0 to 17, then 48, then 65 RLS. The public balance increased by 17 RLS after the control and did not change during the three shielded payments at the displayed precision.

![Recipient shielded balances](figures/03-recipient.png)

I also [unshielded 11 RLS](https://testnet-explorer.rayls.com/tx/0xbf045cd22cfce2a8ed06bee91638630c0ae2aa241112facc941b454627df53f4) to the sender's own address. The PartialWithdrawal and PaidOut events revealed the amount and recipient. The commercial lesson is to assess funding and withdrawal visibility as well as the shielded payment itself.

![Public funding, shielded payment and public withdrawal](figures/02-lifecycle.png)

The [raw receipts, comparison CSV and checker](https://github.com/Glimorr/rayls-auditable-payments/tree/main/live-wallet-test) cover 12 successful testnet transactions, including setup and funding. These are one account pair and three shielded sends, not a statistical anonymity test. Exact-field absence does not rule out timing correlation or other inference.

## How an auditor can read without spending

The [Enygma Public technical documentation](https://docs.rayls.com/docs/how-enygma-public-works) describes two distinct keys: the spend key authorizes movement of funds, while the view key opens payment notes. During registration, the account encrypts a copy of its view key for the deployment auditor using ML-KEM-768 and AES-256-GCM. The auditor can read shielded payment records but cannot use that view key to move funds.

I checked this registration structure against a [fresh registration transaction](https://testnet-explorer.rayls.com/tx/0xf2ed41d504f010de98921a5e14531004098f48c7eff14aa88acd8796f186c56b). Its UserRegistered event contains a 1,184-byte view public key, a 1,088-byte audit capsule and a 92-byte encrypted audit field.

![Spend key and audit view key separation](figures/04-audit.png)

To check the authorization logic, I separately compiled the explorer-verified [UserRegistry implementation](https://testnet-explorer.rayls.com/address/0x2b42b07DB605Aea29Ef2768D249cE8d17c4267F4) and [proxy](https://testnet-explorer.rayls.com/address/0xA473291FFb33e2276F364fAE169f03c4406719e9) with Solidity 0.8.28. The runtime bytecode matched the explorer after masking seven constructor-dependent immutable locations in the implementation; the proxy matched exactly. Across six local deployments, 132 of 132 predeclared checks passed, including rejection of unauthorized auditor invitations and key handovers, and activation only after authorized handover in the ordinary onboarding path.

A separate [local cryptographic component experiment](https://github.com/Glimorr/rayls-auditable-payments/tree/main/research) used 24 synthetic view secrets across three key-pair sessions. The authorized local key recovered all 24; an unrelated key and altered ciphertext or associated data were rejected in every corresponding test. All 192 recorded checks matched the protocol. This is a local model with specified HKDF and serialization assumptions, not a reproduction of the deployed wallet's complete cryptographic implementation.

![Local cryptographic and registry authorization checks](figures/05-local-tests.png)

Neither experiment accessed the live auditor's key or decrypted live auditor records. The [official visibility documentation](https://docs.rayls.com/docs/enygma-public-who-sees-what) states that Rayls is the testnet auditor, and that the deployment auditor can inspect every shielded payment in that deployment. Filtering an export by period does not make the underlying auditor key company-specific. That broad access is a governance decision the company must understand.

## What a company should require before deployment

Start with the intended audit scope: one company's records, a contractual subset, or deployment-wide oversight. Ask who holds the viewing or disclosure keys, how access is approved, what happens when an auditor changes, how access is logged, and whether disclosure rights are separate from spending and administrative rights.

If settlement must happen on a publicly visible chain, test which information remains observable at deposits, payments and withdrawals. If private execution or narrowly scoped disclosure is required, evaluate a permissioned ledger or an application-level access model. Reconcile decrypted payment records with invoices and accounting records rather than treating a proof of settlement as proof of regulatory compliance.

Rayls Enygma Public demonstrates a useful design for public-chain payments that are shielded from competitors while preserving designated auditor visibility. The live test showed the payment-field visibility difference; the contract and cryptographic experiments examined complementary parts of auditor access. Production suitability still depends on the deployment, its access policies, key governance and the applicable legal obligations.

## Sources and reproducibility

- [Rayls: Who sees what in Enygma Public](https://docs.rayls.com/docs/enygma-public-who-sees-what)
- [Rayls: How Enygma Public works](https://docs.rayls.com/docs/how-enygma-public-works)
- [Rayls: Try Enygma Public on testnet](https://docs.rayls.com/docs/try-enygma-public-on-testnet)
- [Rayls: Enygma Sovereign privacy and oversight](https://docs.rayls.com/docs/enygma-privacy-and-auditing)
- [ZKsync Prividium overview](https://docs.zksync.io/zk-stack/prividium/overview)
- [Digital Asset: Canton ledger privacy](https://docs.digitalasset.com/overview/3.5/explanations/ledger-model/ledger-privacy.html)
- [Zama: Access Control List](https://docs.zama.org/protocol/solidity-guides/smart-contract/acl)
- [Original evidence and reproduction instructions](https://github.com/Glimorr/rayls-auditable-payments)

Research date: December 9, 2026. All live amounts are test RLS, not money or a stablecoin benchmark. Explorer data was independently retrieved from the wallet's confirmation links; independent node RPC authentication was not completed.

