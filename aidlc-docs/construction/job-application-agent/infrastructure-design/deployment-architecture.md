# Deployment and verification

Browser → trusted loopback HTTPS → single local app worker → encrypted data mount. The worker sends redacted events to a protected local collector and scoped requests to the two job sources, configured model and opt-in SMTP relay. A backup writer produces encrypted verified snapshots on an independent destination. No activity runs when the app is closed.

Verify setup on a second laptop with synthetic data. Check trusted transport, authenticated ownership, restart persistence, unavailable encrypted storage, denied modification of audit records, independent recovery and deletion enforcement. Record observed OS, build and results at T1. Close the app after each run and confirm scans and delivery stop.
