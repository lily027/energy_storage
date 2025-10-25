-- =============================================
-- 储能电站数据分析SQL脚本
-- 展示高级SQL技能：CTE、窗口函数、复杂JOIN等
-- =============================================

-- 1. 基础数据概览
SELECT
    COUNT(DISTINCT station_id) as total_stations,
    COUNT(*) as total_metrics_records,
    MIN(timestamp) as data_start_time,
    MAX(timestamp) as data_end_time,
    ROUND(COUNT(*) * 15.0 / 60, 2) as total_data_hours
FROM station_metrics;

-- 2. 各电站基础性能统计
SELECT
    si.station_id,
    si.station_name,
    si.rated_capacity_kwh,
    si.battery_type,
    ROUND(AVG(sm.soc_percent), 2) as avg_soc,
    ROUND(AVG(sm.soh_percent), 2) as avg_soh,
    ROUND(AVG(sm.efficiency), 4) as avg_efficiency,
    COUNT(sm.timestamp) as data_points
FROM station_info si
JOIN station_metrics sm ON si.station_id = sm.station_id
GROUP BY si.station_id, si.station_name, si.rated_capacity_kwh, si.battery_type
ORDER BY avg_efficiency DESC;

-- 3. 使用CTE分析每日充放电模式
WITH daily_energy AS (
    SELECT
        station_id,
        DATE(timestamp) as date,
        -- 放电能量 (正功率)
        SUM(CASE WHEN power_kw > 0 THEN power_kw * (15.0/60) ELSE 0 END) as discharge_kwh,
        -- 充电能量 (负功率)
        SUM(CASE WHEN power_kw < 0 THEN ABS(power_kw) * (15.0/60) ELSE 0 END) as charge_kwh,
        -- 净放电能量
        SUM(CASE WHEN power_kw > 0 THEN power_kw * (15.0/60) ELSE 0 END) -
        SUM(CASE WHEN power_kw < 0 THEN ABS(power_kw) * (15.0/60) ELSE 0 END) as net_energy_kwh
    FROM station_metrics
    GROUP BY station_id, DATE(timestamp)
)
SELECT
    de.station_id,
    si.station_name,
    de.date,
    de.discharge_kwh,
    de.charge_kwh,
    de.net_energy_kwh,
    -- 计算充放电效率
    CASE
        WHEN de.charge_kwh > 0 THEN ROUND(de.discharge_kwh / de.charge_kwh, 4)
        ELSE NULL
    END as round_trip_efficiency
FROM daily_energy de
JOIN station_info si ON de.station_id = si.station_id
ORDER BY de.station_id, de.date;

-- 4. 窗口函数分析 - 电池健康状态趋势
WITH soh_trend AS (
    SELECT
        station_id,
        timestamp,
        soh_percent,
        -- 计算移动平均
        AVG(soh_percent) OVER (
            PARTITION BY station_id
            ORDER BY timestamp
            ROWS BETWEEN 96 PRECEDING AND CURRENT ROW  -- 24小时移动平均 (96个15分钟点)
        ) as soh_24h_ma,
        -- 计算SOH变化率
        LAG(soh_percent) OVER (PARTITION BY station_id ORDER BY timestamp) as prev_soh,
        -- 按天分区排名
        ROW_NUMBER() OVER (PARTITION BY station_id, DATE(timestamp) ORDER BY timestamp) as daily_rank
    FROM station_metrics
)
SELECT
    st.station_id,
    si.station_name,
    st.timestamp,
    st.soh_percent,
    ROUND(st.soh_24h_ma, 2) as soh_24h_moving_avg,
    ROUND(st.soh_percent - st.prev_soh, 4) as soh_daily_change
FROM soh_trend st
JOIN station_info si ON st.station_id = si.station_id
WHERE st.daily_rank = 1  -- 每天取第一个记录
ORDER BY st.station_id, st.timestamp;

-- 5. 复杂业务分析 - 峰谷套利收益模拟
WITH electricity_price AS (
    SELECT
        timestamp,
        CASE
            WHEN strftime('%H:%M', timestamp) BETWEEN '08:00' AND '11:59' THEN 1.2  -- 峰时价格
            WHEN strftime('%H:%M', timestamp) BETWEEN '12:00' AND '17:59' THEN 0.8  -- 平时价格
            WHEN strftime('%H:%M', timestamp) BETWEEN '18:00' AND '21:59' THEN 1.5  -- 峰时价格
            ELSE 0.4  -- 谷时价格
        END as price_rmb_per_kwh
    FROM station_metrics
    GROUP BY timestamp
),
energy_flow AS (
    SELECT
        sm.station_id,
        sm.timestamp,
        ep.price_rmb_per_kwh,
        -- 放电收益 (正功率)
        CASE WHEN sm.power_kw > 0 THEN sm.power_kw * (15.0/60) * ep.price_rmb_per_kwh ELSE 0 END as discharge_revenue,
        -- 充电成本 (负功率)
        CASE WHEN sm.power_kw < 0 THEN ABS(sm.power_kw) * (15.0/60) * ep.price_rmb_per_kwh ELSE 0 END as charge_cost
    FROM station_metrics sm
    JOIN electricity_price ep ON sm.timestamp = ep.timestamp
)
SELECT
    ef.station_id,
    si.station_name,
    DATE(ef.timestamp) as date,
    ROUND(SUM(ef.discharge_revenue), 2) as daily_revenue,
    ROUND(SUM(ef.charge_cost), 2) as daily_cost,
    ROUND(SUM(ef.discharge_revenue - ef.charge_cost), 2) as daily_profit,
    ROUND(AVG(ef.price_rmb_per_kwh), 2) as avg_price
FROM energy_flow ef
JOIN station_info si ON ef.station_id = si.station_id
GROUP BY ef.station_id, si.station_name, DATE(ef.timestamp)
ORDER BY daily_profit DESC;

-- 6. 告警关联分析
SELECT
    a.station_id,
    si.station_name,
    a.alarm_code,
    a.alarm_level,
    a.timestamp as alarm_time,
    COUNT(*) as alarm_count,
    -- 获取告警前后的运行数据
    (SELECT soc_percent FROM station_metrics
     WHERE station_id = a.station_id AND timestamp <= a.timestamp
     ORDER BY timestamp DESC LIMIT 1) as soc_before_alarm,
    (SELECT temperature_c FROM station_metrics
     WHERE station_id = a.station_id AND timestamp <= a.timestamp
     ORDER BY timestamp DESC LIMIT 1) as temp_before_alarm
FROM alarm_data a
JOIN station_info si ON a.station_id = si.station_id
WHERE a.alarm_level IN ('CRITICAL', 'WARNING')
GROUP BY a.station_id, a.alarm_code, a.alarm_level
ORDER BY alarm_count DESC;

-- 7. 电池性能衰减分析
WITH station_performance AS (
    SELECT
        station_id,
        DATE(timestamp) as date,
        AVG(soh_percent) as daily_soh,
        AVG(efficiency) as daily_efficiency,
        AVG(c_rate) as daily_c_rate
    FROM station_metrics
    GROUP BY station_id, DATE(timestamp)
),
performance_trend AS (
    SELECT
        sp.*,
        -- 计算性能变化
        sp.daily_soh - FIRST_VALUE(sp.daily_soh) OVER (
            PARTITION BY sp.station_id ORDER BY sp.date
        ) as soh_decline,
        -- 计算滚动效率平均值
        AVG(sp.daily_efficiency) OVER (
            PARTITION BY sp.station_id ORDER BY sp.date
            ROWS BETWEEN 7 PRECEDING AND CURRENT ROW
        ) as efficiency_7d_ma
    FROM station_performance sp
)
SELECT
    pt.station_id,
    si.station_name,
    si.battery_type,
    pt.date,
    pt.daily_soh,
    pt.soh_decline,
    pt.daily_efficiency,
    pt.efficiency_7d_ma,
    -- 性能评分
    ROUND((pt.daily_soh/100) * pt.daily_efficiency * 100, 2) as performance_score
FROM performance_trend pt
JOIN station_info si ON pt.station_id = si.station_id
ORDER BY pt.station_id, pt.date;

-- 8. 创建视图以便后续分析
CREATE VIEW IF NOT EXISTS v_station_daily_summary AS
SELECT
    sm.station_id,
    si.station_name,
    si.battery_type,
    DATE(sm.timestamp) as date,
    COUNT(*) as records_count,
    ROUND(AVG(sm.soc_percent), 2) as avg_soc,
    ROUND(AVG(sm.soh_percent), 2) as avg_soh,
    ROUND(AVG(sm.efficiency), 4) as avg_efficiency,
    ROUND(MAX(sm.power_kw), 2) as max_power,
    ROUND(MIN(sm.power_kw), 2) as min_power,
    ROUND(AVG(sm.temperature_c), 2) as avg_temperature,
    SUM(sm.energy_throughput_kwh) as daily_energy_throughput
FROM station_metrics sm
JOIN station_info si ON sm.station_id = si.station_id
GROUP BY sm.station_id, si.station_name, si.battery_type, DATE(sm.timestamp);

-- 查询视图
SELECT * FROM v_station_daily_summary
ORDER BY station_id, date
LIMIT 20;