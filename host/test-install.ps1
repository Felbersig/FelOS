<#
.SYNOPSIS
  Drives the FelOS Calamares installer inside the FelOS-Test VM with the keyboard
  (erase disk, test user), taking a screenshot at every step into out\shots\install-*.png.
  The VM must be on the live desktop with the installer window open.

  Test account created: fredt / felos  (only letters that are identical in QWERTY and AZERTY)
#>
param([int]$Pause = 4)
. "$PSScriptRoot\common.ps1"
$vm = $TestVM
$shots = Join-Path $OutDir 'shots'
New-Item -ItemType Directory -Force $shots | Out-Null

function Keys([string]$codes) { & $VBoxExe controlvm $vm keyboardputscancode ($codes -split ' ') | Out-Null }
function Send-Text([string]$text) { & $VBoxExe controlvm $vm keyboardputstring $text | Out-Null }
function Shot([string]$name) { & $VBoxExe controlvm $vm screenshotpng (Join-Path $shots "install-$name.png") | Out-Null; Write-Info "shot $name" }
function Next { Keys '38 31 b1 b8'; Start-Sleep $Pause }   # Alt+N
$Tab = '0f 8f'; $Space = '39 b9'; $Enter = '1c 9c'

Write-Step 'Welcome -> Location -> Keyboard'
Shot '1-welcome'; Next; Shot '2-location'; Next; Shot '3-keyboard'
Write-Step 'Partitions: erase disk'
Next
Keys $Tab; Start-Sleep 1; Keys $Tab; Start-Sleep 1; Keys $Tab; Start-Sleep 1; Keys $Space; Start-Sleep 3
Shot '4-partitions'
Write-Step 'Users'
Next
Send-Text 'Fred Test'; Start-Sleep 1
Keys $Tab; Start-Sleep 1; Keys $Tab; Start-Sleep 1; Keys $Tab; Start-Sleep 1
Send-Text 'felos'; Keys $Tab; Start-Sleep 1; Send-Text 'felos'; Keys $Tab; Start-Sleep 1; Keys $Space; Start-Sleep 2
Shot '5-users'
Write-Step 'Desktop -> Summary'
Next; Shot '6-desktop'; Next; Shot '7-summary'
Write-Step 'Install'
Keys '38 17 97 b8'; Start-Sleep 3; Shot '8-confirm'; Keys $Enter
Write-Step 'Installer running - follow with: host\test-vm.ps1 shot'
