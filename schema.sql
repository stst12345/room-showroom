-- 🛋️ 핀룸 (room.1yeol.com) — Cloudflare D1 / SQLite schema
-- 적용: wrangler d1 execute room-showroom-db --remote --file schema.sql
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS rooms (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  type TEXT NOT NULL DEFAULT 'user' CHECK (type IN ('official', 'user')),
  title TEXT NOT NULL,
  category TEXT NOT NULL CHECK (category IN ('desk', 'studio', 'living', 'kitchen', 'bedroom', 'camping')),
  description TEXT NOT NULL DEFAULT '',
  image_url TEXT NOT NULL DEFAULT '',
  image_data TEXT NOT NULL DEFAULT '',
  author_nick TEXT NOT NULL DEFAULT '핀룸',
  password_hash TEXT NOT NULL DEFAULT 'seed-account-disabled',
  password_salt TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'hidden', 'deleted')),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX IF NOT EXISTS idx_rooms_status_category ON rooms (status, category, created_at DESC);

CREATE TABLE IF NOT EXISTS pins (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  room_id INTEGER NOT NULL REFERENCES rooms (id) ON DELETE CASCADE,
  product_name TEXT NOT NULL,
  brand TEXT NOT NULL DEFAULT '',
  price INTEGER NOT NULL DEFAULT 0,
  coupang_url TEXT NOT NULL,
  image_url TEXT NOT NULL DEFAULT '',
  emoji TEXT NOT NULL DEFAULT '🛋️',
  x_pct REAL NOT NULL,
  y_pct REAL NOT NULL,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX IF NOT EXISTS idx_pins_room ON pins (room_id);

CREATE TABLE IF NOT EXISTS click_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  pin_id INTEGER NOT NULL REFERENCES pins (id) ON DELETE CASCADE,
  room_id INTEGER NOT NULL,
  click_date TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX IF NOT EXISTS idx_click_events_date ON click_events (click_date);
CREATE INDEX IF NOT EXISTS idx_click_events_pin ON click_events (pin_id);
CREATE INDEX IF NOT EXISTS idx_click_events_room ON click_events (room_id);

CREATE TABLE IF NOT EXISTS likes (
  room_id INTEGER NOT NULL REFERENCES rooms (id) ON DELETE CASCADE,
  voter_key TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (room_id, voter_key)
);

CREATE TABLE IF NOT EXISTS comments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  room_id INTEGER NOT NULL REFERENCES rooms (id) ON DELETE CASCADE,
  body TEXT NOT NULL,
  author_nick TEXT NOT NULL DEFAULT '익명',
  password_hash TEXT NOT NULL DEFAULT 'seed-account-disabled',
  password_salt TEXT NOT NULL DEFAULT '',
  is_hidden INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_comments_room ON comments (room_id, is_hidden, created_at DESC);

CREATE TABLE IF NOT EXISTS reports (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  comment_id INTEGER NOT NULL REFERENCES comments (id) ON DELETE CASCADE,
  room_id INTEGER NOT NULL,
  reason TEXT NOT NULL,
  reporter_key TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved', 'dismissed')),
  created_at TEXT NOT NULL,
  UNIQUE (comment_id, reporter_key)
);

CREATE TABLE IF NOT EXISTS coupang_cache (
  cache_key TEXT PRIMARY KEY,
  payload TEXT NOT NULL,
  source TEXT NOT NULL DEFAULT 'coupang',
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rate_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  client_key TEXT NOT NULL,
  action TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_rate_events_lookup ON rate_events (client_key, action, created_at);
