# Start both ClaimNetra Backend (127.0.0.1:8000) and Frontend (localhost:5173)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\backend'; .\venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\frontend'; npm run dev"
Write-Host "Started ClaimNetra Backend (http://127.0.0.1:8000) and Frontend (http://localhost:5173)"
