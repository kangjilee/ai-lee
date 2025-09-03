@echo off
REM 불필요한 메모리 조회 로그 필터링하여 실행 (Windows)
python agent_runner.py 2>&1 | findstr /V "[MemoryStore] 조회" | tee logs/run_filtered.txt