# Native Enygma wallet cryptography — offline tests

This is an original test of the official public wallet's cryptographic
component, not a reproduction of its complete payment proof pipeline.
The original public wallet build and WASM are retrieved from the URLs in
protocol.json and their exact SHA-256 hashes must match. They are not
redistributed here. No account secrets or note ciphertexts are retained.

Fetch the official assets into a temporary directory, then run in a working
copy of this directory after moving the saved result files elsewhere:
    curl -fsS 'https://enygma-testnet.rayls.com/assets/index-C4DKo1OO.js' -o /tmp/enygma-wallet.js
    curl -fsS 'https://enygma-testnet.rayls.com/assets/crypto-DMoo9bIP.wasm' -o /tmp/enygma-crypto.wasm
    BUNDLE_PATH=/tmp/enygma-wallet.js WASM_PATH=/tmp/enygma-crypto.wasm node native_test.cjs

For the browser repeat, install playwright-core 1.65.1 in an isolated
directory and install its Chromium using the documented Playwright CLI.
Set PLAYWRIGHT_PATH to its absolute module path and CHROME_PATH to the
installed Chromium executable, along with BUNDLE_PATH and WASM_PATH, then
run node browser_test.cjs. The captured run used Chromium 159.0.8154.6.
The browser context was offline.

The three sessions per runtime use fresh random synthetic keys and eight
amounts, alternating two synthetic token identifiers. The actual native
API is used to escrow and recover a recipient view key, encrypt and
decrypt the note, reject unrelated keys and altered ciphertext, and
recompute the commitment from recovered values. All 10 expected outcomes
matched for each of 48 notes (480 checks total). This is a component
experiment, not 48 live payments, independent hosts, auditor identities,
a spending-proof test or a security guarantee. Results files contain no
private keys and are not overwritten by the runners.
