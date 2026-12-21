-- 只创建临时表，原始库可只读打开。先去重，再隔离主键冲突的全部版本。
CREATE TEMP TABLE checked AS
WITH dedup AS (SELECT DISTINCT * FROM orders),
tagged AS (SELECT *, count(*) OVER (PARTITION BY order_id) AS copies FROM dedup)
SELECT *, CASE
  WHEN order_id IS NULL OR user_id IS NULL OR trim(user_id)='' OR trim(order_id)='' THEN '缺失标识'
  WHEN copies>1 THEN '订单号冲突'
  WHEN julianday(order_ts) IS NULL THEN '无效时间'
  WHEN julianday(order_ts)>julianday('2026-06-30') THEN '超过截止时间'
  WHEN typeof(gmv) NOT IN ('real','integer') OR gmv<0 THEN '金额异常'
  WHEN status IS NULL OR status NOT IN ('delivered','cancelled') THEN '状态异常'
  ELSE '通过' END AS reason
FROM tagged;

CREATE TEMP TABLE valid AS SELECT * FROM checked WHERE reason='通过';
CREATE TEMP TABLE delivered AS
SELECT *, julianday(order_ts) AS t FROM valid WHERE status='delivered';
CREATE INDEX temp.by_user ON delivered(user_id,t);

-- 保留首单同一时刻的唯一代表行。相同时间的其他订单不算复购。
CREATE TEMP TABLE firsts AS
WITH ranked AS (
 SELECT *, row_number() OVER(PARTITION BY user_id ORDER BY t,order_id) AS rn FROM delivered
)
SELECT user_id, t, is_late, strftime('%Y-%m', order_ts) AS cohort
FROM ranked WHERE rn=1;

CREATE TEMP TABLE mature AS
SELECT f.*, EXISTS(
 SELECT 1 FROM delivered d WHERE d.user_id=f.user_id AND d.t>f.t AND d.t<=f.t+30
) AS repeat30
FROM firsts f WHERE f.t+30<=julianday('2026-06-30');

-- 检查会话是否满足原模拟器的连续编号假设。把时间逆序单独标记。
CREATE TEMP TABLE sessions AS
WITH ordered AS (
 SELECT session_id,user_id,platform,step_no,julianday(event_ts) AS t,
        lag(julianday(event_ts)) OVER(PARTITION BY session_id ORDER BY step_no) AS prev
 FROM app_events
)
SELECT session_id,min(platform) AS os,max(step_no) AS depth,
       max(CASE WHEN t<prev THEN 1 ELSE 0 END) AS reversed,
       (session_id IS NOT NULL AND count(DISTINCT user_id)=1 AND count(user_id)=count(*)
        AND count(DISTINCT platform)=1 AND count(platform)=count(*) AND count(t)=count(*)
        AND min(step_no)=1 AND max(step_no)<=6 AND count(*)=max(step_no)
        AND count(DISTINCT step_no)=count(*)) AS ok
FROM ordered GROUP BY session_id;
