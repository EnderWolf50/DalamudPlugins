<#
.SYNOPSIS
Gives a session started inside a plugin checkout the home repo's skills.

.DESCRIPTION
A plugin is its own git repository, which stops Claude Code from loading the home repo's
.claude/skills. For every top-level plugin checkout this script junctions each skill in
skills-lock.json, plus the home repo's own skills for that plugin ($PluginSkills), into the plugin's
.claude/skills and .agents/skills, removes junctions to skills
no longer installed, and lists the links in the plugin's info/exclude so git never reports them.
Rerun it after cloning a plugin or changing the installed skills; it converges and reports a real
folder in a link's place instead of overwriting it.
#>
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'

$Root = Split-Path $PSScriptRoot -Parent
$SkillSource = Join-Path $Root '.agents\skills'
$Skills = @((Get-Content (Join-Path $Root 'skills-lock.json') -Raw | ConvertFrom-Json).skills.PSObject.Properties.Name)
$PluginSkills = @{ AnoMech = @('anomech-scenario') }
$LinkDirs = '.claude\skills', '.agents\skills'
$Marker = '# DalamudPlugins home repo (scripts/link-plugins.ps1)'

function Sync-SkillLinks([string]$Plugin, [string[]]$Skills, [System.Collections.Generic.List[string]]$Report) {
    foreach ($dir in $LinkDirs) {
        $linkDir = Join-Path $Plugin $dir
        New-Item -ItemType Directory -Force -Path $linkDir | Out-Null
        foreach ($skill in $Skills) {
            $link = Join-Path $linkDir $skill
            $target = Join-Path $SkillSource $skill
            $item = Get-Item -LiteralPath $link -Force -ErrorAction SilentlyContinue
            if ($item -and $item.LinkType -eq 'Junction' -and $item.Target -eq $target) { continue }
            if ($item -and $item.LinkType -ne 'Junction') { $Report.Add("conflict: $dir\$skill is a real folder, left alone"); continue }
            if ($item) { $item.Delete() }
            New-Item -ItemType Junction -Path $link -Target $target | Out-Null
            $Report.Add("linked $dir\$skill")
        }
        foreach ($stale in Get-ChildItem -LiteralPath $linkDir -Force | Where-Object { $_.LinkType -eq 'Junction' -and $_.Target -like "$SkillSource\*" -and $_.Name -notin $Skills }) {
            $stale.Delete()
            $Report.Add("unlinked stale $dir\$($stale.Name)")
        }
    }
}

function Sync-Exclude([string]$Plugin, [string[]]$Skills, [System.Collections.Generic.List[string]]$Report) {
    $relative = git -C $Plugin rev-parse --git-path info/exclude
    $path = if ([IO.Path]::IsPathRooted($relative)) { $relative } else { Join-Path $Plugin $relative }
    $want = @($Marker) + @(foreach ($dir in $LinkDirs) { foreach ($skill in $Skills) { '/' + ($dir -replace '\\', '/') + "/$skill" } })
    $have = if (Test-Path -LiteralPath $path) { @(Get-Content -LiteralPath $path) } else { @() }
    $missing = @($want | Where-Object { $_ -notin $have })
    if (-not $missing) { return }
    New-Item -ItemType Directory -Force -Path (Split-Path $path) | Out-Null
    $prefix = if ($have -and ([IO.File]::ReadAllText($path) -notmatch "`n$")) { "`n" } else { '' }
    [IO.File]::AppendAllText($path, $prefix + (($missing -join "`n") + "`n"), [Text.UTF8Encoding]::new($false))
    $Report.Add("excluded $(@($missing | Where-Object { $_ -ne $Marker }).Count) path(s)")
}

$plugins = Get-ChildItem -LiteralPath $Root -Directory | Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName '.git') }
foreach ($plugin in $plugins) {
    $report = [System.Collections.Generic.List[string]]::new()
    $wanted = $Skills + @($PluginSkills[$plugin.Name] | Where-Object { $_ })
    Sync-SkillLinks $plugin.FullName $wanted $report
    Sync-Exclude $plugin.FullName $wanted $report
    $leaked = @(git -C $plugin.FullName status --porcelain --untracked-files=all -- .claude/skills .agents/skills)
    if ($leaked) { $report.Add("NOT HIDDEN from git: $($leaked -join '; ')") }
    $status = if ($report | Where-Object { $_ -match '^(conflict|NOT HIDDEN)' }) { 'ATTENTION' } elseif ($report.Count) { 'updated' } else { 'ok' }
    '{0,-24} {1,-9} {2}' -f $plugin.Name, $status, ($report -join ', ')
}
