# Make the project skills visible to Claude Code, which reads .claude/skills, without keeping two copies.
# .agents/skills is the single source; .claude/skills is a directory junction to it and is not tracked by Git.
# Run once after cloning (from the repository root):  .\Tools\setup_links.ps1
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Target = Join-Path $Root '.agents\skills'
$Link = Join-Path $Root '.claude\skills'
New-Item -ItemType Directory -Force (Join-Path $Root '.claude') | Out-Null
if (Test-Path $Link) { Write-Host ".claude\skills already exists"; exit 0 }
New-Item -ItemType Junction -Path $Link -Target $Target | Out-Null
Write-Host "Linked $Link -> $Target"
