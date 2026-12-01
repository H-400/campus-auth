#Requires -Version 5.1
<#
.SYNOPSIS
  把 campusauth 打包成一个"目标机器不需要 Python"的 campusauth.exe。

.DESCRIPTION
  流程：建一个干净的构建用 venv -> 装 PyInstaller -> 按 packaging/campusauth.spec 打包
        -> 抽查产物（--version / --help）-> 把 exe 和《使用说明.txt》放进 dist/。

  **打包机**需要 Python 3.11+（只是构建时用）；
  **用 exe 的同学**什么都不用装，双击就能跑。

.PARAMETER OneDir
  产出"文件夹 + exe"而不是单文件 exe。启动更快，被杀软误杀的几率也更低，
  代价是分发时要整个文件夹一起给。

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File packaging\build.ps1

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File packaging\build.ps1 -OneDir
#>
[CmdletBinding()]
param(
    [switch]$OneDir,
    [string]$DistPath = "dist"
)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo

function Invoke-Checked {
    param(
        [Parameter(Mandatory)][string]$File,
        [string[]]$Arguments = @()
    )
    & $File @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "命令失败（退出码 $LASTEXITCODE）：$File $($Arguments -join ' ')"
    }
}

function Find-Python {
    foreach ($candidate in @("python", "python3")) {
        $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
        if ($cmd) { return $cmd.Source }
    }
    throw "找不到 python。请先装 Python 3.11+：winget install Python.Python.3.12"
}

$python = Find-Python
$venv = Join-Path $repo ".build\venv"
$venvPy = Join-Path $venv "Scripts\python.exe"

if (-not (Test-Path $venvPy)) {
    Write-Host "[1/4] 创建构建环境 .build\venv ..."
    Invoke-Checked -File $python -Arguments @("-m", "venv", $venv)
}

Write-Host "[2/4] 安装 PyInstaller ..."
Invoke-Checked -File $venvPy -Arguments @(
    "-m", "pip", "install", "--disable-pip-version-check", "--quiet",
    "--upgrade", "pyinstaller"
)

$mode = if ($OneDir) { "文件夹模式" } else { "单文件模式" }
Write-Host "[3/4] 打包（$mode）..."
if ($OneDir) {
    $env:CAMPUSAUTH_ONEDIR = "1"
} else {
    Remove-Item Env:CAMPUSAUTH_ONEDIR -ErrorAction SilentlyContinue
}
Invoke-Checked -File $venvPy -Arguments @(
    "-m", "PyInstaller", "packaging\campusauth.spec", "--noconfirm",
    "--distpath", $DistPath, "--workpath", ".build\pyinstaller"
)

Write-Host "[4/4] 抽查产物 ..."
$exe = if ($OneDir) { Join-Path $DistPath "campusauth\campusauth.exe" } else { Join-Path $DistPath "campusauth.exe" }
if (-not (Test-Path $exe)) { throw "没找到产物：$exe" }

Invoke-Checked -File $exe -Arguments @("--version")
Invoke-Checked -File $exe -Arguments @("--help")

Copy-Item (Join-Path $PSScriptRoot "使用说明.txt") $DistPath -Force

$size = [math]::Round((Get-Item $exe).Length / 1MB, 1)
Write-Host ""
Write-Host "完成：$exe（$size MB）"
Write-Host "把 $DistPath 里的东西发给同学即可，对方不需要安装 Python。"
