"""主分析可直接用 python analysis_lab.py 运行。"""
import math
import os
import sqlite3
from pathlib import Path
import pandas as pd
import demo

ROOT = Path(__file__).resolve().parent


def experiment(db):
    rows = pd.read_sql_query("""
        SELECT user_id,variant,repeat_within_14d AS y,coupon_cost AS cost
        FROM ab_test_assignments""", db)
    if (rows.isna().any().any() or rows.user_id.duplicated().any()
            or set(rows.variant) != {"control", "treatment"} or not rows.y.isin([0, 1]).all()
            or (rows.cost < 0).any()):
        raise ValueError("请检查实验分组、唯一用户、复购标签和券成本")
    groups = rows.groupby("variant").agg(n=("y", "size"), x=("y", "sum"),
                                          rate=("y", "mean"), cost=("cost", "mean"))
    a, b = groups.loc["control"], groups.loc["treatment"]
    if min(a.x, b.x, a.n-a.x, b.n-b.x) < 10:
        raise ValueError("成功或失败样本太少，无法使用正态近似")
    pooled = (a.x+b.x)/(a.n+b.n)
    diff = b.rate-a.rate
    se0 = math.sqrt(pooled*(1-pooled)*(1/a.n+1/b.n))
    se = math.sqrt(a.rate*(1-a.rate)/a.n + b.rate*(1-b.rate)/b.n)
    return dict(groups=groups, diff=diff, low=diff-1.96*se, high=diff+1.96*se,
                p=math.erfc(abs(diff/se0)/math.sqrt(2)),
                srm=math.erfc(abs(a.n-b.n)/math.sqrt(2*(a.n+b.n))))


def analyze(db):
    db.executescript((ROOT / "metrics.sql").read_text(encoding="utf8"))
    def read(query):
        return pd.read_sql_query(query, db)

    audit = read("""SELECT '完全重复' AS 原因,
         (SELECT count(*) FROM orders)-count(*) AS 行数 FROM checked
         UNION ALL SELECT reason,count(*) FROM checked GROUP BY reason""")
    kpi = read("""SELECT count(*) AS n, sum(repeat30) AS x, avg(repeat30) AS rate,
        (SELECT avg(status='cancelled') FROM valid) AS cancel,
        (SELECT avg(gmv) FROM delivered) AS aov FROM mature""").iloc[0]
    if not kpi.n:
        raise ValueError("没有观察满 30 天的首单用户")
    segment = read("""SELECT CASE is_late WHEN 1 THEN '首单迟到' WHEN 0 THEN '首单准时'
        ELSE '未知' END AS 首单体验,count(*) AS 新客数, sum(repeat30) AS 复购人数,
        round(100*avg(repeat30),2) AS [30天复购率 (%)] FROM mature GROUP BY 1""")
    # 只展示完全结束的自然月。零留存和未满观察期分别显示 0 与空值。
    cohorts = read("""WITH RECURSIVE periods(k) AS (
        SELECT 0 UNION ALL SELECT k+1 FROM periods WHERE k<4
        ), active AS (
        SELECT DISTINCT user_id,strftime('%Y-%m',order_ts) AS month FROM delivered
        )
        SELECT cohort AS 首单月,'M'||k AS 月龄,count(*) AS 人数,
               round(100.0*count(a.user_id)/count(*),2) AS pct
        FROM firsts f CROSS JOIN periods
        LEFT JOIN active a ON f.user_id=a.user_id
          AND a.month=strftime('%Y-%m',cohort||'-01','+'||k||' months')
        WHERE date(cohort||'-01','+'||(k+1)||' months')<='2026-06-30'
        GROUP BY cohort,k""").pivot(index=["首单月","人数"], columns="月龄", values="pct")
    validation = read("""WITH followup AS (
        SELECT m.repeat30, EXISTS(
          SELECT 1 FROM delivered d WHERE d.user_id=m.user_id
          AND d.t>m.t+30 AND d.t<=m.t+60
        ) AS active60 FROM mature m WHERE m.t+60<=julianday('2026-06-30')
        )
        SELECT CASE repeat30 WHEN 1 THEN '30 天内复购' ELSE '30 天内未复购' END AS 首月表现,
               count(*) AS 用户数, sum(active60) AS 后续购买人数,
               round(100*avg(active60),2) AS [第 31–60 天购买率 (%)]
        FROM followup GROUP BY repeat30 ORDER BY repeat30 DESC""")
    sessions = read("SELECT os,depth,reversed,ok,count(*) AS n FROM sessions GROUP BY 1,2,3,4")
    return dict(kpi=kpi, audit=audit, segment=segment, cohorts=cohorts,
                validation=validation, sessions=sessions, ab=experiment(db))


def funnel(sessions, platform="全部", strict=False):
    s = sessions[sessions.ok.eq(1)]
    if strict:
        s = s[s.reversed.eq(0)]
    if platform != "全部":
        s = s[s.os.eq(platform)]
    frame = pd.DataFrame({"步骤": ["打开", "搜索", "浏览商家", "加购", "结算", "支付"],
                          "会话数": [s.loc[s.depth.ge(k), "n"].sum() for k in range(1, 7)]})
    prev = frame.会话数.shift()
    frame["流失会话"] = prev - frame.会话数
    frame["环节转化率 (%)"] = (100*frame.会话数/prev).round(2)
    frame["环节流失率 (%)"] = (100*frame.流失会话/prev).round(2)
    return frame


def run(path=""):
    db = sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro", uri=True) if path else demo.generate()
    try:
        return analyze(db)
    finally:
        db.close()


if __name__ == "__main__":
    result = run(os.getenv("FOOD_DB", ""))
    for key, value in result.items():
        if key != "sessions":
            print(key, value, sep="\n")
    print(funnel(result["sessions"]))
