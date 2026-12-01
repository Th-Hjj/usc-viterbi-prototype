# Start the Unreal editor for this project with its MCP server on port 8010.
# The Hangzhou project uses the engine default (8000); a separate port keeps the two editors apart,
# so an agent working in one repository cannot write into the other project's editor.
# Usage (from the repository root):  .\Tools\unreal\start_editor.ps1
param(
    [string]$UE = 'E:\Unreal\UE_5.9',
    [int]$Port = 8010
)
$Project = (Resolve-Path (Join-Path $PSScriptRoot '..\..\Game\USCViterbi.uproject')).Path
$Editor = Join-Path $UE 'Engine\Binaries\Win64\UnrealEditor.exe'
if (-not (Test-Path $Editor)) { throw "Unreal editor not found: $Editor" }
Start-Process -FilePath $Editor -ArgumentList @("`"$Project`"", '-ModelContextProtocolStartServer', "-ModelContextProtocolPort=$Port")
Write-Host "Editor starting. MCP endpoint: http://127.0.0.1:$Port/mcp"
