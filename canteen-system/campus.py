"""校园食堂窗口与课程演示菜单。"""

from database import columns as table_columns

MENUS = {
    "小食": [("香酥鸡米花", 900), ("黄金薯条", 700), ("盐酥鸡", 1200),
           ("炸鸡柳", 900), ("脆皮鸡排", 1200), ("烤肠", 400),
           ("章鱼小丸子", 1000), ("炸年糕", 600), ("香辣鸡翅", 1000),
           ("芝士薯球", 800), ("煎饼果子", 900), ("手抓饼", 700)],
    "茶饮": [("珍珠奶茶", 1000), ("茉莉奶绿", 1000), ("红豆奶茶", 1100),
           ("芋泥奶茶", 1300), ("烤奶", 1200), ("桂花乌龙奶茶", 1300),
           ("百香果绿茶", 1000), ("柠檬红茶", 800), ("鲜柠檬水", 600),
           ("草莓果茶", 1300), ("杨枝甘露", 1500), ("桃桃乌龙茶", 1200)],
    "甜品": [("红豆双皮奶", 1000), ("芒果布丁", 900), ("烧仙草", 1000),
           ("红豆西米露", 800), ("原味蛋挞", 400), ("巧克力华夫饼", 1200)],
    "面点": [("红烧牛肉面", 1500), ("鲜肉馄饨", 1200), ("葱油拌面", 800),
           ("香菇鸡汤面", 1300), ("白菜猪肉水饺", 1200), ("鲜肉小笼包", 800)],
    "饭菜": [("照烧鸡腿饭", 1350), ("番茄炒蛋盖饭", 1050), ("宫保鸡丁盖饭", 1300),
           ("鱼香肉丝盖饭", 1200), ("麻婆豆腐盖饭", 1000), ("紫菜蛋花汤", 250)],
}


def configure_campus(db, create_user, day, seed):
    columns = table_columns(db, "stalls")
    for column, definition in (("canteen", "TEXT NOT NULL DEFAULT ''"),
                               ("floor", "INTEGER NOT NULL DEFAULT 1")):
        if column not in columns:
            db.execute(f"ALTER TABLE stalls ADD COLUMN {column} {definition}")
    for canteen in ("一食堂", "二食堂", "小时代食堂"):
        db.execute("UPDATE stalls SET canteen=? WHERE name=? AND canteen=''", (canteen, canteen))
    for canteen in ("一食堂", "二食堂", "小时代食堂"):
        legacy = db.execute("SELECT id FROM stalls WHERE name=?", (canteen,)).fetchone()
        if legacy:
            db.execute("UPDATE stalls SET active=0,name=? WHERE id=?", (canteen + " · 历史综合窗口", legacy[0]))
            db.execute("UPDATE offers SET active=0 WHERE stall_id=?", (legacy[0],))
    windows = [
        ("一食堂", 1, "家常饭菜", "饭菜"), ("一食堂", 1, "面点水饺", "面点"),
        ("一食堂", 2, "风味小食", "小食"), ("一食堂", 2, "茶饮甜品", "茶饮"),
        ("二食堂", 1, "现炒盖饭", "饭菜"), ("二食堂", 1, "汤面馄饨", "面点"),
        ("二食堂", 2, "炸物烤肠", "小食"), ("二食堂", 2, "奶茶果茶", "茶饮"),
        ("小时代食堂", 1, "人气小食", "小食"), ("小时代食堂", 1, "现制茶饮", "茶饮"),
        ("小时代食堂", 1, "甜品烘焙", "甜品"), ("小时代食堂", 1, "主食厨房", "饭菜"),
    ]
    for index, (canteen, floor, label, category) in enumerate(windows, 1):
        name = f"{canteen} · {floor}楼 · {label}"
        db.execute("INSERT OR IGNORE INTO stalls(name,canteen,floor) VALUES(?,?,?)", (name, canteen, floor))
        stall = db.execute("SELECT id FROM stalls WHERE name=?", (name,)).fetchone()[0]
        username = f"window{index:02d}"
        if not db.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
            create_user(db, username, label + "工作人员", "staff", "12345", stall)
        db.execute("INSERT OR IGNORE INTO stall_profiles VALUES(?,?,?,?)",
                   (stall, f"{canteen}{floor}楼 · {label}窗口", "以当日供应时段为准", "到本窗口出示订单取餐码"))
        if seed:
            for dish, price in MENUS[category]:
                db.execute("""INSERT OR IGNORE INTO offers
                    (stall_id,name,price,quantity,remaining,cutoff,pickup_from,pickup_to)
                    VALUES(?,?,?,?,?,?,?,?)""",
                    (stall, dish, price, 50, 50, day + "T10:30", day + "T11:30", day + "T13:00"))
            breakfast = {"饭菜": [("鲜肉小笼包",800),("香菇青菜包",250)], "面点": MENUS["面点"][1:],
                         "小食": [("煎饼果子",900),("手抓饼",700),("烤肠",400)],
                         "茶饮": MENUS["茶饮"][:4], "甜品": [("原味蛋挞",400),("红豆双皮奶",1000)]}[category]
            for menu, cutoff, start, end in [(breakfast,"06:30","07:00","09:00"),(MENUS[category],"16:30","17:00","19:00")]:
                for dish, price in menu:
                    db.execute("""INSERT OR IGNORE INTO offers
                        (stall_id,name,price,quantity,remaining,cutoff,pickup_from,pickup_to)
                        VALUES(?,?,?,?,?,?,?,?)""", (stall,dish,price,50,50,day+"T"+cutoff,day+"T"+start,day+"T"+end))


def customization(name):
    """Category-level applicability; explicit catalog names override name inference."""
    if any(name == dish for dish,_ in MENUS["茶饮"]): return "drink"
    if any(name == dish for dish,_ in MENUS["甜品"]) or any(word in name for word in ("布丁","蛋挞","双皮奶","烧仙草","西米露","华夫饼","包","小笼")): return "none"
    return "savory"
