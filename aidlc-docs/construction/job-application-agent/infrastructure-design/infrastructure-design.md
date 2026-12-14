# Local infrastructure proposal

One Uvicorn worker serves an authenticated browser session over trusted loopback HTTPS directly. Use an OS-trusted local certificate; keep its private key owner-readable outside Git. Bootstrap the local session with a single-use expiring token from the user's terminal, invalidate it on exchange, enforce server-side expiry and secure cookies. Scope provider secrets to the appropriate adapter through the OS credential store.

For the initial macOS demo, mount an encrypted data volume outside the checkout for SQLite, WAL, uploads and private temporary files. On Linux require an equivalent encrypted mount and credential store before enabling private writes. Verify the mount and ownership at startup; fail closed if unavailable. Use a separate OS identity for the append-only audit receiver. Keep security events redacted and readable only to the authorized reviewer.

Proposed backup schedule: snapshot on startup when due and every 12 hours during active use; warn when the last verified copy approaches 24 hours. Use consistent SQLite backup and associated uploads on independent encrypted storage. Retain seven daily copies as a proposed demo policy. Keep deletion generations independently recoverable; acknowledge a deletion only after its recovery marker is durable. Keep recovery key material separate from snapshots. Validate deletion replay, manifest and integrity in isolation before exposing restored state. Record the actual destination and key recovery method on setup, without recording secrets.

Keep the deletion checkpoint on a trusted encrypted volume distinct from the app data and recovery volumes. Advance it before acknowledging a deletion and keep it outside ordinary backup copies. Restore requires the ledger ID and generation to match that checkpoint, including when the ledger appears to match the selected backup. A missing checkpoint or mismatch blocks publication. Existing ledgers without a checkpoint need independently verified current deletion state before they can be used for recovery.

## Windows live review prerequisites

Proposed local-only deployment. Keep one loopback worker, trusted TLS, private key outside Git, origin and host checks, one-time session bootstrap, secure cookies, expiry, ownership, CSRF, CSP and throttling. Keep test adapters out of live execution. Isolate data, sessions, ports and credentials from the synthetic preview.

Use current-user DPAPI under local AppData with a restricted ACL. Resolve each value only for its adapter. Use native Windows locking, safe path and ACL checks and durable flush operations. Verify encrypted storage, independent recovery and checkpoint protection and a separately protected append-only audit receiver before enabling private writes. Reject an unavailable or unverified prerequisite. A portable launcher alone does not satisfy those controls.

The protected receiver records a monotonic sequence for the [attempt ledger](../nfr-design/nfr-design-patterns.md#one-run-dispatch-control) under a distinct identity. Verify receipts without allowing the app principal to edit prior records. No private data belongs in usage events. Keep backup and restore independent of authorization so restoring data can never replenish capacity.

## Discover redesign

Full-app profile import, normal source configuration and the isolated academic path remain distinct. The [academic amendment](academic-demo-amendment.md) governs the Windows worker. No real resume upload, SMTP or automatic dispatch is added to that worker. The new demo mode uses the same authenticated API boundary and separate in-memory sample choices.
