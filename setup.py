#!/usr/bin/env python3
import os
import sys
import shutil
from PyInstaller.__main__ import run as pyinstaller_run

# 清理之前的构建文件
def clean_build_files():
    for folder in ['build', 'dist', '__pycache__']:
        if os.path.exists(folder):
            try:
                shutil.rmtree(folder)
                print(f"已清理文件夹: {folder}")
            except Exception as e:
                print(f"清理文件夹 {folder} 时出错: {e}")

# 打包应用程序
def package_app():
    # 清理之前的构建文件
    clean_build_files()

    # PyInstaller参数
    params = [
        'temperature_gui.py',  # 主程序文件
        '--name=温度数据可视化工具',  # 应用程序名称
        '--windowed',  # 窗口模式，不显示控制台
        '--onefile',  # 生成单个可执行文件
        '--icon=None',  # 图标文件路径，这里使用默认图标
        '--add-data=config.json;.',  # 添加配置文件
        '--hidden-import=pkg_resources.py2_warn',  # 解决某些依赖问题
    ]

    # 运行PyInstaller
    try:
        pyinstaller_run(params)
        print("打包完成！可执行文件位于dist目录下")
        return True
    except Exception as e:
        print(f"打包过程中出错: {e}")
        return False

if __name__ == '__main__':
    # 检查是否安装了PyInstaller
    try:
        import PyInstaller
        print(f"使用PyInstaller版本: {PyInstaller.__version__}")
    except ImportError:
        print("未安装PyInstaller，请先使用pip安装: pip install pyinstaller")
        sys.exit(1)

    # 打包应用
    success = package_app()
    sys.exit(0 if success else 1)