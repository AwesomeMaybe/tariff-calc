@echo off
cd /d "C:\Users\user\Desktop\Формирователь КП"
"C:\Users\user\Desktop\Формирователь КП\.venv\Scripts\python.exe" -m uvicorn kp_builder.webapp:app --host 127.0.0.1 --port 8000
