[CmdletBinding()]
param(
    [string]$Blender = (Join-Path $env:ProgramFiles 'Blender Foundation\Blender 5.3\blender.exe')
)

$ErrorActionPreference = 'Stop'
$env:BLENDERMCP_NO_UPDATE_CHECK = '1'
$env:DISABLE_TELEMETRY = 'true'
Start-Process -FilePath $Blender -WorkingDirectory (Resolve-Path "$PSScriptRoot\..\..").Path -PassThru
