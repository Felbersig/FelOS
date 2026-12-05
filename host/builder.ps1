<#
.SYNOPSIS
  Creates (once) the headless Debian 13 "FelOS-Builder" VM in VirtualBox and provisions it
  with Kali's live-build. Re-running it just makes sure the VM is up.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File host\builder.ps1
  powershell -ExecutionPolicy Bypass -File host\builder.ps1 -Recreate
#>
param(
    [switch]$Recreate,
    [int]$MemoryMB = 8192,
    [int]$Cpus = 4,   # under Hyper-V (NEM mode) fewer vCPUs = more stable
    [int]$DiskGB = 80
)
. "$PSScriptRoot\common.ps1"

$ImageName = 'debian-13-generic-amd64'
$ImageBase = 'https://cloud.debian.org/images/cloud/trixie/latest'

New-Item -ItemType Directory -Force $CacheDir, $SeedDir, $VmRoot | Out-Null

if ($Recreate -and (Test-VmExists $BuilderVM)) {
    Write-Step "Removing existing $BuilderVM"
    if (Test-VmRunning $BuilderVM) { & $VBoxExe controlvm $BuilderVM poweroff | Out-Null; Start-Sleep 3 }
    Invoke-VBox unregistervm $BuilderVM --delete
}

$Provisioned = Join-Path $BuilderDir 'provisioned'
if ($Recreate) { Remove-Item -ErrorAction SilentlyContinue $Provisioned }
if ((Test-VmExists $BuilderVM) -and (Test-Path $Provisioned)) {
    Start-BuilderVm
    Write-Step "Builder ready (ssh -p $SshPort builder@127.0.0.1)"
    return
}

function Invoke-Provision {
    Write-Step 'Provisioning (Kali live-build, debootstrap, keyring)'
    Copy-ToBuilder "$PSScriptRoot\builder\provision.sh" '/tmp/provision.sh' -Text
    $rc = Invoke-Builder 'sudo bash /tmp/provision.sh'
    if ($rc) { throw "Provisioning failed (exit $rc)" }
    Set-Content -Path $Provisioned -Value (Get-Date -Format s)
    Write-Step "Builder ready (ssh -i .builder\id_ed25519 -p $SshPort builder@127.0.0.1)"
}

function Start-WithSeed {
    Write-Step 'Starting temporary cloud-init seed server'
    $seedSrv = Start-Process -PassThru -WindowStyle Hidden -FilePath python `
        -ArgumentList '-m', 'http.server', "$SeedPort", '--bind', '127.0.0.1', '--directory', $SeedDir
    try {
        Remove-Item -ErrorAction SilentlyContinue $KnownHosts
        if (-not (Test-VmRunning $BuilderVM)) { Invoke-VBox startvm $BuilderVM --type headless | Out-Null }
        Write-Step 'Waiting for SSH (first boot + cloud-init, ~1-3 min)'
        Wait-BuilderSsh -TimeoutSec 900
    } finally {
        Stop-Process -Id $seedSrv.Id -ErrorAction SilentlyContinue
    }
}

if (Test-VmExists $BuilderVM) {
    # created but never provisioned (interrupted run): resume
    Start-WithSeed
    Invoke-Provision
    return
}

# ---------------------------------------------------------------- image
$tarXz = Join-Path $CacheDir "$ImageName.tar.xz"
$sums  = Join-Path $CacheDir 'SHA512SUMS'
if (-not (Test-Path $tarXz)) {
    Write-Step "Downloading $ImageName.tar.xz from cloud.debian.org"
    & curl.exe -L --fail -o $tarXz "$ImageBase/$ImageName.tar.xz"
    if ($LASTEXITCODE) { throw 'download failed' }
}
& curl.exe -L --fail -s -o $sums "$ImageBase/SHA512SUMS"
if ($LASTEXITCODE) { throw 'SHA512SUMS download failed' }
Write-Step 'Verifying SHA512'
$expected = ((Select-String -Path $sums -Pattern "$ImageName.tar.xz").Line -split '\s+')[0]
$actual = (Get-FileHash -Algorithm SHA512 $tarXz).Hash.ToLower()
if ($expected -ne $actual) { Remove-Item $tarXz; throw 'Checksum mismatch, image deleted - re-run the script' }

$vmDir = Join-Path $VmRoot $BuilderVM
New-Item -ItemType Directory -Force $vmDir | Out-Null
$raw = Join-Path $vmDir 'disk.raw'
$vdi = Join-Path $vmDir "$BuilderVM.vdi"
if (-not (Test-Path $vdi)) {
    Write-Step 'Extracting disk.raw (3 GB)'
    $py = @'
import sys, tarfile, shutil
src, dst = sys.argv[1], sys.argv[2]
with tarfile.open(src, "r:xz") as t:
    m = next(x for x in t.getmembers() if x.name.endswith("disk.raw"))
    with t.extractfile(m) as fi, open(dst, "wb") as fo:
        shutil.copyfileobj(fi, fo, 16 * 1024 * 1024)
'@
    # (PowerShell 5.1 mangles quotes in native args: go through a file)
    $pyFile = Join-Path $BuilderDir 'extract_raw.py'
    [IO.File]::WriteAllText($pyFile, $py)
    & python -I $pyFile $tarXz $raw
    if ($LASTEXITCODE) { throw 'extraction failed' }
    Write-Step 'Converting to VDI'
    Invoke-VBox convertfromraw $raw $vdi --format VDI | Out-Null
    Remove-Item $raw
    Invoke-VBox modifymedium disk $vdi --resize ($DiskGB * 1024) | Out-Null
}

# ---------------------------------------------------------------- ssh key + cloud-init seed
if (-not (Test-Path $SshKey)) {
    Write-Step 'Generating builder SSH key'
    & ssh-keygen -q -t ed25519 -N '""' -C 'felos-builder' -f $SshKey
    if (-not (Test-Path $SshKey)) { & ssh-keygen -q -t ed25519 -N '' -C 'felos-builder' -f $SshKey }
}
$pub = (Get-Content "$SshKey.pub" -Raw).Trim()
$ud = (Get-Content "$PSScriptRoot\builder\user-data.in" -Raw).Replace('@SSH_PUBKEY@', $pub)
[IO.File]::WriteAllText((Join-Path $SeedDir 'user-data'), $ud.Replace("`r`n", "`n"))
[IO.File]::WriteAllText((Join-Path $SeedDir 'meta-data'), "instance-id: felos-builder-$(Get-Date -Format yyyyMMddHHmmss)`nlocal-hostname: felos-builder`n")
[IO.File]::WriteAllText((Join-Path $SeedDir 'vendor-data'), "#cloud-config`n{}`n")

# ---------------------------------------------------------------- VM
Write-Step "Creating VM $BuilderVM ($Cpus vCPU, $MemoryMB MB, $DiskGB GB)"
Invoke-VBox createvm --name $BuilderVM --ostype Debian_64 --register --basefolder $VmRoot | Out-Null
Invoke-VBox modifyvm $BuilderVM --memory $MemoryMB --cpus $Cpus --firmware bios `
    --graphicscontroller vmsvga --vram 16 --audio-enabled off --usb-ohci off --rtc-use-utc on `
    --nic1 nat --nat-localhostreachable1 on --nat-pf1 "ssh,tcp,127.0.0.1,$SshPort,,22" `
    --uart1 0x3F8 4 --uart-mode1 file (Join-Path $BuilderDir 'serial.log') --boot1 disk --boot2 none --boot3 none --boot4 none
Invoke-VBox storagectl $BuilderVM --name SATA --add sata --controller IntelAhci --portcount 2
# discard OFF: VirtualBox's TRIM on dynamic VDIs can stall >30 s and the guest then gets I/O errors
Invoke-VBox storageattach $BuilderVM --storagectl SATA --port 0 --device 0 --type hdd --medium $vdi --nonrotational on --discard off
# cloud-init NoCloud datasource fetched over HTTP (10.0.2.2 = host loopback through VirtualBox NAT)
Invoke-VBox setextradata $BuilderVM 'VBoxInternal/Devices/pcbios/0/Config/DmiSystemSerial' "ds=nocloud;s=http://10.0.2.2:$SeedPort/"

# ---------------------------------------------------------------- first boot
Start-WithSeed
Invoke-Provision
