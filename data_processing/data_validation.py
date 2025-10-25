"""
储能电站数据分析验证模块
生成分析报告和业务洞察
"""

import pandas as pd
import numpy as np
import sqlite3
from datetime import datetime
import matplotlib.pyplot as plt
import seaborn as sns

# 设置中文字体
plt.rcParams['font.sans-serif'] = ['SimHei']  # 用来正常显示中文标签
plt.rcParams['axes.unicode_minus'] = False  # 用来正常显示负号


def generate_analysis_report(db_path: str = 'energy_storage_cleaned.db'):
    """生成数据分析报告"""
    print("=" * 80)
    print("储能电站数据分析报告")
    print("=" * 80)
    print(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"数据源: {db_path}")
    print()

    # 连接数据库
    conn = sqlite3.connect(db_path)

    try:
        # 读取数据
        station_info = pd.read_sql('SELECT * FROM station_info', conn)
        metrics = pd.read_sql('SELECT * FROM station_metrics', conn)
        alarms = pd.read_sql('SELECT * FROM alarm_data', conn)

        # 基本统计
        print("数据概览:")
        print(f"- 电站数量: {len(station_info)}")
        print(f"- 运行记录数: {len(metrics):,}")
        print(f"- 告警记录数: {len(alarms)}")
        print(f"- 数据时间范围: {metrics['timestamp'].min()} 到 {metrics['timestamp'].max()}")

        # 核心电池参数分析
        print("\n" + "=" * 50)
        print("核心电池参数分析")
        print("=" * 50)

        # SOC分析
        soc_stats = metrics['soc_percent'].describe()
        print(f"\nSOC (电池荷电状态) 分析:")
        print(f"- 平均值: {soc_stats['mean']:.2f}%")
        print(f"- 标准差: {soc_stats['std']:.2f}%")
        print(f"- 最小值: {soc_stats['min']:.2f}%")
        print(f"- 最大值: {soc_stats['max']:.2f}%")

        # SOH分析
        soh_stats = metrics['soh_percent'].describe()
        print(f"\nSOH (电池健康状态) 分析:")
        print(f"- 平均值: {soh_stats['mean']:.2f}%")
        print(f"- 衰减范围: {soh_stats['min']:.2f}% - {soh_stats['max']:.2f}%")

        # 效率分析
        efficiency_stats = metrics['efficiency'].describe()
        print(f"\n充放电效率分析:")
        print(f"- 平均值: {efficiency_stats['mean']:.4f}")
        print(f"- 范围: {efficiency_stats['min']:.4f} - {efficiency_stats['max']:.4f}")

        # 各电站性能对比
        print(f"\n" + "=" * 50)
        print("各电站性能对比")
        print("=" * 50)

        station_performance = metrics.groupby('station_id').agg({
            'soc_percent': ['mean', 'std'],
            'soh_percent': 'mean',
            'efficiency': 'mean',
            'power_kw': ['mean', 'max'],
            'temperature_c': 'mean'
        }).round(2)

        # 简化列名
        station_performance.columns = ['_'.join(col).strip() for col in station_performance.columns.values]
        print(station_performance)

        # 告警分析
        if not alarms.empty:
            print(f"\n" + "=" * 50)
            print("告警分析")
            print("=" * 50)

            alarm_summary = alarms.groupby(['alarm_level', 'alarm_code']).size().reset_index(name='count')
            print("告警统计:")
            print(alarm_summary)

            # 各电站告警数量
            station_alarms = alarms.groupby('station_id').size().sort_values(ascending=False)
            print(f"\n各电站告警数量:")
            for station_id, count in station_alarms.items():
                print(f"- {station_id}: {count} 次")

        # 电池类型分析
        print(f"\n" + "=" * 50)
        print("电池类型性能分析")
        print("=" * 50)

        if not station_info.empty and not metrics.empty:
            # 合并数据
            merged_data = metrics.merge(station_info[['station_id', 'battery_type', 'rated_capacity_kwh']],
                                        on='station_id')

            battery_performance = merged_data.groupby('battery_type').agg({
                'efficiency': 'mean',
                'soh_percent': 'mean',
                'temperature_c': 'mean',
                'c_rate': 'mean'
            }).round(4)

            print(battery_performance)

        # 业务洞察和建议
        print(f"\n" + "=" * 50)
        print("业务洞察和建议")
        print("=" * 50)

        # 基于分析结果给出建议
        avg_soh = metrics['soh_percent'].mean()
        if avg_soh < 90:
            print("⚠️ 注意: 平均电池健康状态较低，建议检查电池衰减情况")
        else:
            print("✅ 电池健康状态良好")

        avg_efficiency = metrics['efficiency'].mean()
        if avg_efficiency < 0.95:
            print("⚠️ 注意: 平均充放电效率较低，建议优化运行策略")
        else:
            print("✅ 充放电效率良好")

        if not alarms.empty:
            critical_alarms = len(alarms[alarms['alarm_level'] == 'CRITICAL'])
            if critical_alarms > 0:
                print(f"🚨 紧急: 发现 {critical_alarms} 个严重告警，需要立即处理")

        print(f"\n总体评估: 储能电站运行状态{'良好' if avg_soh > 90 and avg_efficiency > 0.95 else '需要关注'}")

    except Exception as e:
        print(f"生成分析报告时出错: {e}")
        raise
    finally:
        conn.close()


def create_visualizations(db_path: str = 'energy_storage_cleaned.db'):
    """创建数据可视化图表"""
    print("生成可视化图表...")

    conn = sqlite3.connect(db_path)

    try:
        metrics = pd.read_sql('SELECT * FROM station_metrics', conn)
        station_info = pd.read_sql('SELECT * FROM station_info', conn)

        # 设置图形样式
        plt.style.use('seaborn-v0_8')
        fig, axes = plt.subplots(2, 2, figsize=(15, 12))
        fig.suptitle('储能电站运行数据分析', fontsize=16, fontweight='bold')

        # 1. SOC随时间变化
        if 'timestamp' in metrics.columns and 'soc_percent' in metrics.columns:
            metrics['timestamp'] = pd.to_datetime(metrics['timestamp'])
            sample_station = metrics['station_id'].iloc[0]  # 取第一个电站作为示例
            station_data = metrics[metrics['station_id'] == sample_station]

            if not station_data.empty:
                axes[0, 0].plot(station_data['timestamp'], station_data['soc_percent'], linewidth=1)
                axes[0, 0].set_title(f'电站 {sample_station} SOC变化趋势')
                axes[0, 0].set_ylabel('SOC (%)')
                axes[0, 0].tick_params(axis='x', rotation=45)

        # 2. 各电站SOH分布
        if 'soh_percent' in metrics.columns:
            soh_by_station = metrics.groupby('station_id')['soh_percent'].mean()
            axes[0, 1].bar(soh_by_station.index, soh_by_station.values)
            axes[0, 1].set_title('各电站平均SOH对比')
            axes[0, 1].set_ylabel('SOH (%)')

        # 3. 充放电功率分布
        if 'power_kw' in metrics.columns:
            axes[1, 0].hist(metrics['power_kw'], bins=50, alpha=0.7, edgecolor='black')
            axes[1, 0].set_title('充放电功率分布')
            axes[1, 0].set_xlabel('功率 (kW)')
            axes[1, 0].set_ylabel('频次')

        # 4. 效率分布
        if 'efficiency' in metrics.columns:
            axes[1, 1].hist(metrics['efficiency'], bins=30, alpha=0.7, edgecolor='black')
            axes[1, 1].set_title('充放电效率分布')
            axes[1, 1].set_xlabel('效率')
            axes[1, 1].set_ylabel('频次')

        plt.tight_layout()
        plt.savefig('outputs/reports/station_analysis.png', dpi=300, bbox_inches='tight')
        print("图表已保存至: outputs/reports/station_analysis.png")

    except Exception as e:
        print(f"创建可视化时出错: {e}")
    finally:
        conn.close()


def main():
    """数据分析验证模块的主函数"""
    print("开始生成分析报告...")

    try:
        generate_analysis_report('energy_storage_cleaned.db')
        create_visualizations('energy_storage_cleaned.db')
        print("分析报告生成完成!")

    except Exception as e:
        print(f"生成分析报告失败: {e}")
        raise


if __name__ == "__main__":
    main()