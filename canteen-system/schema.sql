CREATE TABLE IF NOT EXISTS stalls (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1))
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('student','staff','admin')),
    salt BLOB NOT NULL,
    password BLOB NOT NULL,
    stall_id INTEGER REFERENCES stalls(id),
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
    CHECK ((role='staff')=(stall_id IS NOT NULL))
);

CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    expires TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS offers (
    id INTEGER PRIMARY KEY,
    stall_id INTEGER NOT NULL REFERENCES stalls(id),
    name TEXT NOT NULL,
    price INTEGER NOT NULL CHECK(price>0),
    quantity INTEGER NOT NULL CHECK(quantity>=0),
    remaining INTEGER NOT NULL CHECK(remaining BETWEEN 0 AND quantity),
    cutoff TEXT NOT NULL,
    pickup_from TEXT NOT NULL,
    pickup_to TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
    UNIQUE (stall_id,name,pickup_from,pickup_to),
    CHECK (cutoff<=pickup_from AND pickup_from<pickup_to)
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES users(id),
    stall_id INTEGER NOT NULL REFERENCES stalls(id),
    pickup_start TEXT NOT NULL,
    pickup_end TEXT NOT NULL,
    cancel_until TEXT NOT NULL,
    code TEXT NOT NULL UNIQUE,
    total INTEGER NOT NULL CHECK(total>0),
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK(status IN ('pending','accepted','preparing','ready','completed','cancelled','expired')),
    payment TEXT NOT NULL DEFAULT 'paid' CHECK(payment IN ('paid','refunded')),
    received INTEGER NOT NULL DEFAULT 0 CHECK(received IN (0,1)),
    reason TEXT,
    verified_at TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS orders_student ON orders(student_id,id);
CREATE INDEX IF NOT EXISTS orders_stall ON orders(stall_id,id);

CREATE TABLE IF NOT EXISTS order_items (
    order_id INTEGER NOT NULL REFERENCES orders(id),
    offer_id INTEGER NOT NULL REFERENCES offers(id),
    name TEXT NOT NULL,
    price INTEGER NOT NULL CHECK(price>0),
    quantity INTEGER NOT NULL CHECK(quantity>0),
    PRIMARY KEY (order_id,offer_id)
);

CREATE TABLE IF NOT EXISTS reviews (
    order_id INTEGER PRIMARY KEY REFERENCES orders(id),
    food INTEGER NOT NULL CHECK(food BETWEEN 1 AND 5),
    service INTEGER NOT NULL CHECK(service BETWEEN 1 AND 5),
    comment TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS complaints (
    id INTEGER PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES users(id),
    order_id INTEGER NOT NULL REFERENCES orders(id),
    content TEXT NOT NULL,
    reply TEXT
);

CREATE TABLE IF NOT EXISTS favorites (
 student_id INTEGER NOT NULL REFERENCES users(id),
 stall_id INTEGER NOT NULL REFERENCES stalls(id),
 dish_name TEXT NOT NULL DEFAULT '',
 PRIMARY KEY(student_id,stall_id,dish_name)
);
CREATE TABLE IF NOT EXISTS stall_profiles (
 stall_id INTEGER PRIMARY KEY REFERENCES stalls(id),
 location TEXT NOT NULL DEFAULT '',
 hours TEXT NOT NULL DEFAULT '',
 instructions TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS order_requests (
 student_id INTEGER NOT NULL REFERENCES users(id),
 request_id TEXT NOT NULL,
 payload TEXT NOT NULL,
 order_id INTEGER NOT NULL REFERENCES orders(id),
 PRIMARY KEY(student_id,request_id)
);
