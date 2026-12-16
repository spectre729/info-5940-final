# Deployment and verification

Browser → trusted loopback HTTPS → single local app worker → encrypted data mount. The worker sends redacted events to a protected local collector and scoped requests to the two job sources, configured model and opt-in SMTP relay. A backup writer produces encrypted verified snapshots on an independent destination. No activity runs when the app is closed.

Verify setup on a second laptop with synthetic data. Check trusted transport, authenticated ownership, restart persistence, unavailable encrypted storage, denied modification of audit records, independent recovery and deletion enforcement. Record observed OS, build and results at T1. Close the app after each run and confirm scans and delivery stop.

## Proposed Windows review launch

Use a separate explicit entry point and isolated application state under the [Windows prerequisites](infrastructure-design.md#windows-live-review-prerequisites). Start with no provider traffic. Allow only the two search endpoints and Gemini fit endpoint during the user's confirmed request. Keep SMTP off. On a failed preflight, show a local reason and keep dispatch disabled. The existing synthetic launcher stays available independently.

Rollback stops the Windows launch and revokes its session. Retain the protected attempt ledger, checkpoint and audit. Return to the synthetic preview without copying credentials, authorization or live data. Never roll back the call budget.

## Discover redesign

Serve the new Discover module from the authenticated app's existing static package. No external script, new service, database migration, live probe or credential provisioning is needed. Use the separate synthetic browser driver for offline evaluation. Keep the protected journal and existing Windows grant on the original installation when deploying or rolling back.
