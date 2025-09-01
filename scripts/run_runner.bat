@echo off
REM AI-LEE Direct Runner Script (Windows)
REM Quickly launch agent_runner.py with default settings

echo Starting AI-LEE Agent Runner...
python agent_runner.py --base-url http://127.0.0.1:1234/v1 --model openai/gpt-oss-20b

if %ERRORLEVEL% neq 0 (
    echo.
    echo ERROR: Runner failed to start
    echo Check that:
    echo   - Python is installed and in PATH
    echo   - All dependencies are available
    echo   - Server is running at http://127.0.0.1:1234/v1
    pause
)