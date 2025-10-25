"""
执行SQL分析脚本并生成报告 - 完全修复版本
"""

import sqlite3
import pandas as pd
import os
import re
from datetime import datetime


class SQLAnalysisRunner:
    def __init__(self, db_path='energy_storage_cleaned.db'):
        self.db_path = db_path
        self.conn = None
        self.results = {}

    def connect(self):
        """连接数据库"""
        try:
            if not os.path.exists(self.db_path):
                print(f"❌ 数据库文件不存在: {self.db_path}")
                return False

            self.conn = sqlite3.connect(self.db_path)
            print(f"✅ 成功连接到数据库: {self.db_path}")

            # 测试连接
            cursor = self.conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tables = cursor.fetchall()
            print(f"✅ 数据库中有 {len(tables)} 个表: {[t[0] for t in tables]}")

            return True
        except Exception as e:
            print(f"❌ 数据库连接失败: {e}")
            return False

    def parse_sql_statements(self, sql_content):
        """解析SQL语句 - 使用简单可靠的方法"""
        # 移除多行注释
        sql_content = re.sub(r'/\*.*?\*/', '', sql_content, flags=re.DOTALL)

        statements = []
        current_statement = ""

        for line in sql_content.split('\n'):
            line = line.strip()

            # 跳过注释行和空行
            if line.startswith('--') or not line:
                continue

            current_statement += ' ' + line

            # 如果以分号结束，则是一个完整的语句
            if current_statement.rstrip().endswith(';'):
                stmt = current_statement.strip()
                if stmt and not stmt.startswith('--'):
                    statements.append(stmt)
                current_statement = ""

        # 处理最后一个语句（如果没有分号）
        if current_statement.strip() and not current_statement.strip().startswith('--'):
            statements.append(current_statement.strip())

        return statements

    def execute_sql_file(self, sql_file_path):
        """执行SQL文件中的所有查询"""
        print(f"📁 执行SQL文件: {sql_file_path}")

        if not os.path.exists(sql_file_path):
            print(f"❌ SQL文件不存在: {sql_file_path}")
            return False

        try:
            # 使用utf-8编码读取文件
            with open(sql_file_path, 'r', encoding='utf-8') as file:
                sql_content = file.read()

            print(f"📄 读取SQL文件成功，大小: {len(sql_content)} 字符")

            # 解析SQL语句
            statements = self.parse_sql_statements(sql_content)
            print(f"🔍 解析出 {len(statements)} 个SQL语句")

            if len(statements) == 0:
                print("❌ 没有找到有效的SQL语句")
                return False

            executed_count = 0
            select_count = 0

            for i, statement in enumerate(statements, 1):
                statement = statement.strip()
                if not statement:
                    continue

                try:
                    # 识别语句类型
                    stmt_upper = statement.upper()

                    if stmt_upper.startswith(('SELECT', 'WITH')):
                        stmt_type = "SELECT"
                        select_count += 1
                    elif stmt_upper.startswith('CREATE'):
                        stmt_type = "CREATE"
                    else:
                        stmt_type = "OTHER"

                    print(f"\n[{i}/{len(statements)}] {stmt_type}: {statement[:80]}...")

                    if stmt_type == "SELECT":
                        # 查询语句
                        df = pd.read_sql(statement, self.conn)
                        result_key = f"query_{i}"
                        self.results[result_key] = {
                            'sql': statement,
                            'result': df,
                            'row_count': len(df),
                            'type': stmt_type
                        }
                        print(f"   ✅ 返回 {len(df)} 行数据")
                        executed_count += 1

                    elif stmt_type == "CREATE":
                        # DDL语句
                        self.conn.execute(statement)
                        self.conn.commit()
                        result_key = f"ddl_{i}"
                        self.results[result_key] = {
                            'sql': statement,
                            'result': 'CREATED_SUCCESSFULLY',
                            'type': stmt_type
                        }
                        print(f"   ✅ DDL执行成功")
                        executed_count += 1

                    else:
                        print(f"   ⚠️  跳过非查询语句")

                except Exception as e:
                    print(f"   ❌ 执行失败: {e}")
                    self.results[f"error_{i}"] = {
                        'sql': statement,
                        'error': str(e),
                        'type': 'ERROR'
                    }

            print(f"\n📊 执行统计: {executed_count} 个语句成功执行 ({select_count} 个查询)")
            return executed_count > 0

        except Exception as e:
            print(f"❌ 读取SQL文件失败: {e}")
            return False

    def generate_html_report(self, output_path='outputs/reports/sql_analysis_report.html'):
        """生成HTML格式的SQL分析报告"""
        print(f"\n📊 生成HTML报告...")

        # 确保输出目录存在
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        try:
            html_content = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <title>储能电站SQL分析报告</title>
                <meta charset="utf-8">
                <style>
                    body {{ font-family: Arial, sans-serif; margin: 40px; }}
                    .query {{ margin: 20px 0; padding: 15px; border: 1px solid #ddd; border-radius: 5px; }}
                    .sql {{ background: #f5f5f5; padding: 10px; font-family: monospace; white-space: pre-wrap; }}
                    table {{ border-collapse: collapse; width: 100%; margin: 10px 0; font-size: 12px; }}
                    th, td {{ border: 1px solid #ddd; padding: 6px; text-align: left; }}
                    th {{ background-color: #f2f2f2; }}
                    .error {{ color: red; background: #ffeeee; padding: 10px; }}
                    .success {{ color: green; padding: 10px; }}
                    .header {{ background: #e8f4f8; padding: 20px; border-radius: 5px; }}
                    .summary {{ background: #f0f0f0; padding: 15px; margin: 20px 0; }}
                </style>
            </head>
            <body>
                <div class="header">
                    <h1>储能电站SQL分析报告</h1>
                    <p>生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                    <p>数据库: {self.db_path}</p>
                </div>

                <div class="summary">
                    <h3>执行摘要</h3>
                    <p>总语句数: {len(self.results)}</p>
                    <p>成功查询: {len([r for r in self.results.values() if r.get('type') in ['SELECT']])}</p>
                    <p>DDL语句: {len([r for r in self.results.values() if r.get('type') == 'CREATE'])}</p>
                    <p>错误数: {len([r for r in self.results.values() if r.get('type') == 'ERROR'])}</p>
                </div>
            """

            for key, result in self.results.items():
                html_content += f'<div class="query">\n'
                html_content += f'<h3>{key} - {result.get("type", "UNKNOWN")}</h3>\n'
                html_content += f'<div class="sql">{result["sql"]}</div>\n'

                if 'error' in result:
                    html_content += f'<div class="error"><strong>错误:</strong> {result["error"]}</div>\n'
                elif 'result' in result:
                    if isinstance(result['result'], pd.DataFrame):
                        if len(result['result']) > 0:
                            html_content += f'<div class="success"><strong>成功:</strong> 返回 {len(result["result"])} 行数据</div>\n'
                            # 限制显示行数，避免HTML过大
                            display_df = result['result'].head(100)  # 只显示前100行
                            html_content += display_df.to_html(index=False, classes='dataframe', escape=False)
                            if len(result['result']) > 100:
                                html_content += f'<p><em>... 还有 {len(result["result"]) - 100} 行未显示</em></p>'
                        else:
                            html_content += '<div class="success">查询成功，但无数据返回</div>\n'
                    else:
                        html_content += f'<div class="success">{result["result"]}</div>\n'

                html_content += '</div>\n'

            html_content += """
            </body>
            </html>
            """

            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(html_content)

            print(f"✅ HTML报告已生成: {output_path}")
            return True

        except Exception as e:
            print(f"❌ 生成HTML报告失败: {e}")
            return False

    def export_results_to_csv(self, output_dir='outputs/sql_analysis_results'):
        """将查询结果导出为CSV文件"""
        print(f"\n💾 导出CSV结果...")

        try:
            os.makedirs(output_dir, exist_ok=True)
            export_count = 0

            for key, result in self.results.items():
                if ('result' in result and
                        isinstance(result['result'], pd.DataFrame) and
                        len(result['result']) > 0):
                    csv_path = os.path.join(output_dir, f"{key}.csv")
                    result['result'].to_csv(csv_path, index=False, encoding='utf-8-sig')
                    export_count += 1
                    print(f"   ✅ 导出: {csv_path} ({len(result['result'])} 行)")

            if export_count == 0:
                print("   ⚠️  没有可导出的数据")
            else:
                print(f"✅ 共导出 {export_count} 个CSV文件")

            return export_count > 0

        except Exception as e:
            print(f"❌ 导出CSV失败: {e}")
            return False

    def close(self):
        """关闭数据库连接"""
        if self.conn:
            self.conn.close()
            print("✅ 数据库连接已关闭")


def main():
    """主执行函数"""
    print("🚀 开始SQL分析...")

    # 创建分析器实例
    analyzer = SQLAnalysisRunner('energy_storage_cleaned.db')

    try:
        # 连接数据库
        if not analyzer.connect():
            print("❌ 无法连接数据库，停止执行")
            return

        # 执行SQL文件
        if not analyzer.execute_sql_file('sql_analysis/energy_storage_analysis_fixed.sql'):
            print("❌ SQL文件执行失败，停止执行")
            return

        # 生成报告
        analyzer.generate_html_report('outputs/reports/sql_analysis_report.html')

        # 导出CSV结果
        analyzer.export_results_to_csv('outputs/sql_analysis_results')

        print("\n🎉 SQL分析完成!")

    except Exception as e:
        print(f"💥 SQL分析失败: {e}")
    finally:
        analyzer.close()


if __name__ == "__main__":
    main()