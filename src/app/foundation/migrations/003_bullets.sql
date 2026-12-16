CREATE TABLE IF NOT EXISTS bullet_arrangements (
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    listing_id TEXT NOT NULL,
    version TEXT NOT NULL,
    proposal_id TEXT NOT NULL,
    claim_ids TEXT NOT NULL,
    PRIMARY KEY (profile_id, listing_id)
);
PRAGMA user_version = 3;
