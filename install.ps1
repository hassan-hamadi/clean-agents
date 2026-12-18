$ErrorActionPreference = "Stop"

$ScriptDir = $PSScriptRoot
$Installer = Join-Path (Join-Path $ScriptDir "scripts") "installer.py"

if (-not (Test-Path -LiteralPath $Installer -PathType Leaf)) {
    [Console]::Error.WriteLine("Error: installer script not found at $Installer")
    exit 1
}

function Find-Python3 {
    $candidates = @(
        @{ Cmd = "py"; PrefixArgs = @("-3") },
        @{ Cmd = "python3"; PrefixArgs = @() },
        @{ Cmd = "python"; PrefixArgs = @() }
    )

    foreach ($entry in $candidates) {
        $cmdInfo = Get-Command $entry.Cmd -ErrorAction SilentlyContinue
        if (-not $cmdInfo) {
            continue
        }
        $checkArgs = @($entry.PrefixArgs) + @("-c", "import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)")
        $prevPref = $ErrorActionPreference
        try {
            # Avoid PowerShell 5.1 turning native stderr (e.g. Windows Store alias stub) into a terminating error.
            $ErrorActionPreference = "Continue"
            & $cmdInfo.Source @checkArgs *> $null
            if ($LASTEXITCODE -eq 0) {
                return @{ Source = $cmdInfo.Source; PrefixArgs = $entry.PrefixArgs }
            }
        } catch {
            # Continue checking the next Python candidate.
        } finally {
            $ErrorActionPreference = $prevPref
        }
    }
    return $null
}

$py = Find-Python3
if (-not $py) {
    [Console]::Error.WriteLine("Error: Python 3.8 or newer is required to run clean-agents.")
    [Console]::Error.WriteLine("Install Python 3 from https://www.python.org/downloads/ or run: winget install Python.Python.3.12")
    exit 1
}

$forwarded = @()
foreach ($arg in $args) {
    switch -Exact (([string]$arg).ToLowerInvariant()) {
        "-update"    { $forwarded += "--update" }
        "-doctor"    { $forwarded += "--doctor" }
        "-dryrun"    { $forwarded += "--dry-run" }
        "-uninstall" { $forwarded += "--uninstall" }
        default      { $forwarded += $arg }
    }
}

$runArgs = @($py.PrefixArgs) + @($Installer) + $forwarded
$ErrorActionPreference = "Continue"
& $py.Source @runArgs
exit $LASTEXITCODE
