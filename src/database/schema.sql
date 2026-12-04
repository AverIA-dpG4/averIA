-- Application database for accounts, sessions, and conversations.
-- Timestamps are stored as UTC text. Enable foreign keys on each connection.

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY,
    email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name          TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'technician' CHECK (role IN ('technician', 'admin')),
    is_active     INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS sessions (
    id         INTEGER PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    expires_at TEXT NOT NULL,
    is_revoked INTEGER NOT NULL DEFAULT 0 CHECK (is_revoked IN (0, 1))
);

CREATE TABLE IF NOT EXISTS conversations (
    id               INTEGER PRIMARY KEY,
    user_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title            TEXT,
    -- FR-10: vehicle version to use when it affects the answer.
    vehicle_version  TEXT CHECK (vehicle_version IN ('V1.0', 'V1.1', 'V2.0')),
    created_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    last_activity_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    is_archived      INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    -- FR-14: keep deleted conversations available for administrator review.
    is_deleted       INTEGER NOT NULL DEFAULT 0 CHECK (is_deleted IN (0, 1))
);

CREATE TABLE IF NOT EXISTS messages (
    id                  INTEGER PRIMARY KEY,
    conversation_id     INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    sender              TEXT NOT NULL CHECK (sender IN ('user', 'assistant')),
    content             TEXT NOT NULL,
    created_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    reply_to_message_id INTEGER REFERENCES messages(id),
    model               TEXT,
    latency_ms          INTEGER CHECK (latency_ms >= 0),
    error               TEXT,
    status              TEXT CHECK (status IN ('answered', 'needs_clarification', 'insufficient_evidence')),
    -- Each assistant reply points to a user message. Only replies have generation metadata.
    CHECK (
        (sender = 'assistant' AND reply_to_message_id IS NOT NULL)
        OR (sender = 'user' AND reply_to_message_id IS NULL
            AND model IS NULL AND latency_ms IS NULL AND error IS NULL)
    )
);

-- FR-4: keep the cited pages and excerpt even if the document index changes.
CREATE TABLE IF NOT EXISTS sources (
    id         INTEGER PRIMARY KEY,
    message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    chunk_id   TEXT NOT NULL,
    doc_code   TEXT NOT NULL,
    document_version TEXT,
    page_start INTEGER CHECK (page_start >= 1),
    page_end   INTEGER CHECK (page_end IS NULL OR (page_start IS NOT NULL AND page_end >= page_start)),
    excerpt    TEXT,
    score      REAL,
    position   INTEGER NOT NULL CHECK (position >= 1),
    UNIQUE (message_id, position)
);

CREATE TABLE IF NOT EXISTS feedback (
    id         INTEGER PRIMARY KEY,
    message_id INTEGER NOT NULL UNIQUE REFERENCES messages(id) ON DELETE CASCADE,
    is_useful  INTEGER NOT NULL CHECK (is_useful IN (0, 1)),
    comment    TEXT,
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_session_user ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_conversation_user ON conversations(user_id, last_activity_at);
CREATE INDEX IF NOT EXISTS idx_message_conversation ON messages(conversation_id, created_at);
CREATE INDEX IF NOT EXISTS idx_message_reply_to ON messages(reply_to_message_id);
CREATE INDEX IF NOT EXISTS idx_source_message ON sources(message_id);

CREATE TRIGGER IF NOT EXISTS reply_to_user_in_same_conversation
BEFORE INSERT ON messages
WHEN NEW.reply_to_message_id IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM messages
    WHERE id = NEW.reply_to_message_id
        AND conversation_id = NEW.conversation_id
        AND sender = 'user'
)
BEGIN
    SELECT RAISE(ABORT, 'A reply must reference a user message in the same conversation');
END;

CREATE TRIGGER IF NOT EXISTS source_only_for_assistant
BEFORE INSERT ON sources
WHEN (SELECT sender FROM messages WHERE id = NEW.message_id) = 'user'
BEGIN
    SELECT RAISE(ABORT, 'Sources can only be attached to assistant messages');
END;

-- FR-20: users can rate assistant replies.
CREATE TRIGGER IF NOT EXISTS feedback_only_for_assistant
BEFORE INSERT ON feedback
WHEN (SELECT sender FROM messages WHERE id = NEW.message_id) = 'user'
BEGIN
    SELECT RAISE(ABORT, 'Feedback can only be attached to assistant messages');
END;

-- Update the timestamp used to sort conversations by activity.
CREATE TRIGGER IF NOT EXISTS conversation_activity
AFTER INSERT ON messages
BEGIN
    UPDATE conversations
    SET last_activity_at = NEW.created_at
    WHERE id = NEW.conversation_id;
END;