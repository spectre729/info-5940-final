CREATE TABLE IF NOT EXISTS scan_results (
    run_id TEXT PRIMARY KEY,
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    profile_version TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('succeeded', 'partial', 'failed')),
    items TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS delivery_settings (
    profile_id TEXT PRIMARY KEY REFERENCES profiles(id) ON DELETE CASCADE,
    revision INTEGER NOT NULL CHECK (revision > 0),
    recipient TEXT,
    enabled INTEGER NOT NULL CHECK (enabled IN (0, 1)),
    CHECK (enabled = 0 OR recipient IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS delivery_attempts (
    run_id TEXT PRIMARY KEY REFERENCES scan_results(run_id) ON DELETE CASCADE,
    attempt_id TEXT NOT NULL UNIQUE,
    consent_revision INTEGER NOT NULL,
    recipient TEXT,
    status TEXT NOT NULL CHECK (status IN ('skipped', 'sending', 'sent', 'failed', 'uncertain')),
    changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS delivery_attempt_items (
    run_id TEXT NOT NULL REFERENCES delivery_attempts(run_id) ON DELETE CASCADE,
    listing_id TEXT NOT NULL,
    content_version TEXT NOT NULL,
    PRIMARY KEY (run_id, listing_id)
);
CREATE INDEX IF NOT EXISTS delivery_item_history ON delivery_attempt_items(listing_id, content_version);

PRAGMA user_version = 2;
