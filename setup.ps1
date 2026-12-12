# Máy Windows mới: chạy  powershell -ExecutionPolicy Bypass -File setup.ps1
# Thiếu Python thì cài bằng winget, rồi chạy tools/setup.py (kiểm tra mọi thứ, thiếu thì tự cài).
$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py -or (& python -c "import sys;print(sys.version_info>=(3,11))") -ne "True") {
    winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements --silent
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
}
python "$PSScriptRoot\tools\setup.py" @args
