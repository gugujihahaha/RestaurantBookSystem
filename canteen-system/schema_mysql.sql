-- MySQL 8.0.16+ relational schema. Amounts are integer cents, times are local ISO strings.
CREATE TABLE IF NOT EXISTS transaction_guard (id INT PRIMARY KEY) ENGINE=InnoDB;
INSERT IGNORE INTO transaction_guard VALUES(1);
CREATE TABLE IF NOT EXISTS stalls (
 id INT PRIMARY KEY AUTO_INCREMENT, name VARCHAR(160) NOT NULL UNIQUE,
 active INT NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
 canteen VARCHAR(60) NOT NULL DEFAULT '', floor INT NOT NULL DEFAULT 1 CHECK(floor IN (1,2))
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS users (
 id INT PRIMARY KEY AUTO_INCREMENT, username VARCHAR(40) NOT NULL UNIQUE,
 name VARCHAR(60) NOT NULL, role VARCHAR(16) NOT NULL CHECK(role IN ('student','staff','admin')),
 salt VARBINARY(16) NOT NULL, password VARBINARY(64) NOT NULL,
 stall_id INT NULL, active INT NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
 managed_canteen VARCHAR(60) NOT NULL DEFAULT '',
 FOREIGN KEY(stall_id) REFERENCES stalls(id), CHECK ((role='staff')=(stall_id IS NOT NULL))
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS sessions (
 token VARCHAR(100) PRIMARY KEY, user_id INT NOT NULL, expires VARCHAR(32) NOT NULL,
 FOREIGN KEY(user_id) REFERENCES users(id), INDEX sessions_expiry(expires)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS offers (
 id INT PRIMARY KEY AUTO_INCREMENT, stall_id INT NOT NULL, name VARCHAR(160) NOT NULL,
 price INT NOT NULL CHECK(price>0), quantity INT NOT NULL CHECK(quantity>=0),
 remaining INT NOT NULL, cutoff VARCHAR(32) NOT NULL,
 pickup_from VARCHAR(32) NOT NULL, pickup_to VARCHAR(32) NOT NULL,
 active INT NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
 FOREIGN KEY(stall_id) REFERENCES stalls(id), UNIQUE(stall_id,name,pickup_from,pickup_to),
 CHECK(remaining BETWEEN 0 AND quantity), CHECK(cutoff<=pickup_from AND pickup_from<pickup_to), INDEX offers_pickup(pickup_to)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS orders (
 id INT PRIMARY KEY AUTO_INCREMENT, student_id INT NOT NULL, stall_id INT NOT NULL,
 pickup_start VARCHAR(32) NOT NULL, pickup_end VARCHAR(32) NOT NULL, cancel_until VARCHAR(32) NOT NULL,
 code VARCHAR(8) NOT NULL UNIQUE, total INT NOT NULL CHECK(total>0),
 status VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','accepted','preparing','ready','completed','cancelled','expired')),
 payment VARCHAR(16) NOT NULL DEFAULT 'paid' CHECK(payment IN ('paid','refunded')),
 received INT NOT NULL DEFAULT 0 CHECK(received IN (0,1)), reason VARCHAR(500), verified_at VARCHAR(32), created_at VARCHAR(32) NOT NULL,
 FOREIGN KEY(student_id) REFERENCES users(id), FOREIGN KEY(stall_id) REFERENCES stalls(id),
 INDEX orders_student(student_id,id), INDEX orders_stall(stall_id,id), INDEX orders_pickup(pickup_start)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS order_items (
 order_id INT NOT NULL, offer_id INT NOT NULL, name VARCHAR(160) NOT NULL,
 price INT NOT NULL CHECK(price>0), quantity INT NOT NULL CHECK(quantity>0),
 spice VARCHAR(20) NOT NULL DEFAULT '', flavor VARCHAR(20) NOT NULL DEFAULT '', note VARCHAR(200) NOT NULL DEFAULT '',
 sweetness VARCHAR(20) NOT NULL DEFAULT '', ice VARCHAR(20) NOT NULL DEFAULT '',
 PRIMARY KEY(order_id,offer_id), FOREIGN KEY(order_id) REFERENCES orders(id), FOREIGN KEY(offer_id) REFERENCES offers(id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS reviews (
 order_id INT PRIMARY KEY, food INT NOT NULL CHECK(food BETWEEN 1 AND 5), service INT NOT NULL CHECK(service BETWEEN 1 AND 5),
 comment VARCHAR(300) NOT NULL, FOREIGN KEY(order_id) REFERENCES orders(id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS complaints (
 id INT PRIMARY KEY AUTO_INCREMENT, student_id INT NOT NULL, order_id INT NOT NULL,
 content VARCHAR(500) NOT NULL, reply VARCHAR(500), FOREIGN KEY(student_id) REFERENCES users(id), FOREIGN KEY(order_id) REFERENCES orders(id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS favorites (
 student_id INT NOT NULL, stall_id INT NOT NULL, dish_name VARCHAR(160) NOT NULL DEFAULT '',
 PRIMARY KEY(student_id,stall_id,dish_name), FOREIGN KEY(student_id) REFERENCES users(id), FOREIGN KEY(stall_id) REFERENCES stalls(id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS stall_profiles (
 stall_id INT PRIMARY KEY, location VARCHAR(500) NOT NULL DEFAULT '', hours VARCHAR(500) NOT NULL DEFAULT '',
 instructions VARCHAR(500) NOT NULL DEFAULT '', FOREIGN KEY(stall_id) REFERENCES stalls(id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS order_requests (
 student_id INT NOT NULL, request_id VARCHAR(100) NOT NULL, payload TEXT NOT NULL, order_id INT NOT NULL,
 PRIMARY KEY(student_id,request_id), FOREIGN KEY(student_id) REFERENCES users(id), FOREIGN KEY(order_id) REFERENCES orders(id)
) ENGINE=InnoDB;
