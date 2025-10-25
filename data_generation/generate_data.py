import pandas as pd
import numpy as np
from faker import Faker
from datetime import datetime, timedelta
import random
import sqlite3
import os


def create_directories():
    """创建必要的目录"""
    os.makedirs('outputs/raw_data', exist_ok=True)
    os.makedirs('outputs/cleaned_data', exist_ok=True)


def generate_station_info(num_stations=5):
    """生成电站静态信息 - 增加电池核心参数"""
    stations = []
    battery_types = ['LFP', 'NMC', 'LTO']  # 磷酸铁锂、三元锂、钛酸锂

    for i in range(num_stations):
        # 基础参数
        rated_capacity = round(random.uniform(1000, 5000), 2)  # 额定容量 kWh
        rated_voltage = random.choice([400, 600, 800])  # 额定电压 V
        max_power = round(random.uniform(500, 2000), 2)  # 最大功率 kW

        # 计算派生参数
        rated_current = max_power * 1000 / rated_voltage  # 额定电流 A
        c_rate_charge = round(random.uniform(0.5, 1.5), 2)  # 充电倍率 C
        c_rate_discharge = round(random.uniform(1.0, 3.0), 2)  # 放电倍率 C
        dod_max = round(random.uniform(80, 95), 1)  # 最大放电深度 %

        station = {
            'station_id': f'ST{i + 1:03d}',
            'station_name': f'{fake.city()}储能电站{i + 1}号',
            'location': fake.city(),
            'installed_date': fake.date_between(start_date='-2y', end_date='today'),

            # 核心电池参数
            'rated_capacity_kwh': rated_capacity,
            'rated_voltage_v': rated_voltage,
            'rated_current_a': round(rated_current, 2),
            'max_power_kw': max_power,
            'c_rate_charge': c_rate_charge,
            'c_rate_discharge': c_rate_discharge,
            'dod_max_percent': dod_max,
            'battery_type': random.choice(battery_types),

            # 电池健康相关初始参数
            'initial_soh_percent': round(random.uniform(95, 100), 2),  # 初始健康状态
            'cycle_life_expected': random.randint(3000, 8000),  # 预期循环寿命
            'calendar_life_years': random.randint(8, 15),  # 预期日历寿命
        }
        stations.append(station)

    return pd.DataFrame(stations)


def calculate_soh_degradation(station_info, days_since_install, cycles_completed):
    """
    计算电池健康状态衰减
    基于时间衰减和循环衰减的综合模型
    """
    base_soh = station_info['initial_soh_percent']

    # 日历寿命衰减（时间相关）
    calendar_life = station_info['calendar_life_years']
    daily_calendar_loss = (100 - 80) / (calendar_life * 365)  # 假设20%衰减到寿命结束
    calendar_degradation = days_since_install * daily_calendar_loss

    # 循环寿命衰减（使用相关）
    cycle_life = station_info['cycle_life_expected']
    cycle_degradation = (cycles_completed / cycle_life) * 20  # 假设20%衰减到寿命结束

    # 综合衰减（取较大值）
    total_degradation = max(calendar_degradation, cycle_degradation)

    # 添加随机波动
    random_variation = random.uniform(-0.05, 0.05)

    soh = max(80, base_soh - total_degradation + random_variation)  # 最低80%
    return round(soh, 2)


def generate_station_metrics(station_info_df, start_date, days=30, interval_minutes=15):
    """生成电站运行指标数据 - 增强电池核心参数"""
    metrics = []
    end_date = start_date + timedelta(days=days)
    current_time = start_date

    # 电价时段（模拟峰谷电价）
    peak_hours = [(8, 12), (18, 22)]  # 高峰时段
    flat_hours = [(12, 18)]  # 平时段
    valley_hours = [(0, 8), (22, 24)]  # 低谷时段

    # 为每个电站初始化循环计数器和健康状态
    station_cycles = {station_id: 0 for station_id in station_info_df['station_id']}
    station_last_soc = {station_id: 50 for station_id in station_info_df['station_id']}  # 初始SOC 50%

    while current_time < end_date:
        for _, station in station_info_df.iterrows():
            station_id = station['station_id']
            hour = current_time.hour + current_time.minute / 60

            # 获取电站参数
            rated_capacity = station['rated_capacity_kwh']
            rated_voltage = station['rated_voltage_v']
            max_power = station['max_power_kw']
            c_rate_charge = station['c_rate_charge']
            c_rate_discharge = station['c_rate_discharge']
            dod_max = station['dod_max_percent']

            # 根据时段确定典型的充放电行为
            is_peak = any(start <= hour < end for start, end in peak_hours)
            is_flat = any(start <= hour < end for start, end in flat_hours)
            is_valley = any(start <= hour < end for start, end in valley_hours)

            # 模拟SOC变化（电池充放电循环）
            base_soc = 50 + 30 * np.sin(2 * np.pi * current_time.hour / 24)
            soc = max(100 - dod_max, min(95, base_soc + random.uniform(-5, 5)))

            # 根据时段和电池参数模拟功率
            if is_valley:  # 谷时段：充电
                max_charge_power = min(max_power, rated_capacity * c_rate_charge)
                power = -random.uniform(0.3, 0.9) * max_charge_power
            elif is_peak:  # 峰时段：放电
                max_discharge_power = min(max_power, rated_capacity * c_rate_discharge)
                power = random.uniform(0.5, 1.0) * max_discharge_power
            else:  # 平时段：轻微充放电或待机
                power = random.uniform(-100, 200)

            # 计算充放电倍率
            c_rate = abs(power) / rated_capacity

            # 其他物理量
            voltage_variation = random.uniform(-0.02, 0.02)  # ±2%波动
            voltage = rated_voltage * (1 + voltage_variation)
            current = abs(power * 1000 / voltage) * (1 if power >= 0 else -1)

            # 温度模拟（与功率和SOC相关）
            base_temp = 25
            power_effect = abs(power) / max_power * 10  # 功率对温度的影响
            soc_effect = abs(soc - 50) / 50 * 5  # SOC偏离50%对温度的影响
            temperature = base_temp + power_effect + soc_effect + random.uniform(-2, 2)

            # 效率模拟（与温度、SOC、C-rate相关）
            base_efficiency = 0.96
            temp_effect = max(0, (temperature - 30) / 50 * 0.05)  # 高温降低效率
            soc_effect_eff = abs(soc - 50) / 50 * 0.03  # SOC偏离50%降低效率
            c_rate_effect = c_rate * 0.02  # 高倍率降低效率
            efficiency = max(0.85,
                             base_efficiency - temp_effect - soc_effect_eff - c_rate_effect + random.uniform(-0.01,
                                                                                                             0.01))

            # 计算放电深度
            dod = 100 - soc

            # 计算循环次数（简化：SOC从高到低再到高算一个循环）
            current_soc = soc
            last_soc = station_last_soc[station_id]
            if last_soc > 80 and current_soc < 20:
                station_cycles[station_id] += 0.5  # 半个循环
            elif last_soc < 20 and current_soc > 80:
                station_cycles[station_id] += 0.5  # 完成一个循环
            station_last_soc[station_id] = current_soc

            # 计算SOH（电池健康状态）
            days_since_install = (current_time.date() - station['installed_date']).days
            soh = calculate_soh_degradation(station, days_since_install, station_cycles[station_id])

            # 计算可用容量（考虑SOH衰减）
            available_capacity = rated_capacity * soh / 100

            metric = {
                'timestamp': current_time,
                'station_id': station_id,

                # 核心电池状态参数
                'soc_percent': round(soc, 2),
                'soh_percent': soh,
                'dod_percent': round(dod, 2),
                'available_capacity_kwh': round(available_capacity, 2),

                # 电气参数
                'power_kw': round(power, 2),
                'voltage_v': round(voltage, 2),
                'current_a': round(current, 2),
                'c_rate': round(c_rate, 3),

                # 热管理参数
                'temperature_c': round(temperature, 2),

                # 性能参数
                'efficiency': round(efficiency, 4),
                'cumulative_cycles': round(station_cycles[station_id], 2),

                # 派生参数
                'energy_throughput_kwh': round(abs(power) * (interval_minutes / 60), 4),  # 该时段的能量吞吐
                'state_of_energy_kwh': round(available_capacity * soc / 100, 2),  # 当前储能能量
            }
            metrics.append(metric)

        current_time += timedelta(minutes=interval_minutes)

    return pd.DataFrame(metrics)


def generate_alarm_data(station_ids, start_date, days=30):
    """生成告警数据 - 增加电池健康相关告警"""
    alarms = []
    alarm_codes = {
        'HIGH_TEMP': ('电池高温', 'CRITICAL'),
        'LOW_SOC': ('SOC过低', 'WARNING'),
        'HIGH_SOC': ('SOC过高', 'WARNING'),
        'POWER_OVER': ('功率超限', 'CRITICAL'),
        'VOLTAGE_ABNORMAL': ('电压异常', 'WARNING'),
        'COMM_FAIL': ('通信中断', 'WARNING'),
        'LOW_SOH': ('健康状态低', 'WARNING'),
        'HIGH_C_RATE': ('充放电倍率过高', 'WARNING'),
        'OVER_DOD': ('放电深度超限', 'WARNING'),
        'SYSTEM_OK': ('系统正常', 'INFO')
    }

    # 为每个电站生成一些告警
    for station_id in station_ids:
        # 每月每个电站平均5-12个告警
        num_alarms = random.randint(5, 12)
        for _ in range(num_alarms):
            alarm_time = fake.date_time_between_dates(
                datetime_start=start_date,
                datetime_end=start_date + timedelta(days=days)
            )

            # 根据告警类型设置不同的概率
            alarm_weights = [3, 2, 2, 2, 2, 1, 1, 1, 1, 5]  # 系统正常告警权重更高
            alarm_code, (description, level) = random.choices(
                list(alarm_codes.items()),
                weights=alarm_weights
            )[0]

            alarm = {
                'alarm_id': f'ALM{len(alarms) + 1:06d}',
                'timestamp': alarm_time,
                'station_id': station_id,
                'alarm_code': alarm_code,
                'alarm_level': level,
                'alarm_description': description,
                'resolved': random.choice([True, False])
            }
            alarms.append(alarm)

    return pd.DataFrame(alarms)


def save_to_database(db_path, data_dict):
    """将数据字典保存到SQLite数据库"""
    conn = sqlite3.connect(db_path)

    for table_name, df in data_dict.items():
        df.to_sql(table_name, conn, if_exists='replace', index=False)

        # 为常用查询字段创建索引
        if 'timestamp' in df.columns:
            conn.execute(f'CREATE INDEX IF NOT EXISTS idx_{table_name}_timestamp ON {table_name}(timestamp)')
        if 'station_id' in df.columns:
            conn.execute(f'CREATE INDEX IF NOT EXISTS idx_{table_name}_station ON {table_name}(station_id)')

    conn.commit()
    conn.close()
    print(f"数据已保存到数据库: {db_path}")


def generate_battery_parameters_report(station_info_df):
    """生成电池参数统计报告"""
    print("\n" + "=" * 60)
    print("电池核心参数统计报告")
    print("=" * 60)

    # 基本统计
    print(f"电站数量: {len(station_info_df)}")
    print(f"电池类型分布:")
    print(station_info_df['battery_type'].value_counts())

    # 核心参数统计
    numeric_columns = [
        'rated_capacity_kwh', 'rated_voltage_v', 'max_power_kw',
        'c_rate_charge', 'c_rate_discharge', 'dod_max_percent',
        'initial_soh_percent', 'cycle_life_expected', 'calendar_life_years'
    ]

    for col in numeric_columns:
        if col in station_info_df.columns:
            print(f"\n{col}:")
            print(f"  最小值: {station_info_df[col].min():.2f}")
            print(f"  最大值: {station_info_df[col].max():.2f}")
            print(f"  平均值: {station_info_df[col].mean():.2f}")
            print(f"  标准差: {station_info_df[col].std():.2f}")


def main():
    """生成数据的主函数"""
    # 初始化
    global fake
    fake = Faker('zh_CN')
    create_directories()

    print("开始生成储能电站模拟数据...")
    start_date = datetime(2024, 1, 1)

    # 1. 生成电站静态信息
    print("生成电站静态信息...")
    station_info_df = generate_station_info(5)
    station_ids = station_info_df['station_id'].tolist()

    # 2. 生成电池参数报告
    generate_battery_parameters_report(station_info_df)

    # 3. 生成运行数据
    print("\n生成运行指标数据...")
    metrics_df = generate_station_metrics(station_info_df, start_date, days=30, interval_minutes=15)

    # 4. 生成告警数据
    print("生成告警数据...")
    alarm_df = generate_alarm_data(station_ids, start_date, days=30)

    # 保存数据
    data_dict = {
        'station_info': station_info_df,
        'station_metrics': metrics_df,
        'alarm_data': alarm_df
    }

    # 保存到数据库
    save_to_database('energy_storage.db', data_dict)

    # 保存为CSV文件
    for table_name, df in data_dict.items():
        csv_path = f'outputs/raw_data/{table_name}.csv'
        df.to_csv(csv_path, index=False, encoding='utf-8-sig')
        print(f"CSV文件已保存: {csv_path}")

    # 数据统计
    print(f"\n数据生成完成!")
    print(f"- 电站数量: {len(station_info_df)}")
    print(f"- 运行记录数: {len(metrics_df)}")
    print(f"- 告警记录数: {len(alarm_df)}")
    print(f"- 数据时间范围: {metrics_df['timestamp'].min()} 到 {metrics_df['timestamp'].max()}")


if __name__ == "__main__":
    main()