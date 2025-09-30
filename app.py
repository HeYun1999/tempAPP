#!/usr/bin/env python3
import sys
import os
import json
from datetime import datetime, timedelta
import pandas as pd
import psycopg2
from flask import Flask, render_template, jsonify, request

app = Flask(__name__)

# 读取配置文件
def read_config(config_path='config.json'):
    if os.path.exists(config_path):
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"读取配置文件失败: {e}")
    # 默认配置
    return {
        "database": {
            "host": "47.116.183.111",
            "port": "3307",
            "database": "mqtt_data",
            "user": "heyun",
            "password": "hy123456"
        }
    }

# 初始化配置
config = read_config()

def get_db_connection():
    """创建数据库连接"""
    try:
        conn = psycopg2.connect(
            host=config['database']['host'],
            port=config['database']['port'],
            database=config['database']['database'],
            user=config['database']['user'],
            password=config['database']['password']
        )
        return conn
    except Exception as e:
        print(f"数据库连接失败: {e}")
        return None

@app.route('/')
def index():
    """主页面"""
    # 获取设备列表
    devices = get_all_devices()
    return render_template('index.html', devices=devices)

@app.route('/api/devices')
def api_devices():
    """获取所有设备列表的API"""
    devices = get_all_devices()
    return jsonify(devices)

@app.route('/api/temperature_data')
def api_temperature_data():
    """获取温度数据的API"""
    # 获取查询参数
    device_mac = request.args.get('device')
    time_range = request.args.get('time_range', '24h')  # 默认最近24小时
    
    # 解析时间范围
    end_time = datetime.now()
    if time_range == '24h':
        start_time = end_time - timedelta(hours=24)
    elif time_range == '7d':
        start_time = end_time - timedelta(days=7)
    elif time_range == '30d':
        start_time = end_time - timedelta(days=30)
    else:
        # 自定义时间范围（ISO格式）
        start_time_str = request.args.get('start_time')
        end_time_str = request.args.get('end_time')
        try:
            start_time = datetime.fromisoformat(start_time_str)
            end_time = datetime.fromisoformat(end_time_str)
        except:
            # 无效的时间格式，默认使用最近24小时
            start_time = end_time - timedelta(hours=24)
    
    # 查询数据
    data = get_temperature_data(device_mac, start_time, end_time)
    return jsonify(data)

def get_all_devices():
    """获取所有设备名称"""
    conn = get_db_connection()
    if not conn:
        return []
    
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT device_mac FROM gateway_sensor_data ORDER BY device_mac")
        devices = [row[0] for row in cursor.fetchall()]
        return devices
    except Exception as e:
        print(f"获取设备列表失败: {e}")
        return []
    finally:
        if conn:
            conn.close()

def get_temperature_data(device_mac=None, start_time=None, end_time=None):
    """获取温度数据"""
    conn = get_db_connection()
    if not conn:
        return []
    
    try:
        cursor = conn.cursor()
        query = """SELECT device_mac, temperature, insertion_time
                   FROM gateway_sensor_data
                   WHERE 1=1"""
        params = []

        if device_mac:
            query += " AND device_mac = %s"
            params.append(device_mac)

        if start_time:
            query += " AND insertion_time >= %s"
            params.append(start_time)

        if end_time:
            query += " AND insertion_time <= %s"
            params.append(end_time)

        query += " ORDER BY insertion_time ASC"
        cursor.execute(query, params)
        data = cursor.fetchall()

        # 转换为JSON可序列化的格式
        result = []
        for row in data:
            result.append({
                'device_mac': row[0],
                'temperature': float(row[1]),
                'insertion_time': row[2].isoformat()  # 转换为ISO格式字符串
            })
        
        return result
    except Exception as e:
        print(f"查询数据失败: {e}")
        return []
    finally:
        if conn:
            conn.close()

@app.route('/api/statistics')
def api_statistics():
    """获取统计信息的API"""
    device_mac = request.args.get('device')
    time_range = request.args.get('time_range', '24h')
    
    # 解析时间范围
    end_time = datetime.now()
    if time_range == '24h':
        start_time = end_time - timedelta(hours=24)
    elif time_range == '7d':
        start_time = end_time - timedelta(days=7)
    elif time_range == '30d':
        start_time = end_time - timedelta(days=30)
    else:
        start_time_str = request.args.get('start_time')
        end_time_str = request.args.get('end_time')
        try:
            start_time = datetime.fromisoformat(start_time_str)
            end_time = datetime.fromisoformat(end_time_str)
        except:
            start_time = end_time - timedelta(hours=24)
    
    # 获取数据
    data = get_temperature_data(device_mac, start_time, end_time)
    
    # 计算统计信息
    if not data:
        return jsonify({})
    
    # 按设备分组计算统计信息
    stats = {}
    devices_data = {}
    
    # 按设备分组
    for item in data:
        device = item['device_mac']
        if device not in devices_data:
            devices_data[device] = []
        devices_data[device].append(item)
    
    # 计算每个设备的统计信息
    for device, device_items in devices_data.items():
        temperatures = [item['temperature'] for item in device_items]
        times = [item['insertion_time'] for item in device_items]
        
        stats[device] = {
            'max_temperature': max(temperatures),
            'min_temperature': min(temperatures),
            'avg_temperature': sum(temperatures) / len(temperatures),
            'data_points': len(temperatures),
            'start_time': min(times),
            'end_time': max(times)
        }
    
    return jsonify(stats)

if __name__ == '__main__':
    # 确保templates目录存在
    if not os.path.exists('templates'):
        os.makedirs('templates')
    # 在开发环境中运行，生产环境中应使用WSGI服务器
    app.run(host='0.0.0.0', port=5000, debug=True)