@echo off

:: 设置中文显示
chcp 65001 >nul

:: 检查Python是否安装
python --version >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo 未找到Python，请先安装Python
    pause
    exit /b 1
)

echo Python已安装

:: 检查虚拟环境
if not exist "D:\miniconda\envs\temp" (
    echo 未找到虚拟环境temp，请创建并激活虚拟环境
    echo 可以使用以下命令创建虚拟环境：
    echo conda create -n temp python=3.9
    echo conda activate temp
    pause
    exit /b 1
)

echo 激活虚拟环境...
call "D:\miniconda\Scripts\activate.bat" temp

:: 检查依赖是否安装
pip show psycopg2 matplotlib pandas >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo 正在安装必要的依赖...
    pip install psycopg2 matplotlib pandas
    if %ERRORLEVEL% NEQ 0 (
        echo 依赖安装失败，请手动安装
        pause
        exit /b 1
    )
)

echo 依赖已安装

:: 显示菜单
:menu
cls
 echo =====================================
 echo        温度数据可视化工具
 echo =====================================
 echo 1. 运行温度可视化程序
 echo 2. 测试数据库连接
 echo 3. 编辑配置文件
 echo 4. 设置数据库连接参数
 echo 5. 退出
 echo =====================================
 set /p choice=请选择操作 [1-5]: 

 if "%choice%"=="1" goto run_program
 if "%choice%"=="2" goto test_connection
 if "%choice%"=="3" goto edit_config
 if "%choice%"=="4" goto set_db_params
 if "%choice%"=="5" goto exit_program

 echo 无效的选择，请重新输入
 pause
 goto menu

:run_program
 echo 正在运行温度可视化程序...
 python temperature_visualizer.py
 pause
 goto menu

:test_connection
 echo 正在测试数据库连接...
 python test_db_connection.py
 pause
 goto menu

:edit_config
 echo 正在打开配置文件...
 if exist "config.json" (
    notepad config.json
 ) else (
    echo 配置文件不存在，正在创建...
    python -c "import json; with open('config.json', 'w', encoding='utf-8') as f: json.dump({'database': {'host': 'localhost', 'port': '3307', 'database': 'mqtt_data', 'user': 'heyun', 'password': 'hy123456'}}, f, ensure_ascii=False, indent=4)"
    notepad config.json
 )
 echo 请检查并修改配置文件中的数据库连接参数
 pause
 goto menu

:set_db_params
 cls
 echo =====================================
 echo        设置数据库连接参数
 echo =====================================

 :: 读取当前配置
 if exist "config.json" (
    echo 当前配置:
    python -c "import json; with open('config.json', 'r', encoding='utf-8') as f: config = json.load(f); db = config.get('database', {}); print(f'主机: {db.get("host", "localhost")}\n端口: {db.get("port", "3307")}\n数据库: {db.get("database", "mqtt_data")}\n用户名: {db.get("user", "heyun")}\n密码: {'*' * len(db.get("password", "hy123456"))}')"
    echo.
 ) else (
    echo 配置文件不存在，将创建新配置
 )

 :: 获取新配置
 set /p host=请输入数据库主机地址 (默认: localhost): 
 set /p port=请输入数据库端口 (默认: 3307): 
 set /p database=请输入数据库名称 (默认: mqtt_data): 
 set /p user=请输入数据库用户名 (默认: heyun): 
 set /p password=请输入数据库密码 (默认: hy123456): 

 :: 使用默认值如果未输入
 if "%host%"=="" set host=localhost
 if "%port%"=="" set port=3307
 if "%database%"=="" set database=mqtt_data
 if "%user%"=="" set user=heyun
 if "%password%"=="" set password=hy123456

 :: 更新配置文件
 echo 正在更新配置文件...
 python -c "import json; config = {'database': {'host': '%host%', 'port': '%port%', 'database': '%database%', 'user': '%user%', 'password': '%password%'}}; with open('config.json', 'w', encoding='utf-8') as f: json.dump(config, f, ensure_ascii=False, indent=4)"

 echo 配置已更新:
 echo 主机: %host%
 echo 端口: %port%
 echo 数据库: %database%
 echo 用户名: %user%
 echo 密码: %password%

 pause
 goto menu

:exit_program
 echo 退出程序...
 exit /b 0