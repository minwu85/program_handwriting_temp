# Start Handwriting Simulator. First start: creates a private Python environment (.venv) and installs
# what the program needs (from the internet). Later starts only check and open the window.
#   .\start.ps1 [project.json]      open the window      .\start.ps1 --check    test that everything works
# Anything after the script name is passed on to the program.

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

function Stop-Here([string]$message) {
    Write-Host ''
    Write-Host $message -ForegroundColor Red
    exit 1
}

# Python 3.11 or newer: the "py" launcher first, then "python".
function Find-Python {
    foreach ($candidate in @(@('py', '-3'), @('python'))) {
        $exe = $candidate[0]
        $extra = @($candidate | Select-Object -Skip 1)
        if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
        $previous = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        try { $version = & $exe @extra -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null } catch { $version = $null }
        $ErrorActionPreference = $previous
        if ($LASTEXITCODE -ne 0 -or -not $version) { continue }
        $parts = "$version".Trim().Split('.')
        if (([int]$parts[0] -gt 3) -or (([int]$parts[0] -eq 3) -and ([int]$parts[1] -ge 11))) {
            return , (@($exe) + $extra)
        }
    }
    return $null
}

$venvPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $venvPython)) {
    $python = Find-Python
    if (-not $python) {
        Stop-Here 'Python 3.11 or newer was not found. Install it from https://www.python.org/downloads/ (tick "Add python.exe to PATH"), then run this again.'
    }
    Write-Host 'First start: creating a private Python environment (.venv) ...'
    $exe = $python[0]
    $extra = @($python | Select-Object -Skip 1)
    & $exe @extra -m venv .venv
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $venvPython)) {
        Stop-Here 'Could not create the .venv folder. Check that this folder can be written to.'
    }
}

# Run Python quietly and say whether it worked. (Under "Stop", PowerShell turns a program that cannot even
# be started into its own red error; this keeps the failure ours, with a sentence the user can act on.)
function Test-Python([string]$code) {
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & $venvPython -c $code 2>$null | Out-Null
        return ($LASTEXITCODE -eq 0)
    } catch {
        return $false
    } finally {
        $ErrorActionPreference = $previous
    }
}

# A .venv that was copied or moved from another place cannot start.
if (-not (Test-Python 'pass')) {
    Stop-Here 'The .venv folder does not work (was the project folder moved or copied?). Delete the .venv folder and run this again.'
}

# Everything the window needs can be imported?  If not, install it (first start, or after an update).
if (-not (Test-Python 'import PIL, PySide6, img2pdf, handwriting_sim')) {
    Write-Host 'Installing what the program needs (first start only; about 100 MB from the internet, it can take a few minutes) ...'
    & $venvPython -m pip install --disable-pip-version-check -e ".[gui]"
    if ($LASTEXITCODE -ne 0) {
        Stop-Here 'The installation failed. Check the internet connection and run this again. The messages above say what went wrong.'
    }
}

& $venvPython -m handwriting_sim @args
exit $LASTEXITCODE
