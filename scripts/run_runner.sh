#!/bin/bash
# AI-LEE Direct Runner Script (Unix/Linux/macOS)
# Quickly launch agent_runner.py with default settings

echo "Starting AI-LEE Agent Runner..."

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    if ! command -v python &> /dev/null; then
        echo "ERROR: Python not found in PATH"
        echo "Please install Python 3.7+ and ensure it's in your PATH"
        exit 1
    fi
    PYTHON_CMD=python
else
    PYTHON_CMD=python3
fi

# Run the agent
$PYTHON_CMD agent_runner.py --base-url http://127.0.0.1:1234/v1 --model openai/gpt-oss-20b

if [ $? -ne 0 ]; then
    echo ""
    echo "ERROR: Runner failed to start"
    echo "Check that:"
    echo "  - Python 3.7+ is installed"
    echo "  - All dependencies are available"
    echo "  - Server is running at http://127.0.0.1:1234/v1"
    exit 1
fi