# FelOS - shared helpers for the Windows host scripts (PowerShell 5.1+)
# Dot-source this file:  . "$PSScriptRoot\common.ps1"

$ErrorActionPreference = 'Stop'

$Script:Root       = Split-Path -Parent $PSScriptRoot
$Script:BuilderDir = Join-Path $Root '.builder'
$Script:CacheDir   = Join-Path $BuilderDir 'cache'
$Script:SeedDir    = Join-Path $BuilderDir 'seed'
$Script:OutDir     = Join-Path $Root 'out'
$Script:VBoxExe    = Join-Path $env:ProgramFiles 'Oracle\VirtualBox\VBoxManage.exe'
$Script:BuilderVM  = 'FelOS-Builder'
$Script:TestVM     = $(if ($env:FELOS_TEST_VM) { $env:FELOS_TEST_VM } else { 'FelOS-Test' })   # FELOS_TEST_VM=other name for a 2nd test VM
$Script:SshPort    = 2222
$Script:SeedPort   = 8766
$Script:SshKey     = Join-Path $BuilderDir 'id_ed25519'
$Script:KnownHosts = Join-Path $BuilderDir 'known_hosts'

# VMs live on D: when it exists (more room), else in the default VirtualBox folder.
if (Test-Path 'D:\') { $Script:VmRoot = 'D:\FelOS-VMs' } else { $Script:VmRoot = Join-Path $env:USERPROFILE 'VirtualBox VMs' }

function Write-Step([string]$Msg) { Write-Host "==> $Msg" -ForegroundColor Red }
function Write-Info([string]$Msg) { Write-Host "    $Msg" -ForegroundColor DarkGray }

function Invoke-VBox {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$VBoxArgs)
    # VBoxManage writes its progress bar to stderr: never let PS 5.1 turn that into an error
    $ErrorActionPreference = 'Continue'
    & $Script:VBoxExe @VBoxArgs 2>&1 | ForEach-Object { if ($_ -is [System.Management.Automation.ErrorRecord]) { Write-Host $_.ToString() } else { $_ } }
    if ($LASTEXITCODE -ne 0) { throw "VBoxManage $($VBoxArgs -join ' ') failed (exit $LASTEXITCODE)" }
}

function Test-VmExists([string]$Name)  { [bool](& $Script:VBoxExe list vms        | Select-String -SimpleMatch "`"$Name`"") }
function Test-VmRunning([string]$Name) { [bool](& $Script:VBoxExe list runningvms | Select-String -SimpleMatch "`"$Name`"") }

function Get-SshArgs {
    @('-i', $Script:SshKey, '-p', "$Script:SshPort",
      '-o', 'StrictHostKeyChecking=no', '-o', "UserKnownHostsFile=$Script:KnownHosts",
      '-o', 'LogLevel=ERROR', '-o', 'ServerAliveInterval=30', '-o', 'ConnectTimeout=5',
      '-o', 'BatchMode=yes', 'builder@127.0.0.1')
}

function Get-ScpArgs {
    @('-i', $Script:SshKey, '-P', "$Script:SshPort",
      '-o', 'StrictHostKeyChecking=no', '-o', "UserKnownHostsFile=$Script:KnownHosts",
      '-o', 'LogLevel=ERROR', '-o', 'BatchMode=yes')
}

# Copy a local file to the builder (text files are normalised to LF, no BOM).
function Copy-ToBuilder([string]$Local, [string]$Remote, [switch]$Text) {
    $src = $Local
    if ($Text) {
        $src = Join-Path $Script:BuilderDir ('upload-' + [IO.Path]::GetFileName($Local))
        $content = [IO.File]::ReadAllText($Local).Replace("`r`n", "`n")
        [IO.File]::WriteAllText($src, $content, (New-Object System.Text.UTF8Encoding($false)))
    }
    $a = Get-ScpArgs
    $ErrorActionPreference = 'Continue'
    & scp @a $src "builder@127.0.0.1:$Remote"
    if ($LASTEXITCODE) { throw "scp $Local failed" }
}

# Run a command on the builder; streams output; returns the exit code.
function Invoke-Builder([string]$Command) {
    $a = Get-SshArgs
    $ErrorActionPreference = 'Continue'
    & ssh @a $Command | Out-Host
    return $LASTEXITCODE
}

# Run a multi-line bash script on the builder (uploaded as a file: no quoting issues).
function Invoke-BuilderScript([string]$Script, [switch]$Sudo) {
    $tmp = Join-Path $Script:BuilderDir 'snippet.sh'
    [IO.File]::WriteAllText($tmp, $Script.Replace("`r`n", "`n"), (New-Object System.Text.UTF8Encoding($false)))
    Copy-ToBuilder $tmp '/tmp/snippet.sh'
    if ($Sudo) { return Invoke-Builder 'sudo bash /tmp/snippet.sh' }
    return Invoke-Builder 'bash /tmp/snippet.sh'
}

function Wait-BuilderSsh([int]$TimeoutSec = 600) {
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    $a = Get-SshArgs
    # PS 5.1 turns native stderr into terminating errors under 'Stop': relax it locally
    $ErrorActionPreference = 'Continue'
    while ((Get-Date) -lt $deadline) {
        $null = cmd /c "ssh $($a -join ' ') true 2>nul"
        if ($LASTEXITCODE -eq 0) { return }
        Start-Sleep -Seconds 5
    }
    throw "Builder SSH not reachable after $TimeoutSec s (see $BuilderDir\serial.log)"
}

function Start-BuilderVm {
    if (-not (Test-VmExists $Script:BuilderVM)) { throw "Builder VM missing: run host\builder.ps1 first" }
    if (-not (Test-VmRunning $Script:BuilderVM)) {
        Write-Step "Starting $Script:BuilderVM (headless)"
        Invoke-VBox startvm $Script:BuilderVM --type headless | Out-Null
    }
    Wait-BuilderSsh
}
