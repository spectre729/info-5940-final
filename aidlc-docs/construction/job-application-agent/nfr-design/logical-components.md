# Local responsibility boundaries

M01 owns authenticated access, persistence, audit and recovery. Pass typed IDs, revisions, evidence references and safe errors through shared contracts. M02 supplies confirmed profile snapshots and constrained model outputs. M03 applies source and shortlist rules; M04 validates original bullet IDs; M05 separates delivery from web composition. Bind dependencies once at startup. A storage failure rolls back the mutation, a provider failure preserves saved data, and a collector outage gates critical writes. Check these boundaries with injected failures and a restart.

## Windows review boundaries

Proposed addition within U01. M05 exposes an authenticated local usage read and a one-shot, CSRF-protected search command. M01 owns Windows protections and the [durable allowance](nfr-design-patterns.md#one-run-dispatch-control). M03 validates both fixed searches and chooses eligible records. M02 accepts only fit requests from that run. Require a single guarded outbound transport for both clients. Do not install tool planning, extraction, M04 generation, delivery or scheduler capabilities in this launch. Keep the synthetic preview isolated from credentials and the real ledger.

## Discover redesign

M05 presents Discover and Developer Settings. M01 supplies authenticated, confirmed profile state. M03 validates the manual input and owns source selection. Sample Search uses a fixed local catalog and evidence-based term matching. M02 remains responsible for live model input and fit validation. Existing M04 review and decision ownership stays unchanged.
