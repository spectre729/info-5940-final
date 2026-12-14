-- Additive B4 tables. Leave the core schema version to the delivery and bullet migrations.
CREATE TABLE IF NOT EXISTS discovery_runs (
    run_id TEXT PRIMARY KEY,
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    profile_version TEXT NOT NULL,
    trigger_kind TEXT NOT NULL CHECK(trigger_kind IN ('manual', 'startup', 'scheduled')),
    state TEXT NOT NULL CHECK(state IN ('pending','running','interrupted','succeeded','partial','failed')),
    started_at TEXT NOT NULL,
    live INTEGER NOT NULL DEFAULT 0 CHECK(live IN (0, 1)),
    finished_at TEXT,
    report TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS discovery_active ON discovery_runs(profile_id)
    WHERE state IN ('pending','running');
CREATE INDEX IF NOT EXISTS discovery_history ON discovery_runs(profile_id, finished_at);

CREATE TABLE IF NOT EXISTS discovery_cache (
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    source TEXT NOT NULL,
    succeeded_at TEXT NOT NULL,
    postings TEXT NOT NULL,
    PRIMARY KEY(profile_id, source)
);
CREATE TABLE IF NOT EXISTS discovery_keys (
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    alias TEXT NOT NULL,
    listing_id TEXT NOT NULL,
    PRIMARY KEY(profile_id, alias)
);
CREATE INDEX IF NOT EXISTS discovery_ids ON discovery_keys(profile_id, listing_id);

-- No PRAGMA user_version change.
