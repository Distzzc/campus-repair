BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS logistics_notices (
 id INTEGER PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL, building TEXT NOT NULL,
 body TEXT NOT NULL, source TEXT NOT NULL, source_url TEXT NOT NULL,
 starts INTEGER NOT NULL, ends INTEGER NOT NULL CHECK(ends > starts),
 published INTEGER NOT NULL DEFAULT 0, demo INTEGER NOT NULL DEFAULT 0, version INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS logistics_notice_scope ON logistics_notices(published,category,building,starts,ends);
CREATE TABLE IF NOT EXISTS logistics_guides (
 id INTEGER PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL, body TEXT NOT NULL,
 source TEXT NOT NULL, source_url TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1,
 published_version INTEGER, demo INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS logistics_guide_editions (
 guide_id INTEGER NOT NULL REFERENCES logistics_guides(id), version INTEGER NOT NULL,
 title TEXT NOT NULL, category TEXT NOT NULL, body TEXT NOT NULL, source TEXT NOT NULL, source_url TEXT NOT NULL,
 PRIMARY KEY(guide_id,version)
);
CREATE TABLE IF NOT EXISTS logistics_passages (
 guide_id INTEGER NOT NULL, version INTEGER NOT NULL, position INTEGER NOT NULL,
 section TEXT NOT NULL, excerpt TEXT NOT NULL, vector BLOB,
 PRIMARY KEY(guide_id,version,position),
 FOREIGN KEY(guide_id,version) REFERENCES logistics_guide_editions(guide_id,version)
);
CREATE TABLE IF NOT EXISTS logistics_conversations (
 id TEXT PRIMARY KEY, session_id TEXT NOT NULL REFERENCES sessions(token_hash) ON DELETE CASCADE,
 user_id INTEGER NOT NULL REFERENCES users(id), context TEXT NOT NULL, turn INTEGER NOT NULL,
 expires INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS logistics_conversation_expiry ON logistics_conversations(expires);
CREATE TABLE IF NOT EXISTS logistics_mcp_state (
 id INTEGER PRIMARY KEY CHECK(id=1), tools TEXT NOT NULL
);
INSERT OR IGNORE INTO logistics_mcp_state(id,tools) VALUES (1,'[]');
CREATE TABLE IF NOT EXISTS logistics_tool_calls (
 id INTEGER PRIMARY KEY, tool TEXT NOT NULL, outcome TEXT NOT NULL CHECK(outcome IN ('success','denied','error')),
 user_id INTEGER NOT NULL REFERENCES users(id), conversation TEXT NOT NULL, turn INTEGER NOT NULL,
 occurred INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS logistics_seed_markers (name TEXT PRIMARY KEY);
PRAGMA user_version=2;
COMMIT;
