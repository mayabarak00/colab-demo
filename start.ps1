$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path '.venv\Scripts\python.exe')) {
    py -m venv .venv
    & .venv\Scripts\python.exe -m pip install -r requirements.txt
}
Start-Process 'http://127.0.0.1:8765'
& .venv\Scripts\python.exe app.py
