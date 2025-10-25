# debug_sql_content.py
import os
import re


def debug_sql_content():
    sql_file = 'sql_analysis/energy_storage_analysis.sql'

    print(f"详细检查SQL文件: {sql_file}")
    print(f"文件存在: {os.path.exists(sql_file)}")

    if not os.path.exists(sql_file):
        print("❌ SQL文件不存在")
        return

    # 读取文件内容
    with open(sql_file, 'r', encoding='utf-8') as f:
        content = f.read()

    print(f"文件大小: {len(content)} 字符")

    # 检查文件编码
    print(f"文件编码检查:")
    try:
        with open(sql_file, 'r', encoding='utf-8') as f:
            test_content = f.read()
        print("  ✅ UTF-8 编码正常")
    except UnicodeDecodeError as e:
        print(f"  ❌ 编码问题: {e}")
        # 尝试其他编码
        encodings = ['utf-8-sig', 'gbk', 'latin-1']
        for encoding in encodings:
            try:
                with open(sql_file, 'r', encoding=encoding) as f:
                    test_content = f.read()
                print(f"  ✅ 可用编码: {encoding}")
                break
            except:
                continue

    print(f"\n文件内容预览:")
    print("=" * 80)
    print(content[:1000])  # 显示前1000个字符
    print("=" * 80)

    # 分析内容结构
    print(f"\n内容分析:")
    lines = content.split('\n')
    print(f"总行数: {len(lines)}")

    # 统计不同类型的行
    comment_lines = [line for line in lines if line.strip().startswith('--')]
    empty_lines = [line for line in lines if line.strip() == '']
    code_lines = [line for line in lines if line.strip() and not line.strip().startswith('--')]

    print(f"注释行: {len(comment_lines)}")
    print(f"空行: {len(empty_lines)}")
    print(f"代码行: {len(code_lines)}")

    # 显示前5个代码行
    if code_lines:
        print(f"\n前5个代码行:")
        for i, line in enumerate(code_lines[:5]):
            print(f"  {i + 1}: {line.strip()}")
    else:
        print("❌ 没有找到任何代码行!")

    # 测试解析器
    print(f"\n测试解析器:")
    statements = parse_sql_statements_test(content)
    print(f"解析出的语句数: {len(statements)}")

    if statements:
        print(f"\n前3个解析出的语句:")
        for i, stmt in enumerate(statements[:3]):
            print(f"  {i + 1}: {stmt[:100]}...")
    else:
        print("❌ 解析器没有找到任何语句")


def parse_sql_statements_test(sql_content):
    """测试版本的SQL解析器"""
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


if __name__ == "__main__":
    debug_sql_content()
