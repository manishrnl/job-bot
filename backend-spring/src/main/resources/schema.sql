CREATE TABLE IF NOT EXISTS local_account (
    username VARCHAR(254) PRIMARY KEY,
    password_hash VARCHAR(100) NOT NULL,
    account_token VARCHAR(36) NOT NULL,
    profile_picture TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
ALTER TABLE local_account ADD COLUMN IF NOT EXISTS account_token VARCHAR(36);
ALTER TABLE local_account ADD COLUMN IF NOT EXISTS profile_picture TEXT;
