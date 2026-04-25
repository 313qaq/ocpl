@echo off
chcp 65001 >nul 2>&1
setlocal enabledelayedexpansion
echo ============================================
echo   OCPL Text Watermark Toolkit - 安装脚本
echo ============================================
echo.

:: 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到 Python。请先安装 Python 3.8+:
    echo   https://www.python.org/downloads/
    pause /b 1
    exit /b 1
)

for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo [✓] Python %PYVER%

:: 选择模式
set MODE=full
if "%1"=="--minimal" set MODE=minimal

echo.
echo 请选择安装模式:
echo   [1] 完整版 (含 PyTorch + MarkLLM，约 3-5 GB)
echo   [2] 最小版 (离线检测 + CLI only，约 50 MB)
echo   [3] 取消
echo.
set /p CHOICE="输入选项 (默认: 1): "
if "!CHOICE!"=="2" set MODE=minimal
if "!CHOICE!"=="3" goto :eof
if "!CHOICE!"=="" set MODE=full

:: 安装依赖
echo.
if "%MODE%"=="full" (
    echo [信息] 安装完整依赖...
    python -m pip install -r requirements.txt
) else (
    echo [信息] 安装最小依赖...
    python -m pip install -r requirements-minimal.txt
)

if errorlevel 1 (
    echo.
    echo [错误] 依赖安装失败！请检查网络连接或手动运行:
    if "%MODE%"=="full" (
        echo   pip install -r requirements.txt
    ) else (
        echo   pip install -r requirements-minimal.txt
    )
    pause /b 1
    exit /b 1
)

echo.
echo [✓] 依赖安装完成！

:: 验证
echo.
echo --- 验证安装 ---
python -c "import numpy; print(f'  numpy     {numpy.__version__}')" 2>nul || echo "  ✗ numpy (缺失)"
python -c "from Crypto.PublicKey import RSA; print('  pycryptodome OK')" 2>nul || echo "  ✗ pycryptodome (缺失)"

if "%MODE%"=="full" (
    python -c "import torch; print(f'  torch     {torch.__version__}')" 2>nul || echo "  ⚠ torch (可选)"
    python -c "import markllm; print('  markllm    OK')" 2>nul || echo "  ⚠ markllm (可选)"
)

:: 运行诊断
echo.
echo --- 运行环境诊断 ---
python cli.py doctor

echo.
echo ============================================
echo   安装完成！
echo ============================================
echo.
echo 快速开始:
echo   python cli.py init --model "MyModel"
echo   python cli.py detect --text "测试文本" --identity identity.json
echo   python demos\mvp_validation.py
echo.
pause
