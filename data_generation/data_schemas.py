"""
储能电站数据表结构定义
这个文件定义了所有数据表的字段结构、数据类型和业务含义
"""

# 电站静态信息表结构
STATION_INFO_SCHEMA = {
    "table_name": "station_info",
    "description": "储能电站静态基本信息表",
    "columns": {
        "station_id": {
            "dtype": "VARCHAR(20)",
            "python_type": str,
            "description": "电站唯一标识",
            "constraints": "PRIMARY KEY, NOT NULL"
        },
        "station_name": {
            "dtype": "VARCHAR(50)",
            "python_type": str,
            "description": "电站名称",
            "constraints": "NOT NULL"
        },
        "location": {
            "dtype": "VARCHAR(50)",
            "python_type": str,
            "description": "电站地理位置",
            "constraints": "NOT NULL"
        },
        "installed_date": {
            "dtype": "DATE",
            "python_type": "datetime.date",
            "description": "安装投运日期",
            "constraints": "NOT NULL"
        },
        "rated_capacity_kwh": {
            "dtype": "DECIMAL(10,2)",
            "python_type": float,
            "description": "额定容量（千瓦时）",
            "constraints": "NOT NULL, CHECK(rated_capacity_kwh > 0)",
            "unit": "kWh"
        },
        "rated_voltage_v": {
            "dtype": "DECIMAL(8,2)",
            "python_type": float,
            "description": "额定电压",
            "constraints": "NOT NULL, CHECK(rated_voltage_v > 0)",
            "unit": "V"
        },
        "rated_current_a": {
            "dtype": "DECIMAL(8,2)",
            "python_type": float,
            "description": "额定电流",
            "constraints": "NOT NULL, CHECK(rated_current_a > 0)",
            "unit": "A"
        },
        "max_power_kw": {
            "dtype": "DECIMAL(10,2)",
            "python_type": float,
            "description": "最大功率",
            "constraints": "NOT NULL, CHECK(max_power_kw > 0)",
            "unit": "kW"
        },
        "c_rate_charge": {
            "dtype": "DECIMAL(4,2)",
            "python_type": float,
            "description": "充电倍率（C-rate）",
            "constraints": "NOT NULL, CHECK(c_rate_charge > 0)",
            "unit": "C"
        },
        "c_rate_discharge": {
            "dtype": "DECIMAL(4,2)",
            "python_type": float,
            "description": "放电倍率（C-rate）",
            "constraints": "NOT NULL, CHECK(c_rate_discharge > 0)",
            "unit": "C"
        },
        "dod_max_percent": {
            "dtype": "DECIMAL(5,2)",
            "python_type": float,
            "description": "最大放电深度",
            "constraints": "NOT NULL, CHECK(dod_max_percent BETWEEN 0 AND 100)",
            "unit": "%"
        },
        "battery_type": {
            "dtype": "VARCHAR(20)",
            "python_type": str,
            "description": "电池类型（LFP=磷酸铁锂, NMC=三元锂, LTO=钛酸锂）",
            "constraints": "NOT NULL"
        },
        "initial_soh_percent": {
            "dtype": "DECIMAL(5,2)",
            "python_type": float,
            "description": "初始健康状态",
            "constraints": "NOT NULL, CHECK(initial_soh_percent BETWEEN 80 AND 100)",
            "unit": "%"
        },
        "cycle_life_expected": {
            "dtype": "INTEGER",
            "python_type": int,
            "description": "预期循环寿命",
            "constraints": "NOT NULL, CHECK(cycle_life_expected > 0)",
            "unit": "次"
        },
        "calendar_life_years": {
            "dtype": "INTEGER",
            "python_type": int,
            "description": "预期日历寿命",
            "constraints": "NOT NULL, CHECK(calendar_life_years > 0)",
            "unit": "年"
        }
    },
    "indexes": [
        "station_id"
    ]
}

# 电站运行指标表结构
STATION_METRICS_SCHEMA = {
    "table_name": "station_metrics",
    "description": "储能电站实时运行指标数据表",
    "columns": {
        "timestamp": {
            "dtype": "DATETIME",
            "python_type": "datetime.datetime",
            "description": "数据时间戳",
            "constraints": "NOT NULL"
        },
        "station_id": {
            "dtype": "VARCHAR(20)",
            "python_type": str,
            "description": "电站唯一标识",
            "constraints": "NOT NULL, FOREIGN KEY REFERENCES station_info(station_id)"
        },
        # 核心电池状态参数
        "soc_percent": {
            "dtype": "DECIMAL(5,2)",
            "python_type": float,
            "description": "电池荷电状态（State of Charge）",
            "constraints": "CHECK(soc_percent BETWEEN 0 AND 100)",
            "unit": "%",
            "business_rule": "反映电池剩余电量，0%为完全放电，100%为完全充电"
        },
        "soh_percent": {
            "dtype": "DECIMAL(5,2)",
            "python_type": float,
            "description": "电池健康状态（State of Health）",
            "constraints": "CHECK(soh_percent BETWEEN 0 AND 100)",
            "unit": "%",
            "business_rule": "反映电池健康程度，新电池为100%，随使用衰减"
        },
        "dod_percent": {
            "dtype": "DECIMAL(5,2)",
            "python_type": float,
            "description": "放电深度（Depth of Discharge）",
            "constraints": "CHECK(dod_percent BETWEEN 0 AND 100)",
            "unit": "%",
            "business_rule": "DOD = 100 - SOC，反映电池放电程度"
        },
        "available_capacity_kwh": {
            "dtype": "DECIMAL(10,2)",
            "python_type": float,
            "description": "可用容量（考虑SOH衰减）",
            "constraints": "CHECK(available_capacity_kwh >= 0)",
            "unit": "kWh",
            "business_rule": "可用容量 = 额定容量 × SOH%"
        },

        # 电气参数
        "power_kw": {
            "dtype": "DECIMAL(10,2)",
            "python_type": float,
            "description": "瞬时功率（正值为放电，负值为充电）",
            "constraints": "NOT NULL",
            "unit": "kW",
            "business_rule": "功率>0:放电, 功率<0:充电, 功率=0:待机"
        },
        "voltage_v": {
            "dtype": "DECIMAL(8,2)",
            "python_type": float,
            "description": "系统电压",
            "constraints": "CHECK(voltage_v > 0)",
            "unit": "V"
        },
        "current_a": {
            "dtype": "DECIMAL(8,2)",
            "python_type": float,
            "description": "系统电流（符号与功率一致）",
            "constraints": "NOT NULL",
            "unit": "A"
        },
        "c_rate": {
            "dtype": "DECIMAL(6,3)",
            "python_type": float,
            "description": "实时充放电倍率",
            "constraints": "CHECK(c_rate >= 0)",
            "unit": "C",
            "business_rule": "C-rate = |功率| / 额定容量"
        },

        # 热管理参数
        "temperature_c": {
            "dtype": "DECIMAL(5,2)",
            "python_type": float,
            "description": "电池温度",
            "constraints": "CHECK(temperature_c BETWEEN -20 AND 60)",
            "unit": "°C"
        },

        # 性能参数
        "efficiency": {
            "dtype": "DECIMAL(5,4)",
            "python_type": float,
            "description": "充放电效率",
            "constraints": "CHECK(efficiency BETWEEN 0.8 AND 1.0)",
            "business_rule": "能量输出/能量输入，反映系统能量转换效率"
        },
        "cumulative_cycles": {
            "dtype": "DECIMAL(8,2)",
            "python_type": float,
            "description": "累计循环次数",
            "constraints": "CHECK(cumulative_cycles >= 0)",
            "unit": "次",
            "business_rule": "完整充放电循环计数，用于寿命预测"
        },

        # 派生参数
        "energy_throughput_kwh": {
            "dtype": "DECIMAL(8,4)",
            "python_type": float,
            "description": "能量吞吐量（该时段的充放电能量）",
            "constraints": "CHECK(energy_throughput_kwh >= 0)",
            "unit": "kWh",
            "business_rule": "能量吞吐 = |功率| × 时间间隔"
        },
        "state_of_energy_kwh": {
            "dtype": "DECIMAL(10,2)",
            "python_type": float,
            "description": "当前储能能量",
            "constraints": "CHECK(state_of_energy_kwh >= 0)",
            "unit": "kWh",
            "business_rule": "当前储能 = 可用容量 × SOC%"
        }
    },
    "indexes": [
        "timestamp",
        "station_id",
        "(timestamp, station_id)"
    ],
    "primary_key": ["timestamp", "station_id"]
}

# 告警数据表结构
ALARM_DATA_SCHEMA = {
    "table_name": "alarm_data",
    "description": "储能电站告警事件记录表",
    "columns": {
        "alarm_id": {
            "dtype": "VARCHAR(50)",
            "python_type": str,
            "description": "告警唯一标识",
            "constraints": "PRIMARY KEY, NOT NULL"
        },
        "timestamp": {
            "dtype": "DATETIME",
            "python_type": "datetime.datetime",
            "description": "告警发生时间",
            "constraints": "NOT NULL"
        },
        "station_id": {
            "dtype": "VARCHAR(20)",
            "python_type": str,
            "description": "电站唯一标识",
            "constraints": "NOT NULL, FOREIGN KEY REFERENCES station_info(station_id)"
        },
        "alarm_code": {
            "dtype": "VARCHAR(20)",
            "python_type": str,
            "description": "告警代码",
            "constraints": "NOT NULL"
        },
        "alarm_level": {
            "dtype": "VARCHAR(10)",
            "python_type": str,
            "description": "告警级别（CRITICAL-严重, WARNING-警告, INFO-信息）",
            "constraints": "NOT NULL"
        },
        "alarm_description": {
            "dtype": "VARCHAR(200)",
            "python_type": str,
            "description": "告警描述",
            "constraints": "NOT NULL"
        },
        "resolved": {
            "dtype": "BOOLEAN",
            "python_type": bool,
            "description": "是否已解决",
            "constraints": "NOT NULL",
            "business_rule": "TRUE:告警已处理, FALSE:告警未处理"
        }
    },
    "indexes": [
        "timestamp",
        "station_id",
        "alarm_level",
        "resolved"
    ]
}

# 告警代码字典
ALARM_CODES = {
    "HIGH_TEMP": {
        "description": "电池高温",
        "level": "CRITICAL",
        "threshold": "温度 > 45°C",
        "impact": "可能造成电池热失控，需要立即处理"
    },
    "LOW_SOC": {
        "description": "SOC过低",
        "level": "WARNING",
        "threshold": "SOC < 15%",
        "impact": "影响电池寿命，建议充电"
    },
    "HIGH_SOC": {
        "description": "SOC过高",
        "level": "WARNING",
        "threshold": "SOC > 95%",
        "impact": "长期满电状态影响电池寿命"
    },
    "POWER_OVER": {
        "description": "功率超限",
        "level": "CRITICAL",
        "threshold": "|功率| > 最大功率",
        "impact": "可能损坏变流器设备"
    },
    "VOLTAGE_ABNORMAL": {
        "description": "电压异常",
        "level": "WARNING",
        "threshold": "电压超出额定值±10%",
        "impact": "可能影响系统稳定性"
    },
    "COMM_FAIL": {
        "description": "通信中断",
        "level": "WARNING",
        "threshold": "通信中断超过5分钟",
        "impact": "无法远程监控，需要现场检查"
    },
    "LOW_SOH": {
        "description": "健康状态低",
        "level": "WARNING",
        "threshold": "SOH < 85%",
        "impact": "电池容量衰减严重，建议评估更换"
    },
    "HIGH_C_RATE": {
        "description": "充放电倍率过高",
        "level": "WARNING",
        "threshold": "C-rate > 2C",
        "impact": "大倍率充放电影响电池寿命"
    },
    "OVER_DOD": {
        "description": "放电深度超限",
        "level": "WARNING",
        "threshold": "DOD > 最大放电深度",
        "impact": "过度放电影响电池寿命"
    },
    "SYSTEM_OK": {
        "description": "系统正常",
        "level": "INFO",
        "threshold": "系统恢复正常",
        "impact": "无影响，信息类告警"
    }
}


def get_table_schema(table_name):
    """根据表名获取表结构"""
    schemas = {
        "station_info": STATION_INFO_SCHEMA,
        "station_metrics": STATION_METRICS_SCHEMA,
        "alarm_data": ALARM_DATA_SCHEMA
    }
    return schemas.get(table_name)


def get_all_schemas():
    """获取所有表结构"""
    return {
        "station_info": STATION_INFO_SCHEMA,
        "station_metrics": STATION_METRICS_SCHEMA,
        "alarm_data": ALARM_DATA_SCHEMA
    }


def generate_sql_create_table(schema):
    """根据模式生成SQL建表语句"""
    table_name = schema["table_name"]
    columns = []

    for col_name, col_def in schema["columns"].items():
        col_line = f"    {col_name} {col_def['dtype']}"
        if "constraints" in col_def:
            col_line += f" {col_def['constraints']}"
        columns.append(col_line)

    create_sql = f"CREATE TABLE {table_name} (\n"
    create_sql += ",\n".join(columns)
    create_sql += "\n);"

    # 添加索引
    if "indexes" in schema:
        for index in schema["indexes"]:
            if isinstance(index, tuple):
                index_name = f"idx_{table_name}_{'_'.join(index)}"
                index_cols = ", ".join(index)
            else:
                index_name = f"idx_{table_name}_{index}"
                index_cols = index
            create_sql += f"\nCREATE INDEX {index_name} ON {table_name}({index_cols});"

    return create_sql


def validate_dataframe_structure(df, table_name):
    """验证DataFrame结构是否符合表模式定义"""
    schema = get_table_schema(table_name)
    if not schema:
        raise ValueError(f"未知表名: {table_name}")

    expected_columns = set(schema["columns"].keys())
    actual_columns = set(df.columns)

    missing_columns = expected_columns - actual_columns
    extra_columns = actual_columns - expected_columns

    validation_result = {
        "is_valid": len(missing_columns) == 0 and len(extra_columns) == 0,
        "missing_columns": list(missing_columns),
        "extra_columns": list(extra_columns),
        "expected_columns": list(expected_columns),
        "actual_columns": list(actual_columns)
    }

    return validation_result


def print_schema_documentation():
    """打印模式文档"""
    print("=" * 80)
    print("储能电站数据表结构文档")
    print("=" * 80)

    schemas = get_all_schemas()
    for table_name, schema in schemas.items():
        print(f"\n{table_name.upper()} - {schema['description']}")
        print("-" * 60)

        for col_name, col_def in schema["columns"].items():
            print(f"  {col_name}:")
            print(f"    类型: {col_def['dtype']} ({col_def['python_type']})")
            print(f"    描述: {col_def['description']}")
            if "unit" in col_def:
                print(f"    单位: {col_def['unit']}")
            if "business_rule" in col_def:
                print(f"    业务规则: {col_def['business_rule']}")
            print()


if __name__ == "__main__":
    # 当直接运行此文件时，打印文档和建表SQL
    print_schema_documentation()

    print("\n" + "=" * 80)
    print("SQL建表语句")
    print("=" * 80)

    schemas = get_all_schemas()
    for table_name, schema in schemas.items():
        print(f"\n-- 创建表: {table_name}")
        print(generate_sql_create_table(schema))