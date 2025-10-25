"""
储能电站数据清洗和预处理模块
针对电池容量、电压、倍率、SOC、SOH等核心参数进行专业清洗
"""

import pandas as pd
import numpy as np
import sqlite3
from datetime import datetime, timedelta
import logging
from typing import Dict, Tuple, List

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class EnergyStorageDataCleaner:
    """储能电站数据清洗器"""

    def __init__(self, db_path: str = 'energy_storage.db'):
        self.db_path = db_path
        self.raw_data = {}
        self.cleaned_data = {}
        self.cleaning_report = {}

        # 电池参数合理范围配置
        self.valid_ranges = {
            'soc_percent': (0, 100),
            'soh_percent': (80, 100),  # SOH低于80%视为严重衰减
            'dod_percent': (0, 100),
            'power_kw': (-3000, 3000),  # 基于最大功率的合理范围
            'voltage_v': (300, 900),  # 基于400V/600V/800V系统的合理范围
            'current_a': (-5000, 5000),
            'c_rate': (0, 5),  # 最大5C倍率
            'temperature_c': (-20, 60),
            'efficiency': (0.8, 1.0),
            'cumulative_cycles': (0, 10000),
            'energy_throughput_kwh': (0, 1000),  # 15分钟最大吞吐
            'state_of_energy_kwh': (0, 6000)  # 基于最大容量
        }

    def load_raw_data(self) -> Dict[str, pd.DataFrame]:
        """从数据库加载原始数据"""
        logger.info(f"从数据库加载原始数据: {self.db_path}")

        try:
            conn = sqlite3.connect(self.db_path)

            # 获取所有表名
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tables = [table[0] for table in cursor.fetchall()]

            # 加载所有表数据
            for table in tables:
                self.raw_data[table] = pd.read_sql(f'SELECT * FROM {table}', conn)
                logger.info(f"加载表 {table}: {len(self.raw_data[table])} 行")

            conn.close()
            return self.raw_data

        except Exception as e:
            logger.error(f"加载数据失败: {e}")
            raise

    def clean_station_info(self, station_info_df: pd.DataFrame) -> pd.DataFrame:
        """清洗电站静态信息"""
        logger.info("开始清洗电站静态信息...")
        original_count = len(station_info_df)

        # 创建副本以避免修改原始数据
        cleaned_df = station_info_df.copy()

        # 1. 处理缺失值
        missing_before = cleaned_df.isnull().sum().sum()
        cleaned_df = cleaned_df.dropna()
        missing_after = cleaned_df.isnull().sum().sum()

        # 2. 验证关键参数范围
        valid_stations = pd.Series([True] * len(cleaned_df))

        # 额定容量应该为正
        valid_stations &= (cleaned_df['rated_capacity_kwh'] > 0)

        # 额定电压在合理范围内
        valid_stations &= (cleaned_df['rated_voltage_v'] > 0)

        # 最大放电深度在0-100%之间
        valid_stations &= (cleaned_df['dod_max_percent'] >= 0) & (cleaned_df['dod_max_percent'] <= 100)

        # 初始SOH在合理范围内
        valid_stations &= (cleaned_df['initial_soh_percent'] >= 80) & (cleaned_df['initial_soh_percent'] <= 100)

        # 应用过滤
        cleaned_df = cleaned_df[valid_stations]

        # 3. 数据一致性检查
        # 检查额定电流计算是否合理
        calculated_current = cleaned_df['max_power_kw'] * 1000 / cleaned_df['rated_voltage_v']
        current_diff = abs(cleaned_df['rated_current_a'] - calculated_current)
        valid_current = current_diff < 50  # 允许50A的误差

        cleaned_df = cleaned_df[valid_current]

        # 记录清洗报告
        self.cleaning_report['station_info'] = {
            'original_count': original_count,
            'cleaned_count': len(cleaned_df),
            'removed_count': original_count - len(cleaned_df),
            'missing_values_removed': missing_before - missing_after,
            'invalid_range_removed': (~valid_stations).sum(),
            'inconsistent_current_removed': (~valid_current).sum()
        }

        logger.info(f"电站信息清洗完成: 保留 {len(cleaned_df)}/{original_count} 条记录")
        return cleaned_df

    def clean_station_metrics(self, metrics_df: pd.DataFrame) -> pd.DataFrame:
        """清洗电站运行指标数据 - 重点清洗电池核心参数"""
        logger.info("开始清洗运行指标数据...")
        original_count = len(metrics_df)

        # 创建副本
        cleaned_df = metrics_df.copy()

        # 确保时间戳格式正确
        cleaned_df['timestamp'] = pd.to_datetime(cleaned_df['timestamp'])

        # 1. 处理缺失值
        missing_before = cleaned_df.isnull().sum().sum()
        cleaned_df = cleaned_df.dropna()
        missing_after = cleaned_df.isnull().sum().sum()

        logger.info(f"删除缺失值: {missing_before - missing_after} 个")

        # 2. 处理异常值 - 基于物理约束和业务规则
        valid_mask = pd.Series([True] * len(cleaned_df))

        # 检查每个参数是否在合理范围内
        for column, (min_val, max_val) in self.valid_ranges.items():
            if column in cleaned_df.columns:
                column_mask = (cleaned_df[column] >= min_val) & (cleaned_df[column] <= max_val)
                invalid_count = (~column_mask).sum()
                if invalid_count > 0:
                    logger.info(f"参数 {column}: 删除 {invalid_count} 个超出范围的值")
                valid_mask &= column_mask

        # 特殊规则：SOC + DOD 应该等于100%（允许小误差）
        soc_dod_sum = cleaned_df['soc_percent'] + cleaned_df['dod_percent']
        soc_dod_valid = abs(soc_dod_sum - 100) < 1  # 允许1%的误差
        valid_mask &= soc_dod_valid

        logger.info(f"SOC+DOD一致性检查: 删除 {(~soc_dod_valid).sum()} 个不一致的记录")

        # 应用范围过滤
        cleaned_df = cleaned_df[valid_mask]
        range_removed = original_count - len(cleaned_df) - (missing_before - missing_after)

        # 3. 数据一致性检查
        # 检查功率、电压、电流的物理关系
        calculated_power = cleaned_df['voltage_v'] * cleaned_df['current_a'] / 1000  # kW
        power_diff = abs(cleaned_df['power_kw'] - calculated_power)
        power_consistent = power_diff < 50  # 允许50kW的误差

        cleaned_df = cleaned_df[power_consistent]
        power_inconsistent_removed = (~power_consistent).sum()
        logger.info(f"功率一致性检查: 删除 {power_inconsistent_removed} 个不一致的记录")

        # 检查C-rate计算是否正确
        # 需要获取每个电站的额定容量来验证C-rate
        station_info = self.raw_data.get('station_info', pd.DataFrame())
        if not station_info.empty:
            # 合并电站信息来计算正确的C-rate
            merged_df = cleaned_df.merge(
                station_info[['station_id', 'rated_capacity_kwh']],
                on='station_id',
                how='left'
            )
            calculated_c_rate = abs(merged_df['power_kw']) / merged_df['rated_capacity_kwh']
            c_rate_diff = abs(merged_df['c_rate'] - calculated_c_rate)
            c_rate_consistent = c_rate_diff < 0.1  # 允许0.1C的误差

            cleaned_df = cleaned_df[c_rate_consistent]
            c_rate_inconsistent_removed = (~c_rate_consistent).sum()
            logger.info(f"C-rate一致性检查: 删除 {c_rate_inconsistent_removed} 个不一致的记录")
        else:
            c_rate_inconsistent_removed = 0

        # 4. 时间序列完整性检查
        cleaned_df = cleaned_df.sort_values(['station_id', 'timestamp'])

        # 检查时间间隔是否一致（15分钟）
        time_anomalies = 0
        for station_id in cleaned_df['station_id'].unique():
            station_data = cleaned_df[cleaned_df['station_id'] == station_id].copy()
            station_data = station_data.sort_values('timestamp')

            # 计算时间差
            time_diffs = station_data['timestamp'].diff()
            expected_interval = pd.Timedelta(minutes=15)

            # 标记异常时间间隔（不是15分钟的倍数）
            anomalies = (time_diffs != expected_interval) & (time_diffs.notna())
            time_anomalies += anomalies.sum()

        logger.info(f"发现 {time_anomalies} 个时间间隔异常的数据点")

        # 5. 电池健康状态逻辑检查
        # SOH应该随时间缓慢下降，不应该突然大幅上升
        soh_anomalies = 0
        for station_id in cleaned_df['station_id'].unique():
            station_data = cleaned_df[cleaned_df['station_id'] == station_id].copy()
            station_data = station_data.sort_values('timestamp')

            # 计算SOH变化
            soh_diff = station_data['soh_percent'].diff()

            # SOH不应该大幅上升（除了测量误差）
            sudden_increases = soh_diff > 1.0  # 超过1%的上升视为异常
            soh_anomalies += sudden_increases.sum()

            # 标记异常点（在实际应用中可能需要更复杂的处理）
            anomaly_indices = station_data[sudden_increases].index
            if len(anomaly_indices) > 0:
                logger.warning(f"电站 {station_id} 发现 {len(anomaly_indices)} 个SOH异常上升点")

        # 6. 处理极端值和噪声（使用统计方法）
        # 对连续变量使用IQR方法检测离群值
        continuous_columns = ['power_kw', 'voltage_v', 'current_a', 'temperature_c']
        iqr_removed = 0

        for column in continuous_columns:
            if column in cleaned_df.columns:
                Q1 = cleaned_df[column].quantile(0.25)
                Q3 = cleaned_df[column].quantile(0.75)
                IQR = Q3 - Q1
                lower_bound = Q1 - 1.5 * IQR
                upper_bound = Q3 + 1.5 * IQR

                iqr_mask = (cleaned_df[column] >= lower_bound) & (cleaned_df[column] <= upper_bound)
                iqr_removed += (~iqr_mask).sum()

                cleaned_df = cleaned_df[iqr_mask]

        logger.info(f"IQR离群值检测: 删除 {iqr_removed} 个极端值")

        # 记录清洗报告
        self.cleaning_report['station_metrics'] = {
            'original_count': original_count,
            'cleaned_count': len(cleaned_df),
            'removed_count': original_count - len(cleaned_df),
            'missing_values_removed': missing_before - missing_after,
            'invalid_range_removed': range_removed,
            'power_inconsistent_removed': power_inconsistent_removed,
            'c_rate_inconsistent_removed': c_rate_inconsistent_removed,
            'time_anomalies': time_anomalies,
            'soh_anomalies': soh_anomalies,
            'iqr_outliers_removed': iqr_removed,
            'data_retention_rate': len(cleaned_df) / original_count * 100
        }

        logger.info(f"运行指标清洗完成: 保留 {len(cleaned_df)}/{original_count} 条记录 "
                    f"({cleaned_df['station_id'].nunique()} 个电站)")

        return cleaned_df

    def clean_alarm_data(self, alarm_df: pd.DataFrame) -> pd.DataFrame:
        """清洗告警数据"""
        logger.info("开始清洗告警数据...")
        original_count = len(alarm_df)

        # 创建副本
        cleaned_df = alarm_df.copy()

        # 1. 处理缺失值
        missing_before = cleaned_df.isnull().sum().sum()
        cleaned_df = cleaned_df.dropna()
        missing_after = cleaned_df.isnull().sum().sum()

        # 2. 确保时间戳格式正确
        cleaned_df['timestamp'] = pd.to_datetime(cleaned_df['timestamp'])

        # 3. 验证告警级别和代码的合法性
        valid_levels = ['CRITICAL', 'WARNING', 'INFO']
        valid_mask = cleaned_df['alarm_level'].isin(valid_levels)

        cleaned_df = cleaned_df[valid_mask]

        # 4. 去除重复告警（同一时间同一电站同一代码）
        duplicate_mask = cleaned_df.duplicated(
            subset=['timestamp', 'station_id', 'alarm_code'],
            keep='first'
        )
        duplicates_removed = duplicate_mask.sum()

        cleaned_df = cleaned_df[~duplicate_mask]

        # 记录清洗报告
        self.cleaning_report['alarm_data'] = {
            'original_count': original_count,
            'cleaned_count': len(cleaned_df),
            'removed_count': original_count - len(cleaned_df),
            'missing_values_removed': missing_before - missing_after,
            'invalid_level_removed': (~valid_mask).sum(),
            'duplicates_removed': duplicates_removed
        }

        logger.info(f"告警数据清洗完成: 保留 {len(cleaned_df)}/{original_count} 条记录")
        return cleaned_df

    def clean_all_data(self) -> Dict[str, pd.DataFrame]:
        """清洗所有数据"""
        logger.info("开始完整的数据清洗流程...")

        # 加载原始数据
        if not self.raw_data:
            self.load_raw_data()

        # 清洗各表数据
        self.cleaned_data['station_info'] = self.clean_station_info(
            self.raw_data['station_info']
        )
        self.cleaned_data['station_metrics'] = self.clean_station_metrics(
            self.raw_data['station_metrics']
        )
        self.cleaned_data['alarm_data'] = self.clean_alarm_data(
            self.raw_data['alarm_data']
        )

        logger.info("所有数据清洗完成!")
        return self.cleaned_data

    def save_cleaned_data(self, db_path: str = 'energy_storage_cleaned.db'):
        """保存清洗后的数据"""
        if not self.cleaned_data:
            self.clean_all_data()

        logger.info(f"保存清洗后数据到: {db_path}")

        try:
            conn = sqlite3.connect(db_path)

            for table_name, df in self.cleaned_data.items():
                df.to_sql(table_name, conn, if_exists='replace', index=False)

                # 创建索引
                if 'timestamp' in df.columns:
                    conn.execute(f'CREATE INDEX IF NOT EXISTS idx_{table_name}_timestamp ON {table_name}(timestamp)')
                if 'station_id' in df.columns:
                    conn.execute(f'CREATE INDEX IF NOT EXISTS idx_{table_name}_station ON {table_name}(station_id)')

            conn.commit()
            conn.close()

            # 同时保存为CSV文件
            for table_name, df in self.cleaned_data.items():
                csv_path = f'outputs/cleaned_data/{table_name}_cleaned.csv'
                df.to_csv(csv_path, index=False, encoding='utf-8-sig')
                logger.info(f"CSV文件已保存: {csv_path}")

        except Exception as e:
            logger.error(f"保存清洗后数据失败: {e}")
            raise

    def generate_cleaning_report(self) -> Dict:
        """生成详细的数据清洗报告"""
        if not self.cleaning_report:
            self.clean_all_data()

        total_original = sum(
            report['original_count'] for report in self.cleaning_report.values()
        )
        total_cleaned = sum(
            report['cleaned_count'] for report in self.cleaning_report.values()
        )

        report = {
            'summary': {
                'total_original_records': total_original,
                'total_cleaned_records': total_cleaned,
                'total_removed_records': total_original - total_cleaned,
                'overall_retention_rate': total_cleaned / total_original * 100,
                'cleaning_timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            },
            'detailed_report': self.cleaning_report
        }

        return report

    def print_cleaning_summary(self):
        """打印清洗摘要"""
        report = self.generate_cleaning_report()

        print("=" * 80)
        print("数据清洗摘要报告")
        print("=" * 80)

        summary = report['summary']
        print(f"总体数据保留率: {summary['overall_retention_rate']:.2f}%")
        print(f"原始记录总数: {summary['total_original_records']:,}")
        print(f"清洗后记录数: {summary['total_cleaned_records']:,}")
        print(f"删除记录数: {summary['total_removed_records']:,}")
        print(f"清洗时间: {summary['cleaning_timestamp']}")

        print("\n详细统计:")
        print("-" * 80)

        for table_name, table_report in report['detailed_report'].items():
            print(f"\n{table_name}:")
            print(f"  原始记录: {table_report['original_count']:,}")
            print(f"  清洗后记录: {table_report['cleaned_count']:,}")
            print(f"  删除记录: {table_report['removed_count']:,}")
            print(f"  保留率: {table_report['cleaned_count'] / table_report['original_count'] * 100:.2f}%")

            # 打印删除原因
            removal_reasons = []
            for key, value in table_report.items():
                if 'removed' in key and value > 0:
                    removal_reasons.append(f"{key}: {value}")

            if removal_reasons:
                print(f"  删除原因: {', '.join(removal_reasons)}")


def detect_data_quality_issues(db_path: str = 'energy_storage.db'):
    """检测数据质量问题（不进行清洗）"""
    logger.info("开始数据质量检测...")

    cleaner = EnergyStorageDataCleaner(db_path)
    raw_data = cleaner.load_raw_data()

    quality_report = {}

    # 检测各表的数据质量问题
    for table_name, df in raw_data.items():
        issues = {}

        # 缺失值检测
        missing_values = df.isnull().sum()
        total_missing = missing_values.sum()
        issues['missing_values'] = {
            'total': int(total_missing),
            'by_column': missing_values[missing_values > 0].to_dict()
        }

        # 重复值检测
        duplicates = df.duplicated().sum()
        issues['duplicates'] = int(duplicates)

        # 数据范围检测（仅对数值列）
        numeric_columns = df.select_dtypes(include=[np.number]).columns
        range_issues = {}

        for column in numeric_columns:
            if column in cleaner.valid_ranges:
                min_val, max_val = cleaner.valid_ranges[column]
                out_of_range = ((df[column] < min_val) | (df[column] > max_val)).sum()
                if out_of_range > 0:
                    range_issues[column] = {
                        'out_of_range_count': int(out_of_range),
                        'min_allowed': min_val,
                        'max_allowed': max_val,
                        'actual_min': float(df[column].min()),
                        'actual_max': float(df[column].max())
                    }

        issues['range_violations'] = range_issues

        quality_report[table_name] = issues

    return quality_report


def generate_data_quality_report(db_path: str = 'energy_storage.db'):
    """生成数据质量报告"""
    print("=" * 80)
    print("储能电站数据质量评估报告")
    print("=" * 80)
    print(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"数据源: {db_path}")
    print()

    # 检测数据质量问题
    quality_report = detect_data_quality_issues(db_path)

    # 连接数据库获取基本统计
    conn = sqlite3.connect(db_path)

    for table_name, issues in quality_report.items():
        print(f"\n{table_name.upper()} 表数据质量分析")
        print("-" * 60)

        # 获取表的基本信息
        df = pd.read_sql(f'SELECT * FROM {table_name}', conn)
        print(f"总记录数: {len(df):,}")
        print(f"字段数量: {len(df.columns)}")

        # 缺失值分析
        missing_info = issues['missing_values']
        if missing_info['total'] > 0:
            print(f"\n❌ 缺失值问题:")
            print(f"  总缺失值: {missing_info['total']}")
            for col, count in missing_info['by_column'].items():
                percentage = (count / len(df)) * 100
                print(f"  {col}: {count} 个 ({percentage:.2f}%)")
        else:
            print(f"\n✅ 无缺失值")

        # 重复值分析
        duplicates = issues['duplicates']
        if duplicates > 0:
            percentage = (duplicates / len(df)) * 100
            print(f"\n❌ 重复记录: {duplicates} 条 ({percentage:.2f}%)")
        else:
            print(f"\n✅ 无重复记录")

        # 数据范围问题
        range_issues = issues['range_violations']
        if range_issues:
            print(f"\n❌ 数据范围问题:")
            for col, info in range_issues.items():
                percentage = (info['out_of_range_count'] / len(df)) * 100
                print(f"  {col}:")
                print(f"    超出范围记录: {info['out_of_range_count']} ({percentage:.2f}%)")
                print(f"    允许范围: [{info['min_allowed']}, {info['max_allowed']}]")
                print(f"    实际范围: [{info['actual_min']:.2f}, {info['actual_max']:.2f}]")
        else:
            print(f"\n✅ 无数据范围问题")

        # 数据分布概况（对数值列）
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        if len(numeric_cols) > 0:
            print(f"\n📊 数值字段分布概况:")
            for col in numeric_cols[:5]:  # 只显示前5个字段
                print(f"  {col}:")
                print(f"    最小值: {df[col].min():.2f}")
                print(f"    最大值: {df[col].max():.2f}")
                print(f"    平均值: {df[col].mean():.2f}")
                print(f"    标准差: {df[col].std():.2f}")

    conn.close()

    print("\n" + "=" * 80)
    print("数据质量建议")
    print("=" * 80)

    # 基于检测结果给出建议
    total_issues = sum(
        report['missing_values']['total'] + report['duplicates'] +
        sum(issue['out_of_range_count'] for issue in report['range_violations'].values())
        for report in quality_report.values()
    )

    if total_issues == 0:
        print("✅ 数据质量优秀，无需清洗")
    elif total_issues < 100:
        print("⚠️ 数据质量良好，存在少量问题建议清洗")
    else:
        print("❌ 数据质量问题较多，强烈建议进行数据清洗")

    print(f"\n发现的总问题数: {total_issues}")


def main():
    """数据清洗模块的主函数"""
    logger.info("启动储能电站数据清洗流程...")

    try:
        # 创建清洗器实例
        cleaner = EnergyStorageDataCleaner('energy_storage.db')

        # 执行完整清洗流程
        cleaned_data = cleaner.clean_all_data()

        # 保存清洗后数据
        cleaner.save_cleaned_data('energy_storage_cleaned.db')

        # 生成并打印清洗报告
        cleaner.print_cleaning_summary()

        logger.info("数据清洗流程完成!")

    except Exception as e:
        logger.error(f"数据清洗流程失败: {e}")
        raise


if __name__ == "__main__":
    main()