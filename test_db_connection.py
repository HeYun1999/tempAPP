#!/usr/bin/env python3
import psycopg2
import json
import os

def read_config(config_path='config.json'):
    """读取配置文件"""
    if os.path.exists(config_path):
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"读取配置文件失败: {e}")
    # 默认配置
    return {
        "database": {
            "host": "localhost",
            "port": "3307",
            "database": "mqtt_data",
            "user": "heyun",
            "password": "hy123456"
        }
    }

def test_db_connection(config):
    """测试数据库连接"""
    db_config = config.get("database", {})
    host = db_config.get("host", "localhost")
    port = db_config.get("port", "3307")
    database = db_config.get("database", "mqtt_data")
    user = db_config.get("user", "heyun")
    password = db_config.get("password", "hy123456")

    print(f"尝试连接到数据库: host={host}, port={port}, database={database}, user={user}")

    try:
        conn = psycopg2.connect(
            host=host,
            port=port,
            database=database,
            user=user,
            password=password
        )
        print("成功连接到数据库!")
        print("数据库连接测试通过。")

        # 执行简单查询以验证连接
        cursor = conn.cursor()
        cursor.execute("SELECT version();")
        version = cursor.fetchone()[0]
        print(f"数据库版本: {version}")

        cursor.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public';")
        tables = cursor.fetchall()
        print("公共模式下的表:")
        for table in tables:
            print(f"  - {table[0]}")

        conn.close()
        return True
    except Exception as e:
        print(f"数据库连接失败: {e}")
        return False


def main():
    print("数据库连接测试工具")
    print("==================")

    # 读取配置文件
    config = read_config()

    # 测试连接
    success = test_db_connection(config)

    if not success:
        print("\n故障排除指南:")
        print("1. 确保TimescaleDB/PostgreSQL服务正在运行")
        print("   - Windows: 打开服务管理器，检查PostgreSQL服务状态")
        print("   - Linux: 运行 'systemctl status postgresql' 命令")
        print("2. 检查数据库端口是否正确")
        print("   - 默认端口是5432，但您的配置使用的是3307")
        print("   - 检查postgresql.conf文件中的port设置")
        print("3. 确保数据库允许远程连接")
        print("   - 检查pg_hba.conf文件，确保允许来自localhost的连接")
        print("4. 检查防火墙设置")
        print("   - 确保端口3307已开放")
        print("5. 验证数据库凭据是否正确")
        print("   - 确认用户名和密码是否正确")
        print("   - 确认数据库名称是否存在")
        print("6. 尝试使用pgAdmin或其他工具连接数据库")
        print("   - 如果其他工具也无法连接，问题可能出在数据库配置上")
        print("   - 如果其他工具可以连接，问题可能出在Python环境或psycopg2库上")


if __name__ == "__main__":
    main()