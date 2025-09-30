#!/usr/bin/env python3
import psycopg2
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import pandas as pd
from datetime import datetime, timedelta
import argparse
import os
import json

# 设置中文字体支持
plt.rcParams["font.family"] = ["SimHei", "WenQuanYi Micro Hei", "Heiti TC"]
plt.rcParams['axes.unicode_minus'] = False  # 解决负号显示问题

# 读取配置文件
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

# 创建默认配置文件
def create_default_config(config_path='config.json'):
    """创建默认配置文件"""
    if not os.path.exists(config_path):
        default_config = {
            "database": {
                "host": "localhost",
                "port": "3307",
                "database": "mqtt_data",
                "user": "heyun",
                "password": "hy123456"
            }
        }
        try:
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(default_config, f, ensure_ascii=False, indent=4)
            print(f"已创建默认配置文件: {config_path}")
            print("请根据您的实际环境修改配置文件中的数据库连接参数")
        except Exception as e:
            print(f"创建配置文件失败: {e}")
    return read_config(config_path)

class TemperatureVisualizer:
    def __init__(self, config):
        """初始化数据库连接"""
        db_config = config.get("database", {})
        self.host = db_config.get("host", "localhost")
        self.port = db_config.get("port", "3307")
        self.database = db_config.get("database", "mqtt_data")
        self.user = db_config.get("user", "heyun")
        self.password = db_config.get("password", "hy123456")
        self.conn = None
        self.connected = False
        self.connect_to_db()

    def connect_to_db(self):
        """连接到数据库"""
        try:
            self.conn = psycopg2.connect(
                host=self.host,
                port=self.port,
                database=self.database,
                user=self.user,
                password=self.password
            )
            print("成功连接到数据库")
            self.connected = True
        except Exception as e:
            print(f"数据库连接失败: {e}")
            print("请检查数据库是否运行，以及配置文件中的连接参数是否正确")
            self.connected = False

    def is_connected(self):
        """检查是否连接成功"""
        return self.connected

    def get_all_devices(self):
        """获取所有设备名称"""
        if not self.connected:
            if not self.connect_to_db():
                return []

        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT DISTINCT device_name FROM sensor_data ORDER BY device_name")
            devices = [row[0] for row in cursor.fetchall()]
            return devices
        except Exception as e:
            print(f"获取设备列表失败: {e}")
            return []

    def get_all_devices(self):
        """获取所有设备名称"""
        if not self.conn:
            self.connect_to_db()

        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT DISTINCT device_name FROM sensor_data ORDER BY device_name")
            devices = [row[0] for row in cursor.fetchall()]
            return devices
        except Exception as e:
            print(f"获取设备列表失败: {e}")
            return []

    def get_temperature_data(self, device_name=None, start_time=None, end_time=None):
        """获取温度数据"""
        if not self.conn:
            self.connect_to_db()

        try:
            cursor = self.conn.cursor()
            query = """SELECT device_name, temperature, insertion_time
                       FROM sensor_data
                       WHERE 1=1"""
            params = []

            if device_name:
                query += " AND device_name = %s"
                params.append(device_name)

            if start_time:
                query += " AND insertion_time >= %s"
                params.append(start_time)

            if end_time:
                query += " AND insertion_time <= %s"
                params.append(end_time)

            query += " ORDER BY insertion_time ASC"
            cursor.execute(query, params)
            data = cursor.fetchall()

            # 转换为DataFrame
            df = pd.DataFrame(data, columns=['device_name', 'temperature', 'insertion_time'])
            return df
        except Exception as e:
            print(f"查询数据失败: {e}")
            return pd.DataFrame()

    def plot_temperature_curve(self, df, device_name=None, save_path=None, save_stats=None):
        """绘制温度随时间变化的曲线"""
        if df.empty:
            print("没有数据可绘制")
            return

        # 设置中文字体 - 优先使用Windows系统常见字体
        plt.rcParams["font.family"] = ["SimHei", "Microsoft YaHei", "Microsoft YaHei UI", "SimSun", "KaiTi", "FangSong"]
        # 解决负号显示问题
        plt.rcParams["axes.unicode_minus"] = False

        # 计算统计信息
        stats = {}
        if df['device_name'].nunique() > 1:
            for device in df['device_name'].unique():
                device_df = df[df['device_name'] == device]
                stats[device] = {
                    'max': device_df['temperature'].max(),
                    'min': device_df['temperature'].min(),
                    'avg': device_df['temperature'].mean(),
                    'count': len(device_df),
                    'start_time': device_df['insertion_time'].min(),
                    'end_time': device_df['insertion_time'].max()
                }
        else:
            device = df['device_name'].iloc[0]
            stats[device] = {
                'max': df['temperature'].max(),
                'min': df['temperature'].min(),
                'avg': df['temperature'].mean(),
                'count': len(df),
                'start_time': df['insertion_time'].min(),
                'end_time': df['insertion_time'].max()
            }

        # 打印统计信息
        print("\n温度统计信息:")
        for device, stat in stats.items():
            print(f"设备 {device}:")
            print(f"  最大值: {stat['max']:.2f}°C")
            print(f"  最小值: {stat['min']:.2f}°C")
            print(f"  平均值: {stat['avg']:.2f}°C")
            print(f"  数据点数量: {stat['count']}")
            print(f"  时间范围: {stat['start_time']} 至 {stat['end_time']}")

        # 保存统计信息到文件
        if save_stats:
            try:
                with open(save_stats, 'w', encoding='utf-8') as f:
                    f.write("温度统计信息\n")
                    f.write("==============\n")
                    for device, stat in stats.items():
                        f.write(f"设备 {device}:\n")
                        f.write(f"  最大值: {stat['max']:.2f}°C\n")
                        f.write(f"  最小值: {stat['min']:.2f}°C\n")
                        f.write(f"  平均值: {stat['avg']:.2f}°C\n")
                        f.write(f"  数据点数量: {stat['count']}\n")
                        f.write(f"  时间范围: {stat['start_time']} 至 {stat['end_time']}\n\n")
                print(f"统计信息已保存到: {save_stats}")
            except Exception as e:
                print(f"保存统计信息失败: {e}")

        plt.figure(figsize=(12, 6))

        # 如果有多个设备，为每个设备绘制单独的曲线
        if df['device_name'].nunique() > 1:
            for device in df['device_name'].unique():
                device_df = df[df['device_name'] == device]
                plt.plot(device_df['insertion_time'], device_df['temperature'], marker='o', linestyle='-', label=device)
            plt.title('多个设备温度随时间变化曲线')
        else:
            # 单个设备
            device = df['device_name'].iloc[0]
            plt.plot(df['insertion_time'], df['temperature'], marker='o', linestyle='-', color='blue', label=device)
            plt.title(f'{device}温度随时间变化曲线')

        plt.xlabel('时间')
        plt.ylabel('温度 (℃)')
        plt.grid(True, linestyle='--', alpha=0.7)
        # 只有当有标签时才显示图例
        if len(plt.gca().get_legend_handles_labels()[0]) > 0:
            plt.legend()

        # 设置x轴时间格式
        plt.gca().xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d %H:%M:%S'))
        plt.gcf().autofmt_xdate()  # 自动调整日期标签角度

        if save_path:
            # 确保目录存在
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"图表已保存到: {save_path}")

        plt.tight_layout()
        plt.show()

    def close(self):
        """关闭数据库连接"""
        if self.conn:
            self.conn.close()
            print("数据库连接已关闭")


def main():
    parser = argparse.ArgumentParser(description='设备温度数据可视化工具')
    parser.add_argument('-d', '--device', help='设备名称，不指定则显示所有设备')
    parser.add_argument('-s', '--start', help='开始时间 (格式: YYYY-MM-DD HH:MM:SS)')
    parser.add_argument('-e', '--end', help='结束时间 (格式: YYYY-MM-DD HH:MM:SS)')
    parser.add_argument('-o', '--output', help='图表保存路径')
    parser.add_argument('-t', '--stats', help='统计信息保存路径')
    parser.add_argument('-c', '--config', help='配置文件路径', default='config.json')
    args = parser.parse_args()

    # 读取或创建配置文件
    config = create_default_config(args.config)

    # 解析时间参数
    start_time = None
    end_time = None
    if args.start:
        try:
            start_time = datetime.strptime(args.start, '%Y-%m-%d %H:%M:%S')
        except ValueError:
            print("开始时间格式错误，请使用YYYY-MM-DD HH:MM:SS格式")
            return
    if args.end:
        try:
            end_time = datetime.strptime(args.end, '%Y-%m-%d %H:%M:%S')
        except ValueError:
            print("结束时间格式错误，请使用YYYY-MM-DD HH:MM:SS格式")
            return

    # 如果没有通过命令行参数指定时间范围，提供交互式选择
    if not args.start or not args.end:
        print("\n请选择时间范围:")
        print("1. 最近24小时")
        print("2. 今天")
        print("3. 昨天")
        print("4. 过去7天")
        print("5. 过去30天")
        print("6. 自定义时间范围")
        try:
            time_choice = int(input("请选择时间范围 [1-6]: "))
            today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            if time_choice == 1:
                start_time = datetime.now() - timedelta(days=1)
                end_time = datetime.now()
            elif time_choice == 2:
                start_time = today
                end_time = datetime.now()
            elif time_choice == 3:
                start_time = today - timedelta(days=1)
                end_time = today
            elif time_choice == 4:
                start_time = datetime.now() - timedelta(days=7)
                end_time = datetime.now()
            elif time_choice == 5:
                start_time = datetime.now() - timedelta(days=30)
                end_time = datetime.now()
            elif time_choice == 6:
                start_str = input("请输入开始时间 (YYYY-MM-DD HH:MM:SS): ")
                end_str = input("请输入结束时间 (YYYY-MM-DD HH:MM:SS): ")
                try:
                    start_time = datetime.strptime(start_str, '%Y-%m-%d %H:%M:%S')
                    end_time = datetime.strptime(end_str, '%Y-%m-%d %H:%M:%S')
                except ValueError:
                    print("时间格式错误，请使用YYYY-MM-DD HH:MM:SS格式")
                    return
            else:
                print("无效的选择，默认使用最近24小时")
                start_time = datetime.now() - timedelta(days=1)
                end_time = datetime.now()
        except ValueError:
            print("请输入有效的数字，默认使用最近24小时")
            start_time = datetime.now() - timedelta(days=1)
            end_time = datetime.now()
    else:
        # 确保开始时间早于结束时间
        if start_time > end_time:
            print("开始时间不能晚于结束时间")
            return

    # 创建可视化实例
    visualizer = TemperatureVisualizer(config)

    # 检查连接状态
    if not visualizer.is_connected():
        print("无法连接到数据库，程序退出")
        return

    # 如果没有指定设备，显示所有可用设备
    if not args.device:
        devices = visualizer.get_all_devices()
        if not devices:
            print("没有找到任何设备数据")
            visualizer.close()
            return

        print("可用设备列表:")
        for i, device in enumerate(devices, 1):
            print(f"{i}. {device}")

        # 让用户选择设备
        try:
            choice = int(input("请选择要查看的设备编号 (输入0查看所有设备): "))
            if choice == 0:
                device_name = None
            elif 1 <= choice <= len(devices):
                device_name = devices[choice-1]
            else:
                print("无效的选择")
                visualizer.close()
                return
        except ValueError:
            print("请输入有效的数字")
            visualizer.close()
            return
    else:
        device_name = args.device

    # 获取数据
    print(f"正在获取{'所有设备' if not device_name else device_name}的温度数据...")
    df = visualizer.get_temperature_data(device_name, start_time, end_time)

    # 绘制图表
    visualizer.plot_temperature_curve(df, device_name, args.output, args.stats)

    # 关闭连接
    visualizer.close()


if __name__ == "__main__":
    main()