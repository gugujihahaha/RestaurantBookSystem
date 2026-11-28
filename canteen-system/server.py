import argparse
from campus import configure_campus, customization
import hashlib
import hmac
import json
import secrets
import database
from contextlib import closing
from datetime import datetime, timedelta
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
DB = ROOT / "data" / "canteen.sqlite3"
SLOT = timedelta(minutes=15)
FINAL = ("completed", "cancelled", "expired")


def now():
    return datetime.now().replace(microsecond=0)


def stamp(value):
    return value.isoformat(timespec="minutes")


def connect():
    return database.connect(DB)


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)


def create_user(db, username, name, role, password, stall_id=None):
    salt = secrets.token_bytes(16)
    return db.execute(
        "INSERT INTO users(username,name,role,salt,password,stall_id) VALUES(?,?,?,?,?,?)",
        (username, name, role, salt, password_hash(password, salt), stall_id),
    ).lastrowid


def init_db(refresh_demo=False):
    DB.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect()) as db:
        if database.backend() == "sqlite": db.execute("PRAGMA journal_mode = WAL")
        schema = "schema_mysql.sql" if database.backend() == "mysql" else "schema.sql"
        db.executescript((ROOT / schema).read_text(encoding="utf-8"))
        if "managed_canteen" not in database.columns(db, "users"):
            db.execute("ALTER TABLE users ADD COLUMN managed_canteen TEXT NOT NULL DEFAULT ''")
        columns = database.columns(db, "order_items")
        for column in ("spice", "flavor", "note", "sweetness", "ice"):
            if column not in columns:
                db.execute(f"ALTER TABLE order_items ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")
        db.commit()
        db.execute("BEGIN IMMEDIATE")
        with db:
            fresh = not db.execute("SELECT 1 FROM users LIMIT 1").fetchone()
            if fresh:
                for name in ("一食堂", "二食堂"):
                    db.execute("INSERT INTO stalls(name) VALUES (?)", (name,))
                create_user(db, "student", "林同学", "student", "12345")
                create_user(db, "student2", "陈同学", "student", "12345")
                create_user(db, "staff", "一食堂值班员", "staff", "12345", 1)
                create_user(db, "staff2", "二食堂值班员", "staff", "12345", 2)
                create_user(db, "admin", "食堂管理员", "admin", "12345")
            db.execute("UPDATE stalls SET name='一食堂' WHERE name='一食堂 · 家常菜'")
            db.execute("UPDATE stalls SET name='二食堂' WHERE name='二食堂 · 面食窗口'")
            if not db.execute("SELECT 1 FROM stalls WHERE name IN ('小时代食堂','小时代食堂 · 历史综合窗口')").fetchone():
                db.execute("INSERT INTO stalls(name) VALUES('小时代食堂')")
            hour_stall = db.execute("SELECT id FROM stalls WHERE name IN ('小时代食堂','小时代食堂 · 历史综合窗口')").fetchone()[0]
            if not db.execute("SELECT 1 FROM users WHERE username='staff3'").fetchone():
                create_user(db, "staff3", "小时代值班员", "staff", "12345", hour_stall)
            configure_campus(db, create_user, (now() + timedelta(days=1)).date().isoformat(), fresh or refresh_demo)
            if fresh:
                db.execute("UPDATE users SET managed_canteen='一食堂',name='一食堂总负责人' WHERE username='staff'")
                db.execute("UPDATE users SET managed_canteen='二食堂',name='二食堂总负责人' WHERE username='staff2'")
                create_user(db, "ywj", "小时代总负责人", "staff", "12345", hour_stall)
                db.execute("UPDATE users SET managed_canteen='小时代食堂' WHERE username='ywj'")
            if not (fresh or refresh_demo):
                return
            tomorrow = (now() + timedelta(days=1)).date().isoformat()
            dishes = [
                (1, "照烧鸡腿饭", 1350, 24), (1, "番茄炒蛋盖饭", 1050, 18),
                (1, "紫菜蛋花汤", 250, 35), (2, "红烧牛肉面", 1500, 26),
                (2, "鲜肉馄饨", 1200, 18), (2, "香菇青菜包", 250, 30),
                (1, "宫保鸡丁盖饭", 1300, 40), (1, "土豆炖牛肉盖饭", 1600, 30),
                (1, "香菇滑鸡饭", 1300, 35), (1, "鱼香肉丝盖饭", 1200, 45),
                (1, "红烧排骨饭", 1600, 30), (1, "麻婆豆腐盖饭", 1000, 35),
                (1, "木耳肉片盖饭", 1200, 30), (1, "地三鲜盖饭", 1050, 30),
                (1, "冬瓜肉丸汤", 500, 40), (1, "玉米排骨汤", 600, 35),
                (1, "菌菇豆腐汤", 400, 35), (1, "西红柿蛋汤", 300, 40),
                (2, "香菇鸡汤面", 1300, 35), (2, "番茄鸡蛋面", 1000, 40),
                (2, "葱油拌面", 800, 40), (2, "炸酱面", 1200, 35),
                (2, "酸菜肉丝面", 1200, 35), (2, "鲜肉小笼包", 800, 40),
                (2, "白菜猪肉水饺", 1200, 35), (2, "韭菜鸡蛋水饺", 1000, 35),
            ]
            stall_ids = [row[0] for row in db.execute(
                "SELECT id FROM stalls WHERE name IN ('一食堂','二食堂','小时代食堂')")]
            for stall in stall_ids:
                for _, name, price, quantity in dishes:
                    db.execute(
                        """INSERT OR IGNORE INTO offers(stall_id,name,price,quantity,remaining,cutoff,pickup_from,pickup_to)
                           VALUES(?,?,?,?,?,?,?,?)""",
                        (stall, name, price, quantity, quantity, tomorrow + "T10:30",
                         tomorrow + "T11:30", tomorrow + "T13:00"),
                    )



class ApiError(Exception):
    def __init__(self, message, status=400):
        self.message = message
        self.status = status


def require(condition, message, status=400):
    if not condition:
        raise ApiError(message, status)


def string(data, key, limit=100):
    value = data.get(key)
    require(isinstance(value, str) and 0 < len(value.strip()) <= limit, f"{key} 不能为空或过长")
    return value.strip()


def integer(data, key, lower=1, upper=1000000):
    value = data.get(key)
    require(type(value) is int and lower <= value <= upper, f"{key} 超出有效范围")
    return value


def moment(data, key):
    value = string(data, key, 16)
    try:
        result = datetime.strptime(value, "%Y-%m-%dT%H:%M")
    except ValueError:
        raise ApiError(f"{key} 时间格式无效")
    require(stamp(result) == value, f"{key} 时间格式无效")
    return result


def rows(db, sql, args=()):
    return [dict(row) for row in db.execute(sql, args)]


def get_order(db, user, order_id):
    order = db.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
    allowed = order and (
        (user["role"] == "student" and order["student_id"] == user["id"])
        or (user["role"] == "staff" and order["stall_id"] == user["stall_id"])
    )
    require(allowed, "找不到该订单", 404)
    return order


def order_list(db, user):
    field = "student_id" if user["role"] == "student" else "stall_id"
    orders = rows(db, f"""SELECT o.*, s.name AS stall_name, u.name AS student_name,
                            r.food, r.service, r.comment
                         FROM orders o JOIN stalls s ON o.stall_id=s.id
                         JOIN users u ON o.student_id=u.id
                         LEFT JOIN reviews r ON r.order_id=o.id
                         WHERE o.{field}=? ORDER BY o.id DESC""",
                  (user["id"] if field == "student_id" else user["stall_id"],))
    for order in orders:
        order["items"] = rows(db, "SELECT name,price,quantity,spice,flavor,note,sweetness,ice FROM order_items WHERE order_id=?", (order["id"],))
        order["can_cancel"] = cancellable(order)
        order["can_expire"] = order["status"] not in FINAL and now() >= datetime.fromisoformat(order["pickup_end"])
        if user["role"] == "staff":
            order.pop("code")
    return orders


def cancellable(order):
    return order["status"] in ("pending", "accepted") and now() < datetime.fromisoformat(order["cancel_until"])


def place_order(db, user, data):
    request_id = data.get("request_id")
    payload = json.dumps({key: value for key, value in data.items() if key != "request_id"}, sort_keys=True, ensure_ascii=False)
    if request_id is not None:
        require(isinstance(request_id, str) and 8 <= len(request_id) <= 100, "请求编号无效")
        previous = db.execute("SELECT * FROM order_requests WHERE student_id=? AND request_id=?",
                              (user["id"], request_id)).fetchone()
        if previous:
            require(previous["payload"] == payload, "请求编号已用于其他订单", 409)
            order = db.execute("SELECT id,code FROM orders WHERE id=?", (previous["order_id"],)).fetchone()
            return dict(order)
    start = moment(data, "pickup_start")
    end = start + SLOT
    items = data.get("items")
    require(isinstance(items, list) and 1 <= len(items) <= 30, "请选择餐品")
    require(start > now() and start.minute % 15 == 0, "请选择有效的取餐时段")
    lines = {}
    preferences = {}
    for item in items:
        require(isinstance(item, dict), "餐品格式无效")
        offer_id = integer(item, "offer_id")
        require(offer_id not in lines, "餐品不能重复")
        quantity = integer(item, "quantity", 1, 99)
        offer = db.execute(
            """SELECT o.* FROM offers o JOIN stalls s ON s.id=o.stall_id
               WHERE o.id=? AND o.active=1 AND s.active=1""", (offer_id,),
        ).fetchone()
        require(offer is not None, "餐品已暂停供应", 409)
        require(now() < datetime.fromisoformat(offer["cutoff"]), f'{offer["name"]} 已截止预订', 409)
        require(offer["pickup_from"] <= stamp(start) and stamp(end) <= offer["pickup_to"],
                f'{offer["name"]} 不支持所选取餐时段')
        require(offer["remaining"] >= quantity, f'{offer["name"]} 余量不足', 409)
        spice = item.get("spice", "标准")
        flavor = item.get("flavor", "标准")
        note = item.get("note", "")
        require(spice in ("标准", "不辣", "微辣", "中辣", "重辣"), "辣度选项无效")
        require(flavor in ("标准", "清淡", "少盐", "少油"), "口味选项无效")
        require(isinstance(note, str) and len(note) <= 200, "备注不能超过200字")
        sweetness = item.get("sweetness", "标准")
        ice = item.get("ice", "标准")
        require(sweetness in ("标准", "无糖", "三分糖", "五分糖", "七分糖", "全糖"), "糖度无效")
        require(ice in ("标准", "正常冰", "少冰", "去冰", "常温", "热饮"), "冰量无效")
        kind = customization(offer["name"])
        require(kind == "savory" or (spice == "标准" and flavor == "标准"), "该餐品不支持辣度或口味选择")
        require(kind == "drink" or (sweetness == "标准" and ice == "标准"), "该餐品不支持糖度或冰量选择")
        preferences[offer_id] = (spice, flavor, note.strip(), sweetness, ice)
        lines[offer_id] = (offer, quantity)
    stalls = {offer["stall_id"] for offer, _ in lines.values()}
    require(len(stalls) == 1, "不同档口的餐品请分别下单")
    code = secrets.token_hex(4).upper()
    while db.execute("SELECT 1 FROM orders WHERE code=?", (code,)).fetchone():
        code = secrets.token_hex(4).upper()
    total = sum(offer["price"] * quantity for offer, quantity in lines.values())
    deadline = min(offer["cutoff"] for offer, _ in lines.values())
    order_id = db.execute(
        """INSERT INTO orders(student_id,stall_id,pickup_start,pickup_end,cancel_until,code,total,created_at)
           VALUES(?,?,?,?,?,?,?,?)""",
        (user["id"], stalls.pop(), stamp(start), stamp(end), deadline, code, total, now().isoformat()),
    ).lastrowid
    for offer_id, (offer, quantity) in lines.items():
        db.execute("UPDATE offers SET remaining=remaining-? WHERE id=?", (quantity, offer_id))
        db.execute("INSERT INTO order_items(order_id,offer_id,name,price,quantity,spice,flavor,note,sweetness,ice) VALUES(?,?,?,?,?,?,?,?,?,?)",
                   (order_id, offer_id, offer["name"], offer["price"], quantity, *preferences[offer_id]))
    if request_id is not None:
        db.execute("INSERT INTO order_requests VALUES(?,?,?,?)", (user["id"], request_id, payload, order_id))
    return {"id": order_id, "code": code}


def cancel_order(db, order, reason):
    db.execute("UPDATE orders SET status='cancelled',payment='refunded',reason=? WHERE id=?",
               (reason, order["id"]))
    db.execute("""UPDATE offers SET remaining=remaining+(
                   SELECT quantity FROM order_items WHERE order_id=? AND offer_id=offers.id)
                   WHERE id IN (SELECT offer_id FROM order_items WHERE order_id=?)""",
               (order["id"], order["id"]))


def publish(db, user, data):
    name = string(data, "name", 60)
    price = integer(data, "price", 1, 100000)
    quantity = integer(data, "quantity", 1, 10000)
    cutoff = moment(data, "cutoff")
    start = moment(data, "pickup_from")
    end = moment(data, "pickup_to")
    require(now() < cutoff <= start < end, "时间顺序应为当前时间、预订截止、取餐开始、取餐结束")
    require(start.date() == end.date() and start.minute % 15 == 0 and end.minute % 15 == 0,
            "取餐时间须在同一天，且对齐至 15 分钟")
    require(db.execute("SELECT active FROM stalls WHERE id=?", (user["stall_id"],)).fetchone()["active"],
            "档口已停用")
    db.execute("""INSERT INTO offers(stall_id,name,price,quantity,remaining,cutoff,pickup_from,pickup_to)
                  VALUES (?,?,?,?,?,?,?,?)""",
               (user["stall_id"], name, price, quantity, quantity, stamp(cutoff), stamp(start), stamp(end)))


def stats(db):
    return {
        "summary": dict(db.execute("""SELECT count(*) AS orders,
            coalesce(sum(status='completed'),0) AS completed,
            coalesce(sum(CASE WHEN status='completed' THEN total ELSE 0 END),0) AS sales,
            (SELECT coalesce(sum(quantity),0) FROM order_items) AS portions FROM orders""").fetchone()),
        "dishes": rows(db, """SELECT i.name,s.name AS stall,sum(i.quantity) AS ordered,
            sum(CASE WHEN o.status='completed' THEN i.quantity ELSE 0 END) AS completed
            FROM order_items i JOIN orders o ON i.order_id=o.id JOIN stalls s ON s.id=o.stall_id
            GROUP BY s.id,i.name ORDER BY ordered DESC,i.name"""),
        "slots": rows(db, """SELECT substr(pickup_start,12,5) AS slot,count(*) AS orders
            FROM orders GROUP BY slot ORDER BY slot"""),
    }


def dispatch(db, user, method, path, data):
    role = user["role"]
    if method == "GET":
        if path == "/api/session":
            return user
        if path == "/api/community" and role == "student":
            return {
                "favorites": rows(db, "SELECT stall_id,dish_name FROM favorites WHERE student_id=?", (user["id"],)),
                "stalls": rows(db, """SELECT s.*,coalesce(p.location,'') AS location,
                    coalesce(p.hours,'') AS hours,coalesce(p.instructions,'') AS instructions
                    FROM stalls s LEFT JOIN stall_profiles p ON p.stall_id=s.id WHERE s.active=1"""),
                "reviews": rows(db, """SELECT r.*,o.stall_id,substr(o.created_at,1,10) AS order_date
                    FROM reviews r JOIN orders o ON o.id=r.order_id ORDER BY o.id DESC LIMIT 200"""),
            }
        if path == "/api/menu" and role == "student":
            menu = rows(db, """SELECT o.*,s.name AS stall_name,s.canteen,s.floor FROM offers o JOIN stalls s ON s.id=o.stall_id
                         WHERE o.active=1 AND s.active=1 AND o.pickup_to>? ORDER BY o.pickup_from,o.stall_id,o.id""", (stamp(now()),))
            for offer in menu: offer["customization"] = customization(offer["name"])
            return menu
        if path == "/api/orders" and role in ("student", "staff"):
            return order_list(db, user)
        if path == "/api/stall-profile" and role == "staff":
            profile = db.execute("SELECT * FROM stall_profiles WHERE stall_id=?", (user["stall_id"],)).fetchone()
            return dict(profile) if profile else {"location": "", "hours": "", "instructions": ""}
        if path == "/api/offers" and role == "staff":
            return rows(db, "SELECT * FROM offers WHERE stall_id=? ORDER BY id DESC", (user["stall_id"],))
        if path == "/api/admin" and role == "admin":
            return {
                "stalls": rows(db, "SELECT * FROM stalls ORDER BY id"),
                "staff": rows(db, """SELECT u.id,u.username,u.name,u.stall_id,u.active,u.managed_canteen,s.name AS stall_name
                         FROM users u JOIN stalls s ON s.id=u.stall_id WHERE u.role='staff' ORDER BY u.id"""),
                "complaints": rows(db, """SELECT c.*,u.name AS student_name FROM complaints c
                         JOIN users u ON u.id=c.student_id ORDER BY c.id DESC"""),
                "stats": stats(db),
            }
        if path == "/api/complaints" and role == "student":
            return rows(db, "SELECT * FROM complaints WHERE student_id=? ORDER BY id DESC", (user["id"],))
    if method == "POST":
        if path == "/api/favorite" and role == "student":
            stall = integer(data, "stall_id")
            name = data.get("dish_name", "")
            require(isinstance(name, str) and len(name) <= 60, "餐品名称无效")
            require(db.execute("SELECT 1 FROM stalls WHERE id=?", (stall,)).fetchone(), "档口不存在", 404)
            require(not name or db.execute("SELECT 1 FROM offers WHERE stall_id=? AND name=?", (stall, name)).fetchone(), "餐品不存在", 404)
            if integer(data, "saved", 0, 1):
                db.execute("INSERT OR IGNORE INTO favorites VALUES(?,?,?)", (user["id"], stall, name))
            else:
                db.execute("DELETE FROM favorites WHERE student_id=? AND stall_id=? AND dish_name=?", (user["id"], stall, name))
            return {}
        if path == "/api/stall-profile" and role in ("staff", "admin"):
            stall = user["stall_id"] if role == "staff" else integer(data, "stall_id")
            values = [data.get(key, "") for key in ("location", "hours", "instructions")]
            require(all(isinstance(value, str) and len(value) <= 500 for value in values), "档口资料过长")
            require(db.execute("SELECT 1 FROM stalls WHERE id=?", (stall,)).fetchone(), "档口不存在", 404)
            db.execute("""INSERT INTO stall_profiles VALUES(?,?,?,?) ON CONFLICT(stall_id)
                DO UPDATE SET location=excluded.location,hours=excluded.hours,instructions=excluded.instructions""", (stall, *values))
            return {}
        if path == "/api/orders" and role == "student":
            return place_order(db, user, data)
        if path == "/api/complaints" and role == "student":
            order_id = integer(data, "order_id")
            get_order(db, user, order_id)
            db.execute("INSERT INTO complaints(student_id,order_id,content) VALUES(?,?,?)",
                       (user["id"], order_id, string(data, "content", 500)))
            return {}
        if path == "/api/order-action" and role in ("student", "staff"):
            order = get_order(db, user, integer(data, "id"))
            act_on_order(db, user, order, data)
            return {}
        if path == "/api/stall-profile" and role == "staff":
            profile = db.execute("SELECT * FROM stall_profiles WHERE stall_id=?", (user["stall_id"],)).fetchone()
            return dict(profile) if profile else {"location": "", "hours": "", "instructions": ""}
        if path == "/api/offers" and role == "staff":
            publish(db, user, data)
            return {}
        if path == "/api/offer-action" and role == "staff":
            offer = db.execute("SELECT * FROM offers WHERE id=? AND stall_id=?",
                               (integer(data, "id"), user["stall_id"])).fetchone()
            require(offer is not None, "找不到该供应记录", 404)
            if data.get("action") == "toggle":
                db.execute("UPDATE offers SET active=1-active WHERE id=?", (offer["id"],))
            elif data.get("action") == "quantity":
                quantity = integer(data, "quantity", 0, 10000)
                consumed = offer["quantity"] - offer["remaining"]
                require(quantity >= consumed, f"供应总量不能少于已占用的 {consumed} 份")
                db.execute("UPDATE offers SET quantity=?,remaining=? WHERE id=?",
                           (quantity, quantity - consumed, offer["id"]))
            else:
                raise ApiError("未知供应操作")
            return {}
        if path.startswith("/api/admin/") and role == "admin":
            admin_action(db, path, data)
            return {}
    raise ApiError("接口不存在或当前角色无权限", 404)


def act_on_order(db, user, order, data):
    action = string(data, "action", 20)
    status = order["status"]
    order_id = order["id"]
    if user["role"] == "student":
        if action == "cancel":
            require(cancellable(order), "订单当前不可取消", 409)
            cancel_order(db, order, "学生取消")
        elif action == "receive":
            require(status == "completed", "核验完成后才能确认收餐", 409)
            db.execute("UPDATE orders SET received=1 WHERE id=?", (order_id,))
        elif action == "review":
            require(status == "completed" and order["received"], "请先确认收餐", 409)
            require(not db.execute("SELECT 1 FROM reviews WHERE order_id=?", (order_id,)).fetchone(),
                    "该订单已评价", 409)
            db.execute("INSERT INTO reviews VALUES(?,?,?,?)",
                       (order_id, integer(data, "food", 1, 5), integer(data, "service", 1, 5),
                        string(data, "comment", 300)))
        else:
            raise ApiError("学生无权执行该操作", 403)
        return
    transitions = {"accept": ("pending", "accepted"), "prepare": ("accepted", "preparing"),
                   "ready": ("preparing", "ready")}
    if action in transitions or action == "verify":
        require(now() < datetime.fromisoformat(order["pickup_end"]), "取餐时段已结束", 409)
    if action in transitions:
        expected, target = transitions[action]
        require(status == expected, "当前状态无法执行该操作", 409)
        db.execute("UPDATE orders SET status=? WHERE id=?", (target, order_id))
    elif action == "verify":
        require(status == "ready", "订单未待取餐，或已完成核验", 409)
        code = string(data, "code", 8).upper()
        require(hmac.compare_digest(code.encode(), order["code"].encode()), "取餐码不正确", 409)
        db.execute("UPDATE orders SET status='completed',verified_at=? WHERE id=?", (now().isoformat(), order_id))
    elif action == "reject":
        require(status not in FINAL, "订单已结束", 409)
        cancel_order(db, order, string(data, "reason", 160))
    elif action == "expire":
        require(status not in FINAL and now() >= datetime.fromisoformat(order["pickup_end"]),
                "取餐时段尚未结束，或订单已结束", 409)
        db.execute("UPDATE orders SET status='expired',reason='超时未取餐' WHERE id=?", (order_id,))
    else:
        raise ApiError("未知订单操作")


def admin_action(db, path, data):
    if path == "/api/admin/stall":
        name = string(data, "name", 80)
        existing = db.execute("SELECT * FROM stalls WHERE id=?", (data.get("id"),)).fetchone() if "id" in data else None
        require("id" not in data or existing is not None, "档口不存在", 404)
        canteen = data.get("canteen", existing["canteen"] if existing else "")
        require(canteen in ("一食堂", "二食堂", "小时代食堂"), "请选择食堂")
        floor = integer(data, "floor", 1, 2) if "floor" in data else (existing["floor"] if existing else 1)
        require(canteen != "小时代食堂" or floor == 1, "小时代仅设一楼")
        if existing and existing["canteen"] != canteen:
            require(not db.execute("SELECT 1 FROM orders WHERE stall_id=? AND status NOT IN ('completed','cancelled','expired')",
                                   (existing["id"],)).fetchone(), "存在进行中订单，不能变更食堂", 409)
            require(not db.execute("SELECT 1 FROM users WHERE stall_id=? AND managed_canteen<>''",
                                   (existing["id"],)).fetchone(), "请先调整绑定该窗口的负责人", 409)
        if "id" not in data:
            db.execute("INSERT INTO stalls(name,canteen,floor) VALUES (?,?,?)", (name,canteen,floor))
        else:
            result = db.execute("UPDATE stalls SET name=?,active=?,canteen=?,floor=? WHERE id=?",
                                (name, integer(data, "active", 0, 1), canteen, floor, integer(data, "id")))
            require(result.rowcount, "档口不存在", 404)
    elif path == "/api/admin/staff":
        name = string(data, "name", 80)
        stall = integer(data, "stall_id")
        target = db.execute("SELECT * FROM stalls WHERE id=?", (stall,)).fetchone()
        require(target, "档口不存在", 404)
        previous = db.execute("SELECT * FROM users WHERE id=? AND role='staff'", (data.get("id"),)).fetchone() if "id" in data else None
        managed = data.get("managed_canteen", previous["managed_canteen"] if previous else "")
        require(managed in ("", "一食堂", "二食堂", "小时代食堂"), "负责人食堂无效")
        require(not managed or target["canteen"] == managed, "负责食堂必须与绑定窗口所属食堂一致")
        if "id" not in data:
            password = string(data, "password", 100)
            require(len(password) >= 5, "密码至少需要 5 个字符")
            user_id = create_user(db, string(data, "username", 40), name, "staff", password, stall)
            db.execute("UPDATE users SET managed_canteen=? WHERE id=?", (managed,user_id))
        else:
            result = db.execute("UPDATE users SET name=?,stall_id=?,active=?,managed_canteen=? WHERE id=? AND role='staff'",
                                (name, stall, integer(data, "active", 0, 1), managed, integer(data, "id")))
            require(result.rowcount, "工作人员不存在", 404)
            if data["active"] == 0:
                db.execute("DELETE FROM sessions WHERE user_id=?", (data["id"],))
    elif path == "/api/admin/complaint":
        result = db.execute("UPDATE complaints SET reply=? WHERE id=? AND reply IS NULL",
                            (string(data, "reply", 500), integer(data, "id")))
        require(result.rowcount, "投诉不存在或已经处理", 409)
    else:
        raise ApiError("接口不存在", 404)


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, content, mime="application/json; charset=utf-8", cookie=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(content)

    def json(self, value, status=200, cookie=None):
        self.respond(status, json.dumps(value, ensure_ascii=False).encode(), cookie=cookie)

    def body(self):
        require(self.headers.get_content_type() == "application/json", "请提交 JSON", 415)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            require(0 < size <= 64000, "请求大小无效", 413)
            data = json.loads(self.rfile.read(size))
        except (ValueError, UnicodeError):
            raise ApiError("请求格式无效")
        require(isinstance(data, dict), "请求格式无效")
        return data

    def token(self):
        try:
            cookie = SimpleCookie(self.headers.get("Cookie", ""))
        except CookieError:
            return ""
        return cookie["canteen_session"].value if "canteen_session" in cookie else ""

    def login(self, db, data):
        username = string(data, "username", 40)
        password = string(data, "password", 100)
        user = db.execute("SELECT * FROM users WHERE username=? AND active=1", (username,)).fetchone()
        require(user and hmac.compare_digest(password_hash(password, user["salt"]), user["password"]),
                "账号或密码错误", 401)
        token = secrets.token_urlsafe(32)
        db.execute("DELETE FROM sessions WHERE expires<=? OR token=?", (now().isoformat(), self.token()))
        db.execute("INSERT INTO sessions VALUES(?,?,?)",
                   (token, user["id"], (now() + timedelta(hours=8)).isoformat()))
        return f"canteen_session={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age=28800"

    def api(self, method, path):
        cookie = None
        try:
            data = self.body() if method == "POST" else {}
            with closing(connect()) as db, db:
                db.execute("BEGIN IMMEDIATE" if method == "POST" else "BEGIN")
                if method == "POST" and path == "/api/login":
                    cookie = self.login(db, data)
                    result = {}
                elif method == "POST" and path == "/api/register":
                    username = string(data, "username", 40)
                    require(len(username) >= 4 and all(c.isascii() and (c.isalnum() or c == "_") for c in username), "账号需为4至40位字母、数字或下划线")
                    password = string(data, "password", 100)
                    require(len(password) >= 5, "密码至少5位")
                    require(password == data.get("confirm_password"), "两次密码不一致")
                    create_user(db, username, string(data, "name", 60), "student", password)
                    cookie = self.login(db, data)
                    result = {}
                elif method == "POST" and path == "/api/logout":
                    db.execute("DELETE FROM sessions WHERE token=?", (self.token(),))
                    cookie = "canteen_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"
                    result = {}
                else:
                    user = db.execute(
                        """SELECT u.id,u.name,u.role,u.stall_id,u.managed_canteen,s.name AS stall_name FROM sessions t
                           JOIN users u ON u.id=t.user_id LEFT JOIN stalls s ON s.id=u.stall_id
                           WHERE t.token=? AND t.expires>? AND u.active=1""",
                        (self.token(), now().isoformat()),
                    ).fetchone()
                    require(user is not None, "请先登录", 401)
                    user = dict(user)
                    if path == "/api/managed-windows" and method == "GET":
                        result = rows(db, "SELECT id,name FROM stalls WHERE canteen=? AND active=1", (user["managed_canteen"],)) if user["managed_canteen"] else []
                    else:
                        selected = self.headers.get("X-Window")
                        if selected and user["managed_canteen"]:
                            require(selected.isdigit(), "窗口无效")
                            require(db.execute("SELECT 1 FROM stalls WHERE id=? AND canteen=? AND active=1", (int(selected),user["managed_canteen"])).fetchone(), "无权管理该窗口",403)
                            user["stall_id"] = int(selected)
                        result = dispatch(db, user, method, path, data)
            self.json(result, cookie=cookie)
        except ApiError as error:
            self.json({"error": error.message}, error.status)
        except database.INTEGRITY_ERRORS:
            self.json({"error": "名称、账号或供应记录已存在，或数据违反约束"}, 409)
        except database.OPERATIONAL_ERRORS as error:
            self.log_error("%s", error)
            self.json({"error": "数据库暂时不可用，请重试"}, 503)

    def do_GET(self):
        path = urlsplit(self.path).path
        static = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
                  "/style.css": ("style.css", "text/css"), "/finish.css": ("finish.css", "text/css")}
        if path in static:
            filename, mime = static[path]
            self.respond(200, (ROOT / "web" / filename).read_bytes(), mime + "; charset=utf-8")
        elif path.startswith("/assets/") and path.removeprefix("/assets/") in {
                image.name for image in (ROOT / "web" / "assets").glob("*.jpg")}:
            image = ROOT / "web" / "assets" / path.rsplit("/", 1)[-1]
            if image.is_file():
                self.respond(200, image.read_bytes(), "image/jpeg")
            else:
                self.json({"error": "图片不存在"}, 404)
        elif path.startswith("/api/"):
            self.api("GET", path)
        else:
            self.json({"error": "页面不存在"}, 404)

    def do_POST(self):
        self.api("POST", urlsplit(self.path).path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="校园食堂餐品预订系统")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--demo-menu", action="store_true", help="为次日补充演示菜单，保留现有数据")
    args = parser.parse_args()
    init_db(args.demo_menu)
    print(f"校园食堂已启动：http://{args.host}:{args.port}", flush=True)
    with ThreadingHTTPServer((args.host, args.port), Handler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
