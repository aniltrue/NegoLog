<#
.SYNOPSIS
    Create the NegoLog virtual environment and install NegoLog into it (Windows).

.DESCRIPTION
    Finds a supported Python (3.12 preferred, then 3.13, 3.11), creates .venv in
    the repository root and runs `python -m pip install -e .` there, which
    installs the dependencies listed in pyproject.toml. Running it again updates
    the environment. If no supported Python is found, Python 3.12 can be
    installed with winget.

.EXAMPLE
    .\install.ps1               # runtime dependencies only
    .\install.ps1 -Dev          # also install test tools (pytest)
    .\install.ps1 -Docs         # also install the Sphinx documentation tools
    .\install.ps1 -Recreate     # delete and rebuild an existing .venv
    .\install.ps1 -Python 3.11  # use a specific supported version
    .\install.ps1 -InstallPython  # install Python 3.12 with winget without asking

    If script execution is blocked, run:
    powershell -ExecutionPolicy Bypass -File .\install.ps1
#>
[CmdletBinding()]
param(
    [ValidateSet("3.12", "3.13", "3.11")]
    [string]$Python,
    [switch]$Dev,
    [switch]$Docs,
    [switch]$Recreate,
    [switch]$InstallPython
)

$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
$Venv = Join-Path $Root ".venv"
$VenvPython = Join-Path $Venv "Scripts\python.exe"
$Supported = @("3.12", "3.13", "3.11")
$Default = "3.12"

function Write-Step([string]$Message) { Write-Host "==> $Message" -ForegroundColor Cyan }

function Get-PythonVersion([string[]]$Command) {
    try {
        $exe = $Command[0]
        $rest = @()
        if ($Command.Length -gt 1) { $rest = $Command[1..($Command.Length - 1)] }
        $out = & $exe @rest -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
        if ($LASTEXITCODE -eq 0) { return ($out | Select-Object -First 1).Trim() }
    } catch {}
    return $null
}

function Find-Python([string[]]$Versions) {
    $hasPy = [bool](Get-Command py -ErrorAction SilentlyContinue)
    foreach ($v in $Versions) {
        if ($hasPy -and (Get-PythonVersion @("py", "-$v")) -eq $v) { return , @("py", "-$v") }
        foreach ($name in @("python$v", "python3", "python")) {
            if (-not (Get-Command $name -ErrorAction SilentlyContinue)) { continue }
            if ((Get-PythonVersion @($name)) -eq $v) { return , @($name) }
        }
    }
    return $null
}

$wanted = if ($Python) { @($Python) } else { $Supported }

# Reuse an existing environment when it already runs a supported version.
if ((Test-Path $VenvPython) -and -not $Recreate) {
    $current = Get-PythonVersion @($VenvPython)
    if ($current -and ($wanted -contains $current)) {
        Write-Step "Using existing .venv (Python $current). Pass -Recreate to rebuild it."
    } else {
        Write-Step "Existing .venv uses Python '$current'; rebuilding it."
        $Recreate = $true
    }
}

if (-not (Test-Path $VenvPython) -or $Recreate) {
    $cmd = Find-Python $wanted
    if (-not $cmd) {
        $target = if ($Python) { $Python } else { $Default }
        Write-Host "No supported Python ($($wanted -join ', ')) was found." -ForegroundColor Yellow
        $canWinget = [bool](Get-Command winget -ErrorAction SilentlyContinue)
        if (-not $canWinget) {
            throw "Install Python $target from https://www.python.org/downloads/ and run this script again."
        }
        if (-not $InstallPython) {
            $answer = Read-Host "Install Python $target now with winget? [y/N]"
            if ($answer -notmatch '^(y|yes|e|evet)$') {
                throw "Install Python $target (or rerun with -InstallPython) and try again."
            }
        }
        Write-Step "Installing Python $target with winget"
        winget install --id "Python.Python.$target" --exact --scope user --accept-package-agreements --accept-source-agreements
        if ($LASTEXITCODE -ne 0) { throw "winget could not install Python $target." }
        $cmd = Find-Python @($target)
        if (-not $cmd) {
            throw "Python $target was installed, but this shell cannot see it yet. Open a new terminal and run the script again."
        }
    }

    if (Test-Path $Venv) {
        Write-Step "Removing old .venv"
        Remove-Item -Recurse -Force $Venv
    }
    $version = Get-PythonVersion $cmd
    Write-Step "Creating .venv with Python $version"
    $exe = $cmd[0]
    $rest = @()
    if ($cmd.Length -gt 1) { $rest = $cmd[1..($cmd.Length - 1)] }
    & $exe @rest -m venv $Venv
    if ($LASTEXITCODE -ne 0) { throw "Could not create the virtual environment." }
}

$extras = @()
if ($Dev) { $extras += "dev" }
if ($Docs) { $extras += "docs" }
$spec = $Root
if ($extras.Count -gt 0) { $spec = "$Root[$($extras -join ',')]" }

Write-Step "Upgrading pip"
& $VenvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed." }

Write-Step "Installing NegoLog and its dependencies"
& $VenvPython -m pip install -e $spec
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }

& $VenvPython -m pip check
if ($LASTEXITCODE -ne 0) { throw "pip check reported dependency conflicts." }

Write-Host ""
Write-Host "NegoLog is ready." -ForegroundColor Green
Write-Host "Activate:        .\.venv\Scripts\Activate.ps1"
Write-Host "Run a tournament: .\.venv\Scripts\python.exe run.py tournament_configurations/quickstart.yaml"
Write-Host "Start the web UI: .\.venv\Scripts\python.exe app.py"
if ($Dev) { Write-Host "Run the tests:    .\.venv\Scripts\python.exe -m pytest -q tests" }
