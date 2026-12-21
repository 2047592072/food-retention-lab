# 外卖新客复购分析 · Food Retention Lab

**[打开在线 Streamlit 交互看板 ↗](https://food-retention-lab-2047592072.streamlit.app/)**

看板托管于 Streamlit Community Cloud，无需登录或安装软件。如应用处于休眠状态，请点击页面上的唤醒按钮。进入「转化漏斗」后，可切换 Android 和 iOS，对比结算到支付的转化率。

**新客下完第一单，为什么没有再回来？** 本项目以外卖平台的新客留存为目标，用 SQLite、Python 和 Streamlit 把数据清洗、北极星指标选择、漏斗诊断与发券实验串起来。

推荐阅读 [Vaibhav Divakar 的 food-delivery-product-analytics](https://github.com/vaibhavdivakar775/food-delivery-product-analytics)。本仓库为独立编写的中文配套练习，增加了清洗记录、观察窗口校验、漏斗时间逆序检查及自动化测试。两套数据均为模拟数据。网页版只加载复算后的汇总表，不包含上游原始明细或数据库。

## 先看业务结论

在线看板和下表使用同一份[原项目固定版本](https://github.com/vaibhavdivakar775/food-delivery-product-analytics/tree/a14df42a743fc48f4881c7c8161dfb25dbf9035c)的复算结果。本地默认启动使用本仓库独立生成的数据，数值会不同。

| 业务问题 | 结果 | 建议 |
| --- | --- | --- |
| 新客会回来吗 | 满 30 天的 31,727 名新客中，9,503 人复购，比例为 29.95% | 联合观察新客规模，避免只留下高意愿用户导致比例虚高 |
| 首单体验与复购有关吗 | 首单准时组复购率 32.64%，迟到组 20.47% | 分城市、时段和渠道检验差异，再用分区实验评估改善配送的效果 |
| 哪个环节流失最多 | 加购到结算流失 72,512 次会话，流失率 40.37% | 优先检查配送费展示、起送门槛和优惠规则 |
| 哪个平台需要排查 | 结算到支付在 Android 为 62.02%，iOS 为 81.01% | 按支付方式、错误码和版本进一步拆分，避免仅凭差距断言原因 |
| 发券值得推广吗 | 14 天复购率从 18.99% 升至 22.28%，差值 +3.29 个百分点，95% 置信区间为 +2.15 至 +4.43 个百分点 | 先检查补贴后的增量利润与 30 天复购，再决定是否扩大投放 |

## 为什么选择 30 天复购率

当前要解决的是首单后的持续使用。订单总量容易被拉新或少量高频用户带动，GMV 也随价格变化。新客 30 天复购率直接衡量有多少人再次获得服务，适合作为该阶段的北极星指标。平台整体还应关注新客规模、履约质量与利润。

- **分母**取首笔已送达订单距截止时点至少 30 天的去重用户。固定截止时点为 2026-06-30 00:00，使用订单时间字段。
- **分子**取分母中在首单之后、含第 30 天边界再次下单且订单已送达的人数。取消单不参与复购计算。
- **验证**只看观察满 60 天的新客，比较第 31–60 天有购买的比例。原项目早期复购组为 50.94%，早期未复购组为 1.09%。模拟器设定会放大这种相关性，实际使用前要跨渠道、跨月份验证，并核对长期贡献利润。
- **过程与护栏**跟踪加购到结算、结算到支付和首单准时表现，同时检查取消率、已送达订单均价和人均券成本。自然月 M1 留存与滚动 30 天复购使用不同的时间窗口。

## 网页版如何更新

Streamlit Community Cloud 从 `main` 分支的 [streamlit_app.py](streamlit_app.py) 启动 [app.py](app.py)。服务器读取 [summary.json](summary.json) 并处理筛选，访客无需下载 Python 运行环境。

如需刷新数据，按照下文生成参考数据库后执行 `python snapshot.py upstream/data/delivery.db`，使用 `python -m streamlit run streamlit_app.py` 预览。检查汇总结果后提交更新的 `summary.json` 并推送到 `main`。数据库本身无需上传。

## 如何在本机运行

建议使用 Python 3.12。在仓库目录运行以下 PowerShell 命令即可启动独立示例，无需下载数据或配置密钥。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

如需复算上表，先在同一目录生成参考库。脚本来自上游，建议先阅读[数据生成逻辑](https://github.com/vaibhavdivakar775/food-delivery-product-analytics/blob/a14df42a743fc48f4881c7c8161dfb25dbf9035c/src/generate_data.py)。生成器会重建 upstream/data 里的模拟数据库。

```powershell
git clone https://github.com/vaibhavdivakar775/food-delivery-product-analytics.git upstream
git -C upstream checkout a14df42a743fc48f4881c7c8161dfb25dbf9035c
.\.venv\Scripts\python.exe -X utf8 upstream/src/generate_data.py
$env:FOOD_DB = (Resolve-Path upstream/data/delivery.db).Path
.\.venv\Scripts\python.exe -m streamlit run app.py
```

清空环境变量 `$env:FOOD_DB = ""` 并重启即可回到演示模式。运行 `.\.venv\Scripts\python.exe -m unittest -v` 检查清洗、窗口边界、实验与看板交互。

## 复现时容易踩的坑

1. **清洗。** [metrics.sql](metrics.sql) 使用临时表，先删除完全相同的订单行，再隔离主键冲突、缺失标识、无效时间、异常金额和非法状态。原项目有 307 笔订单晚于本分析截止时点。取消单保留在取消率中。独立示例刻意注入 13 行重复或异常数据。
2. **漏斗。** 一次会话可以对应多个行为，流失会话数不能直接当成流失用户数。模拟器中有 180,984 次会话的事件时间与步骤编号顺序冲突。默认依照连续步骤编号复算，排除逆序会话后加购到结算流失率会变为 69.01%。长路径更容易被排除，排除后的值仅供敏感性分析。实际埋点应先核对时间戳、事件顺序和重复事件。
3. **分群。** 同一首单月份为一组，M0 是首单月，M1 是下一个自然月。每月按购买用户去重，未结束的月份留空。首单后暂未复购的用户仍可能回来。
4. **A/B 实验。** 以用户为随机化单位，预期 1∶1 分流。先查重复分组和样本比例异常，再做双侧两比例 z 检验与非合并标准误的 95% 区间估计。原项目的 14 天实验标签由模拟器独立生成，无法从订单表推断发券对 30 天复购的因果效果。独立示例的实验标签与订单采用同一套生成逻辑。

## 代码导航

| 模块 | 本仓库 | 上游参考 |
| --- | --- | --- |
| 生成与清洗 | [模拟器](demo.py) · [清洗与指标 SQL](metrics.sql) | [原始数据结构](https://github.com/vaibhavdivakar775/food-delivery-product-analytics/tree/main/data/samples) |
| 指标和留存 | [分析逻辑](analysis_lab.py) | [指标定义](https://github.com/vaibhavdivakar775/food-delivery-product-analytics/blob/main/sql/01_metrics.sql) · [留存矩阵](https://github.com/vaibhavdivakar775/food-delivery-product-analytics/blob/main/sql/02_cohort_retention.sql) |
| 流失与实验 | [统计与漏斗](analysis_lab.py) | [转化漏斗](https://github.com/vaibhavdivakar775/food-delivery-product-analytics/blob/main/sql/03_funnel.sql) · [实验分析](https://github.com/vaibhavdivakar775/food-delivery-product-analytics/blob/main/sql/06_ab_test.sql) |
| 展示与测试 | [中文看板](app.py) · [测试用例](test_lab.py) | [原版 Streamlit](https://github.com/vaibhavdivakar775/food-delivery-product-analytics/blob/main/dashboard/app.py) · [业务总结](https://github.com/vaibhavdivakar775/food-delivery-product-analytics/blob/main/reports/EXECUTIVE_SUMMARY.md) |
