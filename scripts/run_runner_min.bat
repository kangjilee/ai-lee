@echo off
set BASE=http://127.0.0.1:1234/v1
set MODEL=openai/gpt-oss-20b
py runner_min.py --base-url %BASE% --model %MODEL%
pause