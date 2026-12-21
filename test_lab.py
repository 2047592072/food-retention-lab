import unittest
import sqlite3
import pandas as pd
from streamlit.testing.v1 import AppTest
from analysis_lab import ROOT, run, funnel, experiment
from demo import generate


class LabTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = run()

    def test_audit(self):
        audit = self.result["audit"].set_index("原因")["行数"]
        self.assertEqual(audit["完全重复"], 8)
        self.assertEqual(audit["订单号冲突"], 2)
        self.assertEqual(audit.sum()-audit["通过"], 13)

    def test_boundaries(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.executescript("""
        CREATE TABLE orders(order_id,user_id,order_ts,status,gmv,is_late);
        CREATE TABLE app_events(session_id,user_id,event_ts,step_no,platform);
        INSERT INTO orders VALUES
        (1,1,'2026-05-31','delivered',10,0),
        (2,1,'2026-06-30','delivered',10,0),
        (3,2,'2026-05-31 00:00:01','delivered',10,0),
        (4,3,'2026-04-01','delivered',10,0),
        (5,3,'2026-04-02','cancelled',10,0),
        (6,3,'2026-05-01 00:00:01','delivered',10,0);
        INSERT INTO app_events VALUES
        (1,1,'2026-05-01',1,'iOS'),(1,1,'2026-04-30',2,'iOS'),
        (2,2,'2026-05-01',1,'Android'),(2,2,'2026-05-03',3,'Android');
        """)
        db.executescript((ROOT / "metrics.sql").read_text(encoding="utf8"))
        self.assertEqual(db.execute("SELECT user_id,repeat30 FROM mature ORDER BY 1").fetchall(),
                         [(1,1),(3,0)])
        self.assertEqual(db.execute("SELECT ok,reversed FROM sessions ORDER BY session_id").fetchall(),
                         [(1,1),(0,0)])

    def test_funnel(self):
        s = self.result["sessions"]
        total = funnel(s).会话数
        self.assertEqual(total[0], 20000)
        self.assertTrue(total.is_monotonic_decreasing)
        self.assertTrue((total == funnel(s,"Android").会话数 + funnel(s,"iOS").会话数).all())

    def test_cohorts(self):
        c = self.result["cohorts"]
        self.assertTrue(c.M0.eq(100).all())
        self.assertTrue(pd.isna(c.M1.iloc[-1]))
        self.assertNotIn("2026-06", c.index.get_level_values(0))

    def test_duplicate_assignment(self):
        db = generate()
        self.addCleanup(db.close)
        db.execute("INSERT INTO ab_test_assignments SELECT * FROM ab_test_assignments LIMIT 1")
        with self.assertRaises(ValueError):
            experiment(db)

    def test_ab_interval(self):
        e = self.result["ab"]
        self.assertGreater(e["srm"], .01)
        self.assertLess(e["low"], e["diff"])
        self.assertGreater(e["high"], e["diff"])
        self.assertAlmostEqual(e["diff"], 708/2858 - 566/2772)

    def test_dashboard(self):
        a = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        self.assertFalse(a.exception)
        a.radio[0].set_value("Android")
        a.checkbox[0].check().run()
        self.assertFalse(a.exception)
        self.assertEqual(len(a.tabs), 4)
        self.assertIn("流失", a.info[0].value)

    def test_cloud_snapshot(self):
        from snapshot import read_snapshot
        data = read_snapshot()
        a = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=60).run()
        self.assertFalse(a.exception)
        self.assertEqual(a.metric[0].value, f"{data['kpi'].rate:.2%}")
        self.assertEqual(len(a.tabs), 4)
        a.radio[0].set_value("Android").run()
        self.assertFalse(a.exception)
        self.assertIn("55,278", a.info[0].value)
        a.checkbox[0].check().run()
        self.assertFalse(a.exception)
        self.assertIn("18,191", a.info[0].value)


if __name__ == "__main__":
    unittest.main()
