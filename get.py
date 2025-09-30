#!/usr/bin/env python3  #
import paho.mqtt.client as mqtt
import json
import binascii
from datetime import datetime
import psycopg2


# 数据库初始化（创建表、启用TimescaleDB扩展、转换为超表）
def init_db():
    try:
        # 连接到TimescaleDB（请替换为你的实际密码）
        conn = psycopg2.connect(
            host="localhost",
            port="3307",
            database="mqtt_data",
            user="heyun",
            password="hy123456"  # 替换为你的数据库密码
        )
        cursor = conn.cursor()
        
        # 创建传感器数据表（包含复合主键，兼容TimescaleDB超表要求）
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sensor_data (
                id SERIAL,
                device_name TEXT,
                temperature REAL,
                battery INTEGER,
                major TEXT,
                minor TEXT,
                mac TEXT,
                rssi INTEGER,
                scan_time TIMESTAMP,
                gateway_time TIMESTAMP,
                insertion_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (id, insertion_time)  -- 复合主键包含分区键
            )
        ''')
        
        # 确保TimescaleDB扩展已启用
        cursor.execute("CREATE EXTENSION IF NOT EXISTS timescaledb;")
        
        # 将表转换为超表（按insertion_time分区，避免重复创建）
        try:
            cursor.execute("""
                SELECT create_hypertable(
                    'sensor_data', 
                    'insertion_time', 
                    if_not_exists => TRUE
                );
            """)
        except psycopg2.Error as e:
            print(f"转换为超表时出错: {e}")
        
        conn.commit()
        print("数据库表初始化成功")
    except Exception as e:
        print(f"数据库初始化失败：{e}")
    finally:
        if 'conn' in locals() and conn:
            conn.close()


# 解析蓝牙数据包HEX格式数据
def parse_ble_hex(hex_str):
    parsed = {}
    try:
        # 设备名：0A09后18个字符（9字节）
        device_name_hex = hex_str[4:22]
        parsed['device_name'] = binascii.unhexlify(device_name_hex).decode('utf-8')

        # 温度：10160318后4个字符（如1847→18.47℃）
        temp_hex = hex_str[30:34]
        temp_int = int(temp_hex[:2], 16)
        temp_dec = int(temp_hex[2:], 16)
        parsed['temperature'] = round(temp_int + temp_dec / 100, 2)

        # 电池电量：温度后2个字符（如3E→62%）
        battery_hex = hex_str[34:36]
        parsed['battery'] = int(battery_hex, 16)

        # major：电池后4个字符
        parsed['major'] = hex_str[36:40]

        # minor：major后4个字符
        parsed['minor'] = hex_str[40:44]

        # MAC地址：minor后12个字符
        parsed['mac'] = hex_str[44:56]

    except Exception as e:
        print(f"蓝牙数据解析失败：{e}，原始HEX：{hex_str}")
        return None
    return parsed


# 十六进制时间戳转换为datetime对象
def hex_time_to_datetime(hex_time):
    try:
        timestamp = int(hex_time, 16)
        return datetime.fromtimestamp(timestamp)
    except Exception as e:
        print(f"时间转换失败：{e}，原始值：{hex_time}")
        return datetime.now()  # 转换失败时使用当前时间


# 将解析后的数据保存到TimescaleDB
def save_to_db(data):
    conn = None
    try:
        # 建立数据库连接
        conn = psycopg2.connect(
            host="localhost",
            port="3307",
            database="mqtt_data",
            user="heyun",
            password="hy123456"  # 替换为你的数据库密码
        )
        cursor = conn.cursor()
        
        # 插入数据的SQL语句
        sql = '''
            INSERT INTO sensor_data (
                device_name, temperature, battery, major, minor, mac, rssi,
                scan_time, gateway_time
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        '''
        
        # 执行插入操作
        cursor.execute(sql, (
            data['device_name'],
            data['temperature'],
            data['battery'],
            data['major'],
            data['minor'],
            data['mac'],
            data['rssi'],
            data['scan_time'],
            data['gateway_time']
        ))
        
        conn.commit()
        print("数据成功存入TimescaleDB")
    except Exception as e:
        if conn:
            conn.rollback()  # 出错时回滚事务
        print(f"数据存储失败：{e}")
    finally:
        if conn:
            conn.close()  # 确保连接关闭


# MQTT连接成功回调函数（使用v2 API避免警告）
def on_connect(client, userdata, flags, rc, properties=None):
    print(f"MQTT连接成功，状态码：{rc}")
    client.subscribe("T10/temp")  # 订阅目标MQTT主题


# MQTT消息接收回调函数（使用v2 API避免警告）
def on_message(client, userdata, msg, properties=None):
    print(f"收到消息：{msg.topic} -> {msg.payload.decode('utf-8')}")
    payload = msg.payload.decode('utf-8')

    try:
        # 解析JSON格式的消息体
        data = json.loads(payload)
        gateway_time_hex = data.get('time', '')
        gateway_time = hex_time_to_datetime(gateway_time_hex)

        # 提取设备列表
        devices = data.get('devices', [])

        # 过滤空设备列表的消息
        if not devices:
            print("devices列表为空，过滤该消息")
            return

        # 处理每个设备的数据
        for device in devices:
            # 设备数据格式：[状态, 扫描时间(hex), 设备标识, 信号强度, 蓝牙HEX]
            status, scan_time_hex, device_id, rssi, ble_hex = device
            scan_time = hex_time_to_datetime(scan_time_hex)

            # 解析蓝牙HEX数据
            ble_parsed = parse_ble_hex(ble_hex)
            if not ble_parsed:
                continue  # 解析失败则跳过该设备

            # 整合所有数据
            sensor_data = {
                'device_name': ble_parsed['device_name'],
                'temperature': ble_parsed['temperature'],
                'battery': ble_parsed['battery'],
                'major': ble_parsed['major'],
                'minor': ble_parsed['minor'],
                'mac': ble_parsed['mac'],
                'rssi': rssi,
                'scan_time': scan_time,
                'gateway_time': gateway_time
            }
            print(f"解析后的数据：{sensor_data}")
            
            # 存储到数据库
            save_to_db(sensor_data)

    except Exception as e:
        print(f"消息处理失败：{e}")


# 主程序入口
if __name__ == '__main__':
    # 初始化数据库表结构
    init_db()

    # 创建MQTT客户端（指定v2 API版本避免警告）
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect  # 绑定连接回调
    client.on_message = on_message  # 绑定消息回调

    # 连接本地MQTT服务器（默认端口1883）
    client.connect("localhost", 1883, 60)

    # 持续运行MQTT客户端以接收消息
    client.loop_forever()
