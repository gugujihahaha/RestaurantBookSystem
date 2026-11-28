$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
python local_mysql.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python server.py --demo-menu
