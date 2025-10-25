"""
储能电站数据分析项目 - 主执行文件
协调数据生成、清洗、分析和可视化流程
"""

import os
import sys
from data_generation.generate_data import main as generate_data_main
from data_processing.data_cleaning import EnergyStorageDataCleaner, generate_data_quality_report
from data_processing.data_validation import generate_analysis_report


def setup_environment():
    """设置项目环境"""
    print("=== 储能电站数据分析项目 ===")

    # 创建必要的目录
    os.makedirs('outputs/raw_data', exist_ok=True)
    os.makedirs('outputs/cleaned_data', exist_ok=True)
    os.makedirs('outputs/reports', exist_ok=True)

    print("项目环境设置完成")


def run_data_generation():
    """运行数据生成流程"""
    print("\n" + "=" * 50)
    print("步骤 1: 生成模拟数据")
    print("=" * 50)

    try:
        generate_data_main()
        print("✅ 数据生成成功")
        return True
    except Exception as e:
        print(f"❌ 数据生成失败: {e}")
        return False


def run_data_quality_check():
    """运行数据质量检查"""
    print("\n" + "=" * 50)
    print("步骤 2: 数据质量评估")
    print("=" * 50)

    try:
        generate_data_quality_report('energy_storage.db')
        print("✅ 数据质量评估完成")
        return True
    except Exception as e:
        print(f"❌ 数据质量评估失败: {e}")
        return False


def run_data_cleaning():
    """运行数据清洗流程"""
    print("\n" + "=" * 50)
    print("步骤 3: 数据清洗")
    print("=" * 50)

    try:
        # 创建清洗器实例
        cleaner = EnergyStorageDataCleaner('energy_storage.db')

        # 执行完整清洗流程
        cleaned_data = cleaner.clean_all_data()

        # 保存清洗后数据
        cleaner.save_cleaned_data('energy_storage_cleaned.db')

        # 生成并打印清洗报告
        cleaner.print_cleaning_summary()

        print("✅ 数据清洗完成")
        return True
    except Exception as e:
        print(f"❌ 数据清洗失败: {e}")
        return False


def run_data_analysis():
    """运行数据分析"""
    print("\n" + "=" * 50)
    print("步骤 4: 数据分析报告")
    print("=" * 50)

    try:
        generate_analysis_report('energy_storage_cleaned.db')
        print("✅ 数据分析完成")
        return True
    except Exception as e:
        print(f"❌ 数据分析失败: {e}")
        return False


def main():
    """主执行函数"""
    setup_environment()

    # 执行完整流程
    steps = [
        ("数据生成", run_data_generation),
        ("质量检查", run_data_quality_check),
        ("数据清洗", run_data_cleaning),
        ("数据分析", run_data_analysis)
    ]

    successful_steps = []

    for step_name, step_function in steps:
        if step_function():
            successful_steps.append(step_name)
        else:
            print(f"\n⚠️ 流程在 '{step_name}' 步骤中断")
            break

    print("\n" + "=" * 50)
    print("项目执行总结")
    print("=" * 50)
    print(f"成功完成的步骤: {', '.join(successful_steps)}")

    if len(successful_steps) == len(steps):
        print("🎉 所有步骤均成功完成!")
        print("\n生成的文件:")
        print("- energy_storage.db (原始数据)")
        print("- energy_storage_cleaned.db (清洗后数据)")
        print("- outputs/raw_data/ (原始CSV文件)")
        print("- outputs/cleaned_data/ (清洗后CSV文件)")
        print("- outputs/reports/ (分析报告)")
    else:
        print("💡 部分步骤完成，你可以:")
        print("   1. 检查错误信息并修复问题")
        print("   2. 重新运行特定步骤")
        print("   3. 使用清洗后的数据继续分析")


def run_individual_step():
    """运行单个步骤的交互式菜单"""
    print("\n选择要运行的步骤:")
    print("1. 仅生成数据")
    print("2. 仅检查数据质量")
    print("3. 仅清洗数据")
    print("4. 仅分析数据")
    print("5. 运行完整流程")

    choice = input("请输入选择 (1-5): ").strip()

    if choice == "1":
        run_data_generation()
    elif choice == "2":
        run_data_quality_check()
    elif choice == "3":
        run_data_cleaning()
    elif choice == "4":
        run_data_analysis()
    elif choice == "5":
        main()
    else:
        print("无效选择")


if __name__ == "__main__":
    # 检查命令行参数
    if len(sys.argv) > 1:
        if sys.argv[1] == "all":
            main()
        elif sys.argv[1] == "step":
            run_individual_step()
        elif sys.argv[1] == "generate":
            run_data_generation()
        elif sys.argv[1] == "clean":
            run_data_cleaning()
        elif sys.argv[1] == "analyze":
            run_data_analysis()
        else:
            print("用法: python main.py [all|step|generate|clean|analyze]")
    else:
        # 没有参数时显示交互菜单
        run_individual_step()