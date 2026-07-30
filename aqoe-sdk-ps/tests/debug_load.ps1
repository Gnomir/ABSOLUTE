#Requires -Version 7.0
Import-Module "$PSScriptRoot\..\AqoeSDK.psm1" -Force
$fns = Get-ChildItem Function:
$aqoe = $fns | Where-Object { $_.Name -like '*Aqoe*' }
Write-Host "Aqoe functions found: $($aqoe.Count)"
$aqoe | ForEach-Object { Write-Host "  $($_.Name)" }
