<#
.SYNOPSIS
  Sends the FelOS tree to the builder VM, builds the ISO there and copies it back to out\.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File host\build-iso.ps1
  powershell -ExecutionPolicy Bypass -File host\build-iso.ps1 -Clean      # rebuild chroot from scratch
  powershell -ExecutionPolicy Bypass -File host\build-iso.ps1 -SyncOnly
#>
param([switch]$Clean, [switch]$SyncOnly, [switch]$NoFetch)
. "$PSScriptRoot\common.ps1"

Start-BuilderVm
New-Item -ItemType Directory -Force $OutDir | Out-Null

Write-Step 'Packing the FelOS tree'
$tarFile = Join-Path $BuilderDir 'felos-src.tar'
Remove-Item -ErrorAction SilentlyContinue $tarFile
Push-Location $Root
try {
    & tar.exe -cf $tarFile --exclude=./.builder --exclude=./out --exclude=./work --exclude=__pycache__ --exclude=*.pyc `
        build.sh felos-config packaging src artwork devtools
    if ($LASTEXITCODE) { throw 'tar failed' }
} finally { Pop-Location }

Write-Step 'Uploading to the builder'
Copy-ToBuilder $tarFile '/tmp/felos-src.tar'
# NB: never pass quoted shell code through ssh from PowerShell 5.1 (it drops quotes): upload a script.
Copy-ToBuilder "$PSScriptRoot\builder\prepare-tree.sh" '/tmp/prepare-tree.sh' -Text
$rc = Invoke-Builder 'bash /tmp/prepare-tree.sh'
if ($rc) { throw 'unpack on builder failed' }
if ($SyncOnly) { Write-Step 'Synced'; return }

$flags = ''
if ($Clean) { $flags = '--clean' }
Write-Step 'Building (log: /srv/felos/out/build.log on the builder)'
$rc = Invoke-Builder "cd /srv/felos && sudo FELOS_WORKDIR=/srv/felos-work ./build.sh $flags"
if ($rc) { throw "build failed (exit $rc) - see .builder\last-build.log" }

if (-not $NoFetch) {
    Write-Step 'Fetching ISO'
    $a = Get-ScpArgs
    $ErrorActionPreference = 'Continue'
    & scp @a 'builder@127.0.0.1:/srv/felos/out/felos-*.iso' 'builder@127.0.0.1:/srv/felos/out/felos-*.sha256' 'builder@127.0.0.1:/srv/felos/out/felos-desktop_*.deb' $OutDir
    if ($LASTEXITCODE) { throw 'ISO download failed' }
    Get-ChildItem $OutDir -Filter 'felos-*.iso' | Sort-Object LastWriteTime | Select-Object -Last 1 |
        ForEach-Object { Write-Step "ISO ready: $($_.FullName) ($([math]::Round($_.Length/1GB,2)) GB)" }
}
