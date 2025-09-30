@echo off
cls

REM 检查Windows版本
ver

REM 检查Python安装和版本
python --version
if errorlevel 1 (
echo Python未安装或未添加到系统PATH
goto :end
)

REM 检查pip是否可用
pip --version
if errorlevel 1 (
echo pip未安装
python -m ensurepip --upgrade
goto :check_deps
)

:check_deps
REM 检查必要的Python依赖包
pip show flask psycopg2-binary pandas
if errorlevel 1 (
echo 正在安装必要的依赖包...
pip install flask psycopg2-binary pandas
)

REM 检查5000端口占用情况
netstat -ano | findstr :5000
if errorlevel 1 (
echo 5000端口当前未被占用
) else (
echo 5000端口已被占用，进程ID: 
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :5000') do tasklist /fi "PID eq %%a"
echo 可以尝试修改app.py中的端口号或关闭占用端口的程序
)

REM 检查config.json文件是否存在
if exist config.json (
echo config.json文件存在
more config.json
) else (
echo 警告：未找到config.json文件，将使用默认配置
)

REM 检查templates目录是否存在
if exist templates\index.html (
echo 找到了templates\index.html文件
) else (
echo 警告：未找到templates\index.html文件
)

REM 尝试运行Flask应用并显示详细输出
cd /d d:\project\temp
echo 正在运行Flask应用...
python -u app.py

:end
echo.
echo 诊断完成，请检查上面的输出信息
pause