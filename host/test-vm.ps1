<#
.SYNOPSIS
  FelOS test VM in VirtualBox (UEFI).

.EXAMPLE
  host\test-vm.ps1 create                  # (re)create FelOS-Test with the newest out\felos-*.iso
  host\test-vm.ps1 start [-Headless]
  host\test-vm.ps1 shot  [-Name boot]      # screenshot -> out\shots\<name>.png
  host\test-vm.ps1 type  -Text "felos"     # type text in the VM (add -Enter)
  host\test-vm.ps1 key   -Text "enter"     # special key: enter, esc, tab, up, down, left, right, f1..f12, super
  host\test-vm.ps1 run   -Text "uname -a"  # run a command as the live user (guest additions)
  host\test-vm.ps1 eject                   # remove the ISO (boot the installed system)
  host\test-vm.ps1 stop | delete
#>
param(
    [Parameter(Position = 0)][ValidateSet('create', 'start', 'shot', 'type', 'key', 'run', 'eject', 'stop', 'delete', 'info')]
    [string]$Action = 'info',
    [string]$Iso,
    [string]$Name,
    [string]$Text,
    [switch]$Enter,
    [switch]$Headless,
    [switch]$Guest,
    [switch]$Accel3D,
    [switch]$Bios,
    [string]$User = 'felos',
    [string]$Password = 'felos',
    [int]$MemoryMB = 4096,
    [int]$Cpus = 4,
    [int]$DiskGB = 40
)
. "$PSScriptRoot\common.ps1"
$vm = $TestVM

function Get-Iso {
    if ($Iso) { return (Resolve-Path $Iso).Path }
    $f = Get-ChildItem $OutDir -Filter 'felos-*.iso' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime | Select-Object -Last 1
    if (-not $f) { throw "no ISO in $OutDir - run host\build-iso.ps1 first" }
    return $f.FullName
}

$scancodes = @{
    'enter' = '1c 9c'; 'esc' = '01 81'; 'tab' = '0f 8f'; 'space' = '39 b9'; 'backspace' = '0e 8e';
    'up' = 'e0 48 e0 c8'; 'down' = 'e0 50 e0 d0'; 'left' = 'e0 4b e0 cb'; 'right' = 'e0 4d e0 cd';
    'super' = 'e0 5b e0 db'; 'f1' = '3b bb'; 'f2' = '3c bc'; 'f10' = '44 c4'; 'f12' = '58 d8';
    'pgdn' = 'e0 51 e0 d1'; 'pgup' = 'e0 49 e0 c9'; 'home' = 'e0 47 e0 c7'; 'end' = 'e0 4f e0 cf'
}

switch ($Action) {
    'create' {
        $isoPath = Get-Iso
        if (Test-VmExists $vm) {
            if (Test-VmRunning $vm) { Invoke-VBox controlvm $vm poweroff | Out-Null; Start-Sleep 3 }
            Invoke-VBox unregistervm $vm --delete
        }
        Write-Step "Creating $vm ($Cpus vCPU, $MemoryMB MB, $DiskGB GB, $(if($Bios){'BIOS'}else{'UEFI'}))"
        Invoke-VBox createvm --name $vm --ostype Debian_64 --register --basefolder $VmRoot | Out-Null
        $fw = 'efi'; if ($Bios) { $fw = 'bios' }
        # 3D off by default: under Hyper-V (NEM) the VMSVGA 3D path gives a black screen
        $a3d = 'off'; if ($Accel3D) { $a3d = 'on' }
        Invoke-VBox modifyvm $vm --memory $MemoryMB --cpus $Cpus --firmware $fw `
            --graphicscontroller vmsvga --vram 128 --accelerate-3d $a3d `
            --nic1 nat --audio-enabled on --audio-controller hda --audio-out on `
            --clipboard-mode bidirectional --drag-and-drop bidirectional `
            --rtc-use-utc on --usb-xhci on --mouse usbtablet --boot1 dvd --boot2 disk --boot3 none --boot4 none
        $disk = Join-Path (Join-Path $VmRoot $vm) "$vm.vdi"
        Invoke-VBox createmedium disk --filename $disk --size ($DiskGB * 1024) --format VDI | Out-Null
        Invoke-VBox storagectl $vm --name SATA --add sata --controller IntelAhci --portcount 2
        Invoke-VBox storageattach $vm --storagectl SATA --port 0 --device 0 --type hdd --medium $disk --nonrotational on
        Invoke-VBox storageattach $vm --storagectl SATA --port 1 --device 0 --type dvddrive --medium $isoPath
        Write-Step "Ready: $isoPath"
    }
    'start' {
        $t = 'gui'; if ($Headless) { $t = 'headless' }
        Invoke-VBox startvm $vm --type $t | Out-Null
        Write-Step "$vm started ($t)"
    }
    'shot' {
        if (-not $Name) { $Name = Get-Date -Format 'HHmmss' }
        $dir = Join-Path $OutDir 'shots'
        New-Item -ItemType Directory -Force $dir | Out-Null
        $png = Join-Path $dir "$Name.png"
        if ($Guest) {
            # grab the X root window from inside the guest (works with 3D acceleration)
            $ErrorActionPreference = 'Continue'
            $py = "import gi; gi.require_version('Gdk','3.0'); from gi.repository import Gdk; w=Gdk.get_default_root_window(); Gdk.pixbuf_get_from_window(w,0,0,w.get_width(),w.get_height()).savev('/tmp/felos-shot.png','png',[],[])"
            $local = Join-Path $BuilderDir 'guest-shot.py'
            [IO.File]::WriteAllText($local, $py, (New-Object System.Text.UTF8Encoding($false)))
            & $VBoxExe guestcontrol $vm copyto --username $User --password $Password $local /tmp/guest-shot.py | Out-Null
            & $VBoxExe guestcontrol $vm run --username $User --password $Password --wait-stdout --wait-stderr `
                --timeout 60000 --putenv DISPLAY=:0 --putenv "XAUTHORITY=/home/$User/.Xauthority" --exe /usr/bin/python3 -- /tmp/guest-shot.py
            & $VBoxExe guestcontrol $vm copyfrom --username $User --password $Password /tmp/felos-shot.png $png | Out-Null
        } else {
            Invoke-VBox controlvm $vm screenshotpng $png
        }
        Write-Output $png
    }
    'type' {
        Invoke-VBox controlvm $vm keyboardputstring $Text
        if ($Enter) { Invoke-VBox controlvm $vm keyboardputscancode 1c 9c }
    }
    'key' {
        $codes = $scancodes[$Text.ToLower()]
        if (-not $codes) { throw "unknown key $Text" }
        Invoke-VBox controlvm $vm keyboardputscancode ($codes -split ' ')
    }
    'run' {
        # The command is sent as a script file (PowerShell 5.1 mangles quotes in native args).
        $ErrorActionPreference = 'Continue'
        $local = Join-Path $BuilderDir 'guest-cmd.sh'
        $body = "#!/bin/bash`nexport DISPLAY=:0 XAUTHORITY=`$HOME/.Xauthority DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/`$(id -u)/bus`ncd `$HOME`n" + $Text.Replace("`r`n", "`n") + "`n"
        [IO.File]::WriteAllText($local, $body, (New-Object System.Text.UTF8Encoding($false)))
        & $VBoxExe guestcontrol $vm copyto --username $User --password $Password $local /tmp/guest-cmd.sh | Out-Null
        & $VBoxExe guestcontrol $vm run --username $User --password $Password --wait-stdout --wait-stderr `
            --timeout 900000 --exe /bin/bash -- /tmp/guest-cmd.sh
    }
    'eject' {
        Invoke-VBox storageattach $vm --storagectl SATA --port 1 --device 0 --type dvddrive --medium emptydrive --forceunmount
        Write-Step 'ISO ejected'
    }
    'stop' { & $VBoxExe controlvm $vm poweroff }
    'delete' {
        if (Test-VmRunning $vm) { Invoke-VBox controlvm $vm poweroff | Out-Null; Start-Sleep 3 }
        Invoke-VBox unregistervm $vm --delete
    }
    'info' {
        if (Test-VmExists $vm) { & $VBoxExe showvminfo $vm --machinereadable | Select-String '^(VMState|firmware|memory|cpus|SATA)' }
        else { 'FelOS-Test does not exist (host\test-vm.ps1 create)' }
    }
}
