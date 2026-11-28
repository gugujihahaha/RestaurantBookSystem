"""通过真实 HTTP 服务执行隔离业务回归，不读取或修改实际用户数据库。"""
import os
import json
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import timedelta
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener

os.environ["DB_BACKEND"] = "mysql" if os.environ.get("CHECK_MYSQL_DATABASE") else "sqlite"
if os.environ.get("CHECK_MYSQL_DATABASE"):
    assert os.environ["CHECK_MYSQL_DATABASE"].startswith("canteen_test_")
    os.environ["MYSQL_DATABASE"] = os.environ["CHECK_MYSQL_DATABASE"]
import server


def main():
    server.DB = server.ROOT / "data" / ("business-check-" + uuid.uuid4().hex + ".sqlite3")
    server.init_db()
    service = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    server.Handler.log_message = lambda *args: None
    threading.Thread(target=service.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{service.server_port}"
    passed = []

    def call(client, path, data=None, expected=200, window=None):
        headers = {"Content-Type": "application/json"}
        if window is not None:
            headers["X-Window"] = str(window)
        request = Request(base + "/api/" + path,
                          None if data is None else json.dumps(data).encode(), headers)
        try:
            with client.open(request, timeout=10) as response:
                status, result = response.status, json.load(response)
        except HTTPError as error:
            status, result = error.code, json.load(error)
        assert status == expected, (path, status, result)
        return result

    def login(username):
        client = build_opener(HTTPCookieProcessor(CookieJar()))
        call(client, "login", {"username": username, "password": "12345"})
        return client

    def check(name):
        passed.append(name)
        print("PASS", name, flush=True)

    try:
        anonymous = build_opener()
        call(anonymous, "orders", expected=401)
        student, second, staff, wrong, admin, manager = map(
            login, ("student", "student2", "window01", "window02", "admin", "staff"))
        registered = build_opener(HTTPCookieProcessor(CookieJar()))
        registration = dict(username="registered", name="Test", password="12345",
                            confirm_password="12345", role="admin")
        call(registered, "register", registration)
        assert call(registered, "session")["role"] == "student"
        call(registered, "register", registration, 409)
        call(student, "admin", expected=404)
        check("registration, authentication and role isolation")

        menu = call(student, "menu")
        offer = next(item for item in menu if item["stall_id"] == 4 and item["customization"] == "savory")
        assert {"07", "11", "17"}.issubset({item["pickup_from"][11:13] for item in menu})
        plain = next(item for item in menu if item["customization"] == "none")
        call(student, "orders", dict(pickup_start=plain["pickup_from"],items=[dict(offer_id=plain["id"],quantity=1,spice="重辣")]),400)
        def order(client, request_id=None):
            body = dict(pickup_start=offer["pickup_from"],
                        items=[dict(offer_id=offer["id"], quantity=1, spice="微辣", note="不放葱")])
            if request_id:
                body["request_id"] = request_id
            return call(client, "orders", body)
        def action(client, order_id, action, expected=200, **extra):
            return call(client, "order-action", dict(id=order_id, action=action, **extra), expected)
        initial = offer["remaining"]
        placed = order(student, "request-0001")
        assert order(student, "request-0001") == placed
        current = next(item for item in call(student, "menu") if item["id"] == offer["id"])
        assert current["remaining"] == initial - 1
        action(second, placed["id"], "cancel", 404)
        action(wrong, placed["id"], "accept", 404)
        action(student, placed["id"], "cancel")
        action(student, placed["id"], "cancel", 409)
        assert next(item for item in call(student, "menu") if item["id"] == offer["id"])["remaining"] == initial
        check("idempotent submission, stock restoration and cross-user/window denial")

        placed = order(student)
        for step in ("accept", "prepare", "ready"):
            action(staff, placed["id"], step)
        action(student, placed["id"], "cancel", 409)
        action(staff, placed["id"], "verify", 409, code="invalid1")
        action(staff, placed["id"], "verify", code=placed["code"])
        action(staff, placed["id"], "verify", 409, code=placed["code"])
        action(student, placed["id"], "receive")
        action(student, placed["id"], "review", food=5, service=4, comment="Test")
        action(student, placed["id"], "review", 409, food=5, service=4, comment="Repeat")
        item = call(student, "orders")[0]["items"][0]
        assert item["spice"] == "微辣" and item["note"] == "不放葱"
        check("preparation, one-time pickup, confirmation, rating and saved preferences")

        call(student, "complaints", dict(order_id=placed["id"], content="Test complaint"))
        complaint = call(admin, "admin")["complaints"][0]
        call(admin, "admin/complaint", dict(id=complaint["id"], reply="Resolved"))
        assert call(student, "complaints")[0]["reply"] == "Resolved"
        assert call(admin, "admin")["stats"]["summary"]["completed"] == 1
        call(student, "favorite", dict(stall_id=4, dish_name=offer["name"], saved=1))
        call(student, "favorite", dict(stall_id=4, dish_name=offer["name"], saved=1))
        assert len(call(student, "community")["favorites"]) == 1
        check("complaint resolution, statistics and idempotent favorites")

        rejected = order(student)
        action(staff, rejected["id"], "reject", reason="缺货")
        late = order(student)
        action(staff, late["id"], "expire", 409)
        with closing(server.connect()) as db, db:
            db.execute("UPDATE orders SET pickup_end=? WHERE id=?",
                       (server.stamp(server.now() - timedelta(minutes=1)), late["id"]))
        action(staff, late["id"], "expire")
        call(staff, "offer-action", dict(id=offer["id"], action="toggle"))
        call(student, "orders", dict(pickup_start=offer["pickup_from"],
             items=[dict(offer_id=offer["id"], quantity=1)]), 409)
        call(staff, "offer-action", dict(id=offer["id"], action="toggle"))
        check("shortage, paused supply and overdue pickup")

        windows = call(manager, "managed-windows")
        assert len(windows) == 4
        call(manager, "offers", window=windows[0]["id"])
        call(manager, "offers", expected=403, window=8)
        call(admin, "admin/stall", dict(name="New window", canteen="小时代食堂", floor=1))
        new = call(admin, "admin")["stalls"][-1]
        assert new["canteen"] == "小时代食堂" and new["floor"] == 1
        call(admin, "admin/stall", dict(name="Bad floor", canteen="小时代食堂", floor=2), 400)
        call(admin, "admin/staff", dict(name="New manager", username="newmanager",
             password="12345", stall_id=new["id"], managed_canteen="小时代食堂"))
        new_manager = login("newmanager")
        assert any(window["id"] == new["id"] for window in call(new_manager, "managed-windows"))
        check("canteen/floor maintenance, manager assignment and canteen isolation")

        call(staff, "offer-action", dict(id=offer["id"], action="quantity", quantity=initial - current["remaining"] + 3))
        with closing(server.connect()) as db, db:
            db.execute("UPDATE offers SET quantity=quantity-remaining+1,remaining=1 WHERE id=?", (offer["id"],))
        def compete(client):
            body = dict(pickup_start=offer["pickup_from"], items=[dict(offer_id=offer["id"], quantity=1)])
            try:
                return call(client, "orders", body), 200
            except AssertionError as error:
                assert error.args[0][1] == 409
                return None, 409
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(compete, (student, second)))
        assert sorted(result[1] for result in results) == [200, 409]
        check("concurrent last-portion ordering cannot oversell")
        print(f"SUCCESS: {len(passed)} business groups passed; isolated database removed.")
    finally:
        service.shutdown()
        service.server_close()
        for suffix in ("", "-wal", "-shm"):
            Path(str(server.DB) + suffix).unlink(missing_ok=True)


if __name__ == "__main__":
    main()
