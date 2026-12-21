import os
import sys
from pathlib import Path
import streamlit as st
from funnel import funnel

web = sys.platform == "emscripten" or globals().get("USE_SNAPSHOT", False)
if web:
    from snapshot import read_snapshot
else:
    from analysis_lab import run

st.set_page_config(page_title="外卖新客复购分析", layout="wide")
source = os.getenv("FOOD_DB", "")


@st.cache_data(show_spinner="正在核对订单、会话和实验分组…")
def report(path, modified):
    if web:
        return read_snapshot()
    return run(path)


st.title("新客吃完第一单，还会回来吗？")
st.caption(("原项目模拟数据" if source or web else "独立模拟数据 · 演示模式") +
           "　｜　截至 2026 年 6 月 30 日 00:00　｜　金额单位为印度卢比")
data_file = Path(__file__).with_name("summary.json") if web else Path(source) if source else None
r = report(source, data_file.stat().st_mtime_ns if data_file else 0)
k = r["kpi"]
for col, label, val in zip(st.columns(4),
        ["30 天复购率", "复购人数 / 满 30 天新客", "取消率", "已送达订单均价"],
        [f"{k.rate:.2%}", f"{int(k.x):,} / {int(k.n):,}", f"{k.cancel:.2%}", f"₹{k.aov:,.1f}"]):
    col.metric(label, val)
ret, fun, ab, checks = st.tabs(["复购与留存", "转化漏斗", "发券实验", "数据清洗"])
with ret:
    st.subheader("北极星指标 · 首单后 30 天复购率")
    st.write("新客是否愿意再次购买，能反映首次体验和持续需求。只计算首笔已送达订单后有完整 30 天观察期的用户。")
    st.dataframe(r["segment"], hide_index=True, width="stretch")
    st.caption("首单准时与迟到组的差距是相关性。城市、时段和用户来源都可能影响复购。")
    st.subheader("首单月分群留存率（%）")
    st.dataframe(r["cohorts"], width="stretch")
    st.caption("M0 为首单月，M1 为下一个自然月。留存要求当月有已送达订单，未观察完的月份留空。")
    st.subheader("30 天复购能预示后续购买吗？")
    st.dataframe(r["validation"], hide_index=True, width="stretch")
    st.caption("仅比较已观察满 60 天的新客。两组后续购买率的差距可用于初筛指标，仍需在真实数据中跨月份、渠道验证。")
with fun:
    platform = st.radio("平台", ["全部", "Android", "iOS"], horizontal=True)
    strict = st.checkbox("排除时间逆序会话")
    table = funnel(r["sessions"], platform, strict)
    st.bar_chart(table, x="步骤", y="会话数", sort=False, color="#147D73", height=260)
    st.dataframe(table, hide_index=True, width="stretch")
    if table["环节流失率 (%)"].notna().any():
        i = table["环节流失率 (%)"].idxmax()
        st.info(f"流失率最高的环节为 {table.步骤[i-1]} → {table.步骤[i]}，流失 {int(table.流失会话[i]):,} 次会话。")
    st.caption("按会话内连续步骤编号统计。演示模式只含首次访问。离开本次会话的用户仍可能在之后返回。")
with ab:
    st.subheader("首单后发券能提高 14 天复购率吗？")
    exp = r["ab"]
    g = exp["groups"].rename(columns={"n":"人数","x":"复购人数","rate":"14 天复购率","cost":"人均券成本"})
    st.dataframe(g, width="stretch", column_config={"14 天复购率":st.column_config.NumberColumn(format="percent")})
    st.write(f"50∶50 分流检验 p = {exp['srm']:.4f}")
    if exp["srm"] < .01:
        st.error("样本比例异常，请先查明原因，暂停解读实验结果。")
    else:
        st.metric("实验组 − 对照组", f"{100*exp['diff']:+.2f} 个百分点")
        st.write(f"95% 置信区间 [{100*exp['low']:.2f}, {100*exp['high']:.2f}] 个百分点，双侧 p = {exp['p']:.3g}")
    st.caption("14 天是短期实验指标。评估长期收益还需跟踪 30 天复购率、券成本与每位用户贡献利润。")
    if source or web:
        st.warning("原项目的实验结果独立模拟，不能将它与订单表拼接来推断 30 天发券效果。")
with checks:
    st.subheader("订单清洗记录")
    st.dataframe(r["audit"], hide_index=True, width="stretch")
    s = r["sessions"]
    st.write(f"结构异常会话 {s.loc[s.ok.ne(1),'n'].sum():,} 次，已排除。结构正常但时间逆序的会话有 {s.loc[s.ok.eq(1) & s.reversed.eq(1),'n'].sum():,} 次。")
    st.caption("订单先去重，再按首个异常原因归类。取消订单只计入取消率分母和分子，不计入复购。可在漏斗页比较排除逆序会话前后的结果。")
    st.download_button("下载清洗记录", r["audit"].to_csv(index=False).encode("utf-8-sig"), "audit.csv")
