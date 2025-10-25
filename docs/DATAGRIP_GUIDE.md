# DataGrip SQL分析指南

## 连接到SQLite数据库

1. **打开DataGrip**
2. **添加数据源**:
   - 点击 `+` → `Data Source` → `SQLite`
   - 在 `File` 字段中选择 `energy_storage_cleaned.db`
   - 点击 `Test Connection` 确保连接成功

## 执行SQL分析

### 基础查询
打开 `sql_analysis/energy_storage_analysis.sql` 文件，可以：

1. **逐条执行**: 将光标放在SQL语句上，按 `Ctrl+Enter` (Windows) 或 `Cmd+Enter` (Mac)
2. **执行整个文件**: 右键 → `Run energy_storage_analysis.sql`

### 高级功能展示

#### 1. 代码自动完成
- 输入 `SELE` 按 `Tab` 自动补全为 `SELECT`
- 输入表名时自动提示字段

#### 2. 结果可视化
- 查询结果可以直接在DataGrip中查看表格
- 支持图表展示（右键结果 → `View as` → `Chart`）

#### 3. 导出功能
- 右键查询结果 → `Export Data` → 可导出为CSV、JSON、Excel等格式

## SQL技能展示

### 1. 复杂JOIN操作
```sql
-- 多表关联，计算电站性能指标
SELECT 
    si.station_id,
    si.station_name,
    AVG(sm.efficiency) as avg_efficiency
FROM station_info si
JOIN station_metrics sm ON si.station_id = sm.station_id
GROUP BY si.station_id;
```

### 2. 窗口函数
```sql
-- 使用窗口函数计算移动平均
AVG(soh_percent) OVER (
    PARTITION BY station_id 
    ORDER BY timestamp 
    ROWS BETWEEN 96 PRECEDING AND CURRENT ROW
) as soh_24h_ma
```

### 3. CTE (Common Table Expressions)
```sql
-- 使用CTE进行复杂分析
WITH daily_energy AS (...)
SELECT ... FROM daily_energy ...
```

### 4. 条件聚合
```sql
-- 充放电能量分别计算
SUM(CASE WHEN power_kw > 0 THEN ... ELSE 0 END) as discharge_energy
```

## 性能优化技巧

1. **使用EXPLAIN QUERY PLAN** 分析查询性能
2. **创建索引** 提高查询速度
3. **使用视图** 简化复杂查询

