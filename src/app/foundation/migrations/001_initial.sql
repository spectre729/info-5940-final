CREATE TABLE IF NOT EXISTS profiles (
    id TEXT PRIMARY KEY,
    owner TEXT NOT NULL,
    version TEXT NOT NULL,
    snapshot TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS listing_decisions (
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    listing_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('saved', 'hidden', 'applied', 'rejected')),
    revision INTEGER NOT NULL CHECK (revision > 0),
    PRIMARY KEY (profile_id, listing_id)
);

CREATE TABLE IF NOT EXISTS audit_outbox (
    operation_id TEXT PRIMARY KEY,
    event BLOB NOT NULL,
    fingerprint TEXT NOT NULL,
    committed INTEGER NOT NULL DEFAULT 0 CHECK (committed IN (0, 1))
);

PRAGMA user_version = 1;
