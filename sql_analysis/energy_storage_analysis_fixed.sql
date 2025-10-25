-- 储能电站数据分析SQL脚本 - 修复版本
-- 移除了SQLite不支持的窗口函数和复杂特性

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

-- 3. 使用CTE分析每日充放电模式 (简化版本)
WITH daily_energy AS (
    SELECT
        station_id,
        DATE(timestamp) as date,
        -- 放电能量 (正功率)
        SUM(CASE WHEN power_kw > 0 THEN power_kw * (15.0/60) ELSE 0 END) as discharge_kwh,
        -- 充电能量 (负功率)
        SUM(CASE WHEN power_kw < 0 THEN ABS(power_kw) * (15.0/60) ELSE 0 END) as charge_kwh
    FROM station_metrics
    GROUP BY station_id, DATE(timestamp)
)
SELECT
    de.station_id,
    si.station_name,
    de.date,
    de.discharge_kwh,
    de.charge_kwh,
    de.discharge_kwh - de.charge_kwh as net_energy_kwh
FROM daily_energy de
JOIN station_info si ON de.station_id = si.station_id
ORDER BY de.station_id, de.date;

-- 4. 简化的SOH趋势分析 (不使用窗口函数)
SELECT
    sm.station_id,
    si.station_name,
    DATE(sm.timestamp) as date,
    AVG(sm.soh_percent) as daily_avg_soh
FROM station_metrics sm
JOIN station_info si ON sm.station_id = si.station_id
GROUP BY sm.station_id, si.station_name, DATE(sm.timestamp)
ORDER BY sm.station_id, date;

-- 5. 简化的峰谷套利分析 (不使用复杂CTE)
SELECT
    sm.station_id,
    si.station_name,
    DATE(sm.timestamp) as date,
    -- 放电收益估算
    SUM(CASE WHEN sm.power_kw > 0 THEN sm.power_kw * (15.0/60) * 1.0 ELSE 0 END) as estimated_revenue,
    -- 充电成本估算
    SUM(CASE WHEN sm.power_kw < 0 THEN ABS(sm.power_kw) * (15.0/60) * 0.4 ELSE 0 END) as estimated_cost
FROM station_metrics sm
JOIN station_info si ON sm.station_id = si.station_id
GROUP BY sm.station_id, si.station_name, DATE(sm.timestamp)
ORDER BY (estimated_revenue - estimated_cost) DESC;

-- 6. 告警关联分析
SELECT
    a.station_id,
    si.station_name,
    a.alarm_code,
    a.alarm_level,
    COUNT(*) as alarm_count
FROM alarm_data a
JOIN station_info si ON a.station_id = si.station_id
WHERE a.alarm_level IN ('CRITICAL', 'WARNING')
GROUP BY a.station_id, a.alarm_code, a.alarm_level
ORDER BY alarm_count DESC;

-- 7. 电池性能衰减分析 (简化版本)
SELECT
    station_id,
    DATE(timestamp) as date,
    AVG(soh_percent) as daily_soh,
    AVG(efficiency) as daily_efficiency,
    AVG(c_rate) as daily_c_rate,
    -- 性能评分
    ROUND((AVG(soh_percent)/100) * AVG(efficiency) * 100, 2) as performance_score
FROM station_metrics
GROUP BY station_id, DATE(timestamp)
ORDER BY station_id, date;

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

-- 9. 查询视图
SELECT * FROM v_station_daily_summary
ORDER BY station_id, date
LIMIT 20;

-- 10. 新增：电池类型对比分析
SELECT
    si.battery_type,
    COUNT(DISTINCT si.station_id) as station_count,
    ROUND(AVG(sm.soh_percent), 2) as avg_soh,
    ROUND(AVG(sm.efficiency), 4) as avg_efficiency,
    ROUND(AVG(sm.temperature_c), 2) as avg_temperature
FROM station_info si
JOIN station_metrics sm ON si.station_id = sm.station_id
GROUP BY si.battery_type
ORDER BY avg_efficiency DESC;

-- 11. 新增：SOC分布分析
SELECT
    CASE
        WHEN soc_percent < 20 THEN '0-20%'
        WHEN soc_percent < 40 THEN '20-40%'
        WHEN soc_percent < 60 THEN '40-60%'
        WHEN soc_percent < 80 THEN '60-80%'
        ELSE '80-100%'
    END as soc_range,
    COUNT(*) as record_count,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM station_metrics), 2) as percentage
FROM station_metrics
GROUP BY soc_range
ORDER BY soc_range;