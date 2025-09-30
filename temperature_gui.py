#!/usr/bin/env python3
import sys
import os
import json
from datetime import datetime, timedelta
import matplotlib
matplotlib.use('Qt5Agg')  # 使用Qt5Agg后端
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT as NavigationToolbar
import matplotlib.dates as mdates
import pandas as pd
import psycopg2
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                            QPushButton, QComboBox, QDateTimeEdit, QFileDialog, QGroupBox, QTextEdit,
                            QMessageBox, QGridLayout, QRadioButton, QButtonGroup)
from PyQt5.QtCore import Qt, QDateTime
from PyQt5.QtGui import QFont

# 配置中文字体 - 使用系统自带的SimHei字体
plt.rcParams["font.family"] = ["SimHei"]
plt.rcParams['axes.unicode_minus'] = False  # 解决负号显示问题

class TemperatureVisualizer:
    def __init__(self, config):
        # 初始化数据库连接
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
        # 连接到数据库
        try:
            self.conn = psycopg2.connect(
                host=self.host,
                port=self.port,
                database=self.database,
                user=self.user,
                password=self.password
            )
            self.connected = True
            return True
        except Exception as e:
            print(f"数据库连接失败: {e}")
            self.connected = False
            return False

    def is_connected(self):
        # 检查是否连接成功
        return self.connected

    def get_all_devices(self):
        # 获取所有设备名称
        if not self.connected:
            if not self.connect_to_db():
                return []

        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT DISTINCT device_mac FROM gateway_sensor_data ORDER BY device_mac")
            devices = [row[0] for row in cursor.fetchall()]
            return devices
        except Exception as e:
            print(f"获取设备列表失败: {e}")
            return []

    def get_temperature_data(self, device_name=None, start_time=None, end_time=None):
        # 获取温度数据
        if not self.connected:
            if not self.connect_to_db():
                return pd.DataFrame()

        try:
            cursor = self.conn.cursor()
            query = """SELECT device_mac, temperature, insertion_time
                       FROM gateway_sensor_data
                       WHERE 1=1"""
            params = []

            if device_name:
                query += " AND device_mac = %s"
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
            df = pd.DataFrame(data, columns=['device_mac', 'temperature', 'insertion_time'])
            # 重命名列以保持与原有代码兼容
            df = df.rename(columns={'device_mac': 'device_name'})
            return df
        except Exception as e:
            print(f"查询数据失败: {e}")
            return pd.DataFrame()

    def close(self):
        # 关闭数据库连接
        if self.conn:
            self.conn.close()
            self.connected = False


class TemperatureGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("温度数据可视化工具")
        self.setGeometry(100, 100, 1200, 800)
        
        # 拖动相关变量
        self.is_dragging = False
        self.drag_start_x = None
        self.drag_start_y = None
        self.drag_start_xlim = None
        self.drag_start_ylim = None

        # 读取配置文件
        self.config = self.read_config()
        self.visualizer = TemperatureVisualizer(self.config)

        # 初始化UI
        self.init_ui()

        # 更新设备列表
        self.update_device_list()

    def read_config(self, config_path='config.json'):
        # 读取配置文件
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                QMessageBox.warning(self, "配置文件错误", f"读取配置文件失败: {e}")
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

    def init_ui(self):
        # 初始化用户界面
        # 创建主布局
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # 1. 数据库连接状态
        self.status_label = QLabel("数据库连接状态: 未连接")
        self.status_label.setStyleSheet("color: red")
        main_layout.addWidget(self.status_label)

        # 2. 控制区域
        control_group = QGroupBox("查询条件")
        control_layout = QGridLayout()

        # 设备选择
        control_layout.addWidget(QLabel("设备:"), 0, 0)
        self.device_combo = QComboBox()
        self.device_combo.addItem("所有设备")
        control_layout.addWidget(self.device_combo, 0, 1)

        # 刷新设备按钮
        refresh_btn = QPushButton("刷新设备")
        refresh_btn.clicked.connect(self.update_device_list)
        control_layout.addWidget(refresh_btn, 0, 2)

        # 时间范围选择
        control_layout.addWidget(QLabel("时间范围:"), 1, 0)
        self.time_group = QButtonGroup()

        time_options = ["最近24小时", "今天", "昨天", "过去7天", "过去30天", "自定义时间范围"]
        for i, option in enumerate(time_options):
            radio_btn = QRadioButton(option)
            self.time_group.addButton(radio_btn, i)
            control_layout.addWidget(radio_btn, 1 + i//3, 1 + i%3)
        self.time_group.button(0).setChecked(True)  # 默认选择最近24小时

        # 自定义时间输入
        self.start_time_edit = QDateTimeEdit()
        self.start_time_edit.setDateTime(QDateTime.currentDateTime().addDays(-1))
        self.start_time_edit.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        control_layout.addWidget(QLabel("开始时间:"), 3, 0)
        control_layout.addWidget(self.start_time_edit, 3, 1)

        self.end_time_edit = QDateTimeEdit()
        self.end_time_edit.setDateTime(QDateTime.currentDateTime())
        self.end_time_edit.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        control_layout.addWidget(QLabel("结束时间:"), 3, 2)
        control_layout.addWidget(self.end_time_edit, 3, 3)

        # 查询按钮
        query_btn = QPushButton("查询数据")
        query_btn.clicked.connect(self.query_data)
        control_layout.addWidget(query_btn, 4, 0, 1, 4)

        control_group.setLayout(control_layout)
        main_layout.addWidget(control_group)

        # 3. 图表区域
        chart_group = QGroupBox("温度曲线")
        chart_layout = QVBoxLayout()

        # 创建Matplotlib图形
        self.figure = plt.figure(figsize=(10, 6))
        self.canvas = FigureCanvas(self.figure)
        self.toolbar = NavigationToolbar(self.canvas, self)

        chart_layout.addWidget(self.toolbar)
        chart_layout.addWidget(self.canvas)

        # 保存图表按钮
        save_chart_btn = QPushButton("保存图表")
        save_chart_btn.clicked.connect(self.save_chart)
        chart_layout.addWidget(save_chart_btn)

        chart_group.setLayout(chart_layout)
        main_layout.addWidget(chart_group)

        # 4. 统计信息区域
        stats_group = QGroupBox("统计信息")
        stats_layout = QVBoxLayout()

        self.stats_text = QTextEdit()
        self.stats_text.setReadOnly(True)
        stats_layout.addWidget(self.stats_text)

        # 保存统计信息按钮
        save_stats_btn = QPushButton("保存统计信息")
        save_stats_btn.clicked.connect(self.save_stats)
        stats_layout.addWidget(save_stats_btn)

        stats_group.setLayout(stats_layout)
        main_layout.addWidget(stats_group)

        # 5. 更新连接状态
        self.update_connection_status()

    def update_connection_status(self):
        # 更新数据库连接状态
        if self.visualizer.is_connected():
            self.status_label.setText("数据库连接状态: 已连接")
            self.status_label.setStyleSheet("color: green")
        else:
            self.status_label.setText("数据库连接状态: 未连接")
            self.status_label.setStyleSheet("color: red")

    def update_device_list(self):
        # 更新设备列表
        # 清除现有项
        self.device_combo.clear()
        self.device_combo.addItem("所有设备")

        # 获取设备列表
        devices = self.visualizer.get_all_devices()
        for device in devices:
            self.device_combo.addItem(device)

        # 更新连接状态
        self.update_connection_status()

    def get_selected_time_range(self):
        # 获取选择的时间范围
        selected_id = self.time_group.checkedId()
        now = datetime.now()
        today = now.replace(hour=0, minute=0, second=0, microsecond=0)

        if selected_id == 0:  # 最近24小时
            start_time = now - timedelta(days=1)
            end_time = now
        elif selected_id == 1:  # 今天
            start_time = today
            end_time = now
        elif selected_id == 2:  # 昨天
            start_time = today - timedelta(days=1)
            end_time = today
        elif selected_id == 3:  # 过去7天
            start_time = now - timedelta(days=7)
            end_time = now
        elif selected_id == 4:  # 过去30天
            start_time = now - timedelta(days=30)
            end_time = now
        else:  # 自定义时间范围
            start_time = self.start_time_edit.dateTime().toPyDateTime()
            end_time = self.end_time_edit.dateTime().toPyDateTime()

        return start_time, end_time

    def query_data(self):
        # 查询数据并绘制图表
        # 检查数据库连接
        if not self.visualizer.is_connected():
            QMessageBox.warning(self, "连接错误", "数据库未连接，请检查配置并重新连接")
            return

        # 获取设备和时间范围
        device_name = self.device_combo.currentText()
        if device_name == "所有设备":
            device_name = None

        start_time, end_time = self.get_selected_time_range()

        # 查询数据
        df = self.visualizer.get_temperature_data(device_name, start_time, end_time)

        if df.empty:
            QMessageBox.information(self, "提示", "没有找到符合条件的数据")
            self.stats_text.clear()
            self.figure.clear()
            self.canvas.draw()
            return

        # 绘制图表
        self.plot_temperature_curve(df, device_name)

        # 显示统计信息
        self.display_statistics(df)

    def plot_temperature_curve(self, df, device_name=None):
        # 绘制温度随时间变化的曲线
        self.figure.clear()
        ax = self.figure.add_subplot(111)
        
        # 连接滚轮事件处理函数
        self.canvas.mpl_connect('scroll_event', self.on_scroll)
        # 连接鼠标拖动事件处理函数
        self.canvas.mpl_connect('button_press_event', self.on_mouse_press)
        self.canvas.mpl_connect('button_release_event', self.on_mouse_release)
        self.canvas.mpl_connect('motion_notify_event', self.on_mouse_move)

        # 为每个设备绘制单独的曲线
        devices = df['device_name'].unique()
        colors = plt.cm.tab10.colors  # 使用tab10颜色循环
        for i, device in enumerate(devices):
            device_df = df[df['device_name'] == device]
            color_idx = i % len(colors)  # 循环使用颜色
            ax.plot(device_df['insertion_time'], device_df['temperature'], marker='o', markersize=1, linestyle='-', 
                    color=colors[color_idx], label=device, alpha=0.8)
        
        if len(devices) > 1:
            ax.set_title('多个设备温度随时间变化曲线')
        else:
            ax.set_title(f'{devices[0]}温度随时间变化曲线')

        # 确保图例显示所有设备
        ax.legend(loc='upper right', bbox_to_anchor=(1.15, 1.0))

        ax.set_xlabel('时间')
        ax.set_ylabel('温度 (℃)')
        ax.grid(True, linestyle='--', alpha=0.7)

        # 设置x轴时间格式
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d %H:%M:%S'))
        self.figure.autofmt_xdate()  # 自动调整日期标签角度

        # 只有当有标签时才显示图例
        if len(ax.get_legend_handles_labels()[0]) > 0:
            ax.legend()

        self.figure.tight_layout()
        self.canvas.draw()

    def on_mouse_press(self, event):
        # 处理鼠标按下事件
        if event.button == 1 and event.inaxes:  # 左键按下且在绘图区域内
            self.is_dragging = True
            self.drag_start_x = event.xdata
            self.drag_start_y = event.ydata
            self.drag_start_xlim = event.inaxes.get_xlim()
            self.drag_start_ylim = event.inaxes.get_ylim()

    def on_mouse_release(self, event):
        # 处理鼠标释放事件
        if event.button == 1:
            self.is_dragging = False
            self.drag_start_x = None
            self.drag_start_y = None
            self.drag_start_ylim = None

    def on_mouse_move(self, event):
        # 处理鼠标移动事件
        if not self.is_dragging or event.inaxes is None:
            return

        if event.xdata is None or event.ydata is None:
            return

        ax = event.inaxes
        # 计算X轴拖动的偏移量
        x_diff = self.drag_start_x - event.xdata
        # 调整X轴范围
        new_xlim = [self.drag_start_xlim[0] + x_diff, self.drag_start_xlim[1] + x_diff]
        ax.set_xlim(new_xlim)

        # 计算Y轴拖动的偏移量
        y_diff = self.drag_start_y - event.ydata
        # 调整Y轴范围
        new_ylim = [self.drag_start_ylim[0] + y_diff, self.drag_start_ylim[1] + y_diff]
        ax.set_ylim(new_ylim)

        # 重新绘制图表
        self.canvas.draw()

    def on_scroll(self, event):
        # 处理鼠标滚轮缩放事件
        if not event.inaxes:  # 如果鼠标不在绘图区域内，不做处理
            return

        ax = event.inaxes
        xlim = ax.get_xlim()
        ylim = ax.get_ylim()
        xdata = event.xdata
        ydata = event.ydata

        # 计算缩放因子
        scale_factor = 1.1 if event.button == 'up' else 0.9

        # 调整x轴范围
        new_xlim = [
            xdata - (xdata - xlim[0]) * scale_factor,
            xdata + (xlim[1] - xdata) * scale_factor
        ]

        # 调整y轴范围
        new_ylim = [
            ydata - (ydata - ylim[0]) * scale_factor,
            ydata + (ylim[1] - ydata) * scale_factor
        ]

        # 设置新的坐标轴范围
        ax.set_xlim(new_xlim)
        ax.set_ylim(new_ylim)

        # 重新绘制图表
        self.canvas.draw()

    def display_statistics(self, df):
        # 显示统计信息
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

        # 显示统计信息
        stats_text = "温度统计信息\n"
        stats_text += "==============\n"
        for device, stat in stats.items():
            stats_text += f"设备 {device}:\n"
            stats_text += f"  最大值: {stat['max']:.2f}°C\n"
            stats_text += f"  最小值: {stat['min']:.2f}°C\n"
            stats_text += f"  平均值: {stat['avg']:.2f}°C\n"
            stats_text += f"  数据点数量: {stat['count']}\n"
            stats_text += f"  时间范围: {stat['start_time']} 至 {stat['end_time']}\n\n"

        self.stats_text.setText(stats_text)
        self.stats_data = stats  # 保存统计数据供导出使用

    def save_chart(self):
        # 保存图表到文件
        try:
            file_path, _ = QFileDialog.getSaveFileName(self, "保存图表", ".", "PNG文件 (*.png);;JPEG文件 (*.jpg);;SVG文件 (*.svg)")
            if file_path:
                # 确保目录存在
                os.makedirs(os.path.dirname(os.path.abspath(file_path)), exist_ok=True)
                self.figure.savefig(file_path, dpi=300, bbox_inches='tight')
                QMessageBox.information(self, "成功", f"图表已保存到: {file_path}")
        except Exception as e:
            QMessageBox.warning(self, "保存失败", f"保存图表时出错: {e}")

    def save_stats(self):
        # 保存统计信息到文件
        if not hasattr(self, 'stats_data'):
            QMessageBox.information(self, "提示", "没有可保存的统计信息，请先查询数据")
            return

        try:
            file_path, _ = QFileDialog.getSaveFileName(self, "保存统计信息", ".", "文本文件 (*.txt);;所有文件 (*)")
            if file_path:
                # 确保目录存在
                os.makedirs(os.path.dirname(os.path.abspath(file_path)), exist_ok=True)
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write("温度统计信息\n")
                    f.write("==============\n")
                    for device, stat in self.stats_data.items():
                        f.write(f"设备 {device}:\n")
                        f.write(f"  最大值: {stat['max']:.2f}°C\n")
                        f.write(f"  最小值: {stat['min']:.2f}°C\n")
                        f.write(f"  平均值: {stat['avg']:.2f}°C\n")
                        f.write(f"  数据点数量: {stat['count']}\n")
                        f.write(f"  时间范围: {stat['start_time']} 至 {stat['end_time']}\n\n")
                QMessageBox.information(self, "成功", f"统计信息已保存到: {file_path}")
        except Exception as e:
            QMessageBox.warning(self, "保存失败", f"保存统计信息时出错: {e}")

    def closeEvent(self, event):
        # 关闭窗口时的处理
        self.visualizer.close()
        event.accept()


def main():
    app = QApplication(sys.argv)
    # 设置应用程序字体
    font = QFont("SimHei", 9)
    app.setFont(font)
    window = TemperatureGUI()
    window.show()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()