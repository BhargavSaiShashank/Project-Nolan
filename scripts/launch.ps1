Set-Location (Join-Path $PSScriptRoot '..')
& .\.venv\Scripts\python.exe -m nolan
exit $LASTEXITCODE
