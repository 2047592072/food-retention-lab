"""独立教学数据。每行实验结果都能从本示例订单还原。"""
import random
import sqlite3
from datetime import datetime, timedelta

END = datetime(2026, 6, 30)
STEPS = ["app_open", "search", "restaurant_view", "add_to_cart", "checkout_start", "payment_success"]


def generate():
    rng = random.Random(121)
    db = sqlite3.connect(":memory:")
    db.executescript("""
    CREATE TABLE orders(order_id, user_id, order_ts, status, gmv, is_late);
    CREATE TABLE app_events(session_id, user_id, event_ts, step_no, platform, event_name);
    CREATE TABLE ab_test_assignments(user_id, variant, repeat_within_14d, coupon_cost);
    """)
    orders, events, experiment = [], [], []
    session = 0
    for uid in range(1, 20001):
        start = datetime(2026, 1, 1, 12) + timedelta(days=rng.randrange(180))
        platform = rng.choice(["Android", "iOS"])
        session += 1
        depth = 1
        for rate in [.90, .88, .82, .66, .65 if platform == "Android" else .84]:
            if rng.random() >= rate:
                break
            depth += 1
        for k in range(depth):
            events.append((session, uid, str(start + timedelta(minutes=k)), k+1, platform, STEPS[k]))
        if depth < 6:
            continue
        first = start + timedelta(minutes=5)
        late = int(rng.random() < .23)
        cancelled = rng.random() < .04
        orders.append((len(orders)+1, uid, str(first), "cancelled" if cancelled else "delivered",
                       rng.randint(150, 650), late))
        if cancelled:
            continue
        group = rng.choice(["control", "treatment"])
        p = .23 - .10 * late + .045 * (group == "treatment")
        x = rng.random()
        gap = rng.randint(1, 14) if x < p else rng.randint(15, 75) if x < p+.25 else 999
        if first + timedelta(days=14) <= END:
            experiment.append((uid, group, int(gap <= 14), 75 * int(group == "treatment" and gap <= 7)))
        if first + timedelta(days=gap) <= END:
            orders.append((len(orders)+1, uid, str(first+timedelta(days=gap)), "delivered",
                           rng.randint(150, 650), int(rng.random() < .20)))
            third = first + timedelta(days=gap+rng.randint(10, 45))
            if third <= END and rng.random() < .60:
                orders.append((len(orders)+1, uid, str(third), "delivered",
                               rng.randint(150, 650), int(rng.random() < .20)))
    # 有意放入重复行、坏时间、空用户、负金额和冲突主键。
    orders.extend(orders[:8] + [(90001, 1, "bad", "delivered", 50, 0),
                  (90002, None, str(END), "delivered", 20, 0),
                  (90003, 2, str(END), "delivered", -1, 0),
                  (90004, 3, str(END), "delivered", 35, 0),
                  (90004, 3, str(END), "delivered", 40, 0)])
    db.executemany("INSERT INTO orders VALUES(?,?,?,?,?,?)", orders)
    db.executemany("INSERT INTO app_events VALUES(?,?,?,?,?,?)", events)
    db.executemany("INSERT INTO ab_test_assignments VALUES(?,?,?,?)", experiment)
    return db
