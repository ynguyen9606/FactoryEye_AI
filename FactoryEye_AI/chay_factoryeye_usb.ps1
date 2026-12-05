[CmdletBinding()]
param(
    [ValidateRange(1, 65535)]
    [int]$Cong = 5000,
    [switch]$KiemTra
)

$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    $parentRoot = Split-Path -Path $PSScriptRoot -Parent
    $py = @(
        (Join-Path $PSScriptRoot ".venv\Scripts\python.exe"),
        (Join-Path $PSScriptRoot "venv\Scripts\python.exe"),
        (Join-Path $parentRoot ".venv\Scripts\python.exe"),
        (Join-Path $parentRoot "venv\Scripts\python.exe")
    ) | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    if (-not $py) {
        $cmdPy = Get-Command python -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($cmdPy) { $py = $cmdPy.Source }
    }
    if (-not $py -or -not (Test-Path -LiteralPath $py -PathType Leaf)) {
        throw "Khong tim thay Python. Xem README.md de tao .venv va cai requirements.txt."
    }
    $env:PYTHONUTF8 = '1'

    if ($KiemTra) {
        @'
import main

if main.model is None:
    raise SystemExit(main.model_error or 'Model chua san sang.')
print('FACTORYEYE_PORTABLE_READY')
'@ | & $py -B -
        exit $LASTEXITCODE
    }

    $adb = @(
        (Join-Path $PSScriptRoot "tools\platform-tools\adb.exe"),
        "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
    ) | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    if (-not $adb) {
        $cmdAdb = Get-Command adb -CommandType Application -ErrorAction SilentlyContinue
        if ($cmdAdb) { $adb = $cmdAdb.Source }
    }

    if ($adb) {
        $devices = @(& $adb devices | Select-String '^([^\s]+)\s+device\s*$')
        if ($devices.Count -eq 1) {
            $deviceSerial = $devices[0].Matches[0].Groups[1].Value
            & $adb -s $deviceSerial reverse "tcp:$Cong" "tcp:$Cong" | Out-Null
            if ($LASTEXITCODE -eq 0) {
                Write-Host "[USB] Da chuyen tiep cong $Cong qua adb reverse (http://127.0.0.1:$Cong)." -ForegroundColor Green
            } else {
                Write-Warning "[USB] Chuyen tiep cong that bai. Kiem tra adb devices."
            }
        } elseif ($devices.Count -gt 1) {
            Write-Warning "[USB] Hay chi ket noi mot dien thoai de tu dong chuyen tiep cong."
        } else {
            Write-Host "[USB] Chua thay dien thoai (web van chay tren may tinh)." -ForegroundColor Yellow
        }
    }

    & $py -B -m flask --app main run --host 127.0.0.1 --port $Cong --no-reload
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
