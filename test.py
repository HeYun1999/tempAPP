#!/usr/bin/env python3  #
import paho.mqtt.client as mqtt
import json
import binascii
from datetime import datetime
import psycopg2


# 数据库初始化（创建新表或更新现有表）
def init_new_table():
    try:
        # 连接到TimescaleDB
        conn = psycopg2.connect(
            host="localhost",
            port="3307",
            database="mqtt_data",
            user="heyun",
            password="hy123456"  # 替换为你的数据库密码
        )
        cursor = conn.cursor()
        
        # 创建新表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS gateway_sensor_data (
                id SERIAL,
                gateway_mac TEXT,
                gateway_battery INTEGER,
                gateway_time TIMESTAMP,
                device_mac TEXT,
                device_rssi INTEGER,
                temperature REAL,
                battery_level INTEGER, -- 添加电量字段
                scan_time TIMESTAMP,
                insertion_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (id, insertion_time)
            )
        ''')
        
        # 检查并添加缺失的battery_level列（如果表已存在但没有该列）
        try:
            cursor.execute("""
                ALTER TABLE gateway_sensor_data 
                ADD COLUMN IF NOT EXISTS battery_level INTEGER;
            """)
        except psycopg2.Error as e:
            print(f"添加battery_level列时出错: {e}")
        
        # 转换为超表
        try:
            cursor.execute("""
                SELECT create_hypertable(
                    'gateway_sensor_data', 
                    'insertion_time', 
                    if_not_exists => TRUE
                );
            """)
        except psycopg2.Error as e:
            print(f"转换为超表时出错: {e}")
        
        conn.commit()
        print("新表初始化成功")
    except Exception as e:
        print(f"新表初始化失败：{e}")
    finally:
        if 'conn' in locals() and conn:
            conn.close()


# 解析蓝牙数据中的温度信息
def parse_temperature_from_ble(hex_str):
    try:
        # 分析蓝牙数据格式：0201061AFF590002150112233445566778899AABBCCDDEEFF00A540000CA00
        # 格式结构：
        # - 020106: 蓝牙广告标志
        # - 1AFF: 厂商特定数据类型
        # - 5900: 厂商ID (0x5900)
        # - 0215: iBeacon格式标识
        # - 112233445566778899AABBCCDDEEFF0: UUID
        # - 0A54: Major值 (温度数据)
        # - 4000: Minor值 (电量数据)
        
        # 提取Major值作为温度数据（位置：从第36个字符开始，取4个字符）
        temp_hex = hex_str[51:54]  # 提取00A5部分
        
        # 将16进制转换为十进制
        temp_value = int(temp_hex, 16)
        
        # 根据您提供的示例"0A44=26.28度"，需要将值除以100
        temp_celsius = temp_value / 100
        
        return temp_celsius
    except Exception as e:
        print(f"温度解析失败：{e}，原始数据：{hex_str}")
        return None


# 解析蓝牙数据中的电量信息
def parse_battery_from_ble(hex_str):
    try:
        # 提取Minor值作为电量数据（位置：从第55个字符开始，取4个字符）
        battery_hex = hex_str[54:58]  # 提取4000部分
        
        # 将16进制转换为十进制
        battery_level = int(battery_hex, 16)
        
        # 确保电量值在合理范围内（0-100）
        if 0 <= battery_level <= 100:
            return battery_level
        else:
            print(f"电量值 {battery_level} 超出合理范围 (0-100)")
            return None
    except Exception as e:
        print(f"电量解析失败：{e}，原始数据：{hex_str}")
        return None


# 十六进制时间戳转换为datetime对象
def hex_time_to_datetime(hex_time):
    try:
        timestamp = int(hex_time, 16)
        return datetime.fromtimestamp(timestamp)
    except Exception as e:
        print(f"时间转换失败：{e}，原始值：{hex_time}")
        return datetime.now()


# 保存数据到新表
def save_to_new_table(data):
    conn = None
    try:
        conn = psycopg2.connect(
            host="localhost",
            port="3307",
            database="mqtt_data",
            user="heyun",
            password="hy123456"
        )
        cursor = conn.cursor()
        
        sql = '''
            INSERT INTO gateway_sensor_data (
                gateway_mac, gateway_battery, gateway_time,
                device_mac, device_rssi, temperature, battery_level, scan_time
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        '''
        
        cursor.execute(sql, (
            data['gateway_mac'],
            data['gateway_battery'],
            data['gateway_time'],
            data['device_mac'],
            data['device_rssi'],
            data['temperature'],
            data['battery_level'],
            data['scan_time']
        ))
        
        conn.commit()
        print("数据成功存入新表")
    except Exception as e:
        if conn:
            conn.rollback()
        print(f"数据存储失败：{e}")
    finally:
        if conn:
            conn.close()


# MQTT连接成功回调函数
def on_connect(client, userdata, flags, rc, properties=None):
    print(f"MQTT连接成功，状态码：{rc}")
    client.subscribe("T10/temp")


# MQTT消息接收回调函数
def on_message(client, userdata, msg, properties=None):
    print(f"收到消息：{msg.topic} -> {msg.payload.decode('utf-8')}")
    payload = msg.payload.decode('utf-8')

    try:
        # 解析JSON格式的消息体
        data = json.loads(payload)
        
        # 提取网关信息
        gateway_mac = data.get('mac', '')
        gateway_battery = data.get('battery', 0)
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
            # 设备数据格式：[状态, 扫描时间(hex), 设备标识(mac), 信号强度, 蓝牙HEX]
            status, scan_time_hex, device_mac, rssi, ble_hex = device
            scan_time = hex_time_to_datetime(scan_time_hex)

            # 解析温度数据
            temperature = parse_temperature_from_ble(ble_hex)
            if temperature is None:
                continue  # 解析失败则跳过该设备

            # 添加温度范围筛选（10度-50度）
            if temperature < 10 or temperature > 50:
                print(f"温度 {temperature}℃ 超出范围 (10-50℃)，跳过该数据")
                continue

            # 解析电量数据
            battery_level = parse_battery_from_ble(ble_hex)
            if battery_level is None:
                continue  # 解析失败则跳过该设备

            # 添加电量范围筛选（0-100）
            if battery_level < 0 or battery_level > 100:
                print(f"电量 {battery_level}% 超出范围 (0-100%)，跳过该数据")
                continue

            # 整合所有数据
            sensor_data = {
                'gateway_mac': gateway_mac,
                'gateway_battery': gateway_battery,
                'gateway_time': gateway_time,
                'device_mac': device_mac,
                'device_rssi': rssi,
                'temperature': temperature,
                'battery_level': battery_level,
                'scan_time': scan_time
            }
            print(f"解析后的数据：{sensor_data}")
            
            # 存储到新表
            save_to_new_table(sensor_data)

    except Exception as e:
        print(f"消息处理失败：{e}")


# 主程序入口
if __name__ == '__main__':
    # 初始化新表
    init_new_table()

    # 创建MQTT客户端
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_message = on_message

    # 连接MQTT服务器
    client.connect("localhost", 1883, 60)

    # 持续运行
    client.loop_forever()