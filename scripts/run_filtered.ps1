# 불필요한 메모리 조회 로그 필터링하여 실행 (PowerShell)
python agent_runner.py 2>&1 | Select-String -NotMatch "\[MemoryStore\] 조회" | Tee-Object logs\run_filtered.txt