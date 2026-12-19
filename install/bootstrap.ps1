# Windows PowerShell 5.1, no admin rights, no changes to execution policy.
[CmdletBinding()]
param(
  [string]$Root = "$env:LOCALAPPDATA\VideoDirector\studio-v1",
  [string]$SkillsDir,
  [switch]$NoPath,
  [switch]$Repair,
  [switch]$NoBlender,
  [switch]$SkillsOnly,
  [switch]$TestRender
)
$ErrorActionPreference = 'Stop'
if ($SkillsOnly -and ($TestRender -or $Repair -or $NoBlender)) { throw 'Use -SkillsOnly on its own, or omit it to configure the runtime.' }
if (-not [Environment]::Is64BitOperatingSystem -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') {
  throw 'Use 64-bit PowerShell on Windows 10/11 x64.'
}
foreach ($name in 'curl.exe','tar.exe') {
  if (-not (Test-Path "$env:SystemRoot\System32\$name")) { throw "$name is required. Update Windows 10 (1803+) or use Windows 11." }
}
if (-not $SkillsDir) {
  if ($env:CODEX_HOME) { $SkillsDir = Join-Path $env:CODEX_HOME 'skills' }
  else { $SkillsDir = Join-Path $env:USERPROFILE '.codex\skills' }
}
$Root = [IO.Path]::GetFullPath($Root)
$SkillsDir = [IO.Path]::GetFullPath($SkillsDir)
if ($Root -eq [IO.Path]::GetPathRoot($Root) -or $Root.Contains(';')) { throw 'Use a dedicated install directory, without semicolons.' }
if (!(Test-Path -LiteralPath (Join-Path $Root 'install.lock'))) {
  foreach ($part in 'python','bin','manim','tex','ffmpeg','browser','node','blender','cinetic','web','sculta','runtime-skills') {
    if (Test-Path -LiteralPath (Join-Path $Root $part)) {
      throw "Existing folder $Root\$part is not managed by this installer. Choose a new -Root."
    }
  }
}
$cache = Join-Path $Root downloads
$null = [IO.Directory]::CreateDirectory($cache)
$python = Join-Path $Root 'python\python.exe'
$archive = Join-Path $cache py.tar.gz
$sha = '51ce1061f62891598a63d3adefd55d4e6381ac82f2d2dbc7fe352511789831da'
function Get-ArchiveDigest([string]$Filename) {
  $stream = [IO.File]::OpenRead($Filename)
  $hash = [Security.Cryptography.SHA256]::Create()
  try { return [BitConverter]::ToString($hash.ComputeHash($stream)).Replace('-','') }
  finally { $stream.Dispose(); $hash.Dispose() }
}
function Confirm-PythonArchive {
  return ((Test-Path -LiteralPath $archive -PathType Leaf) -and ((Get-ArchiveDigest $archive) -eq $sha))
}
$lock = [IO.File]::Open((Join-Path $Root 'install.lock'), 'OpenOrCreate','ReadWrite','None')
try {
  Write-Host "[1/7] Video Director / Windows x64 / Python 3.12.16"
  $marker = Join-Path $Root 'python\.vd-build'
  if ($Repair -or !(Test-Path -LiteralPath $python) -or !(Test-Path -LiteralPath $marker) -or (Get-Content -LiteralPath $marker -Raw).Trim() -ne $sha) {
    if (!(Confirm-PythonArchive)) {
      $sources = @(
        'https://api.github.com/repos/astral-sh/python-build-standalone/releases/assets/887276100',
        'https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.12.16%2B20261215-x86_64-pc-windows-msvc-install_only_stripped.tar.gz'
      )
      foreach ($url in $sources) {
        & "$env:SystemRoot\System32\curl.exe" --fail --location --proto '=https' --connect-timeout 15 --max-time 600 --speed-limit 4096 --speed-time 60 --retry 1 -H 'Accept: application/octet-stream' --output "$archive.part" $url
        if ($LASTEXITCODE -eq 0 -and (Get-ArchiveDigest "$archive.part") -eq $sha) {
          Move-Item -LiteralPath "$archive.part" -Destination $archive -Force
          break
        }
      }
    }
    if (!(Confirm-PythonArchive)) { throw "Python unavailable or checksum failed. Retry or put the pinned py.tar.gz in $cache" }
    & "$env:SystemRoot\System32\tar.exe" -xf $archive -C $Root
    if ($LASTEXITCODE -ne 0) { throw 'Python extraction failed.' }
    Set-Content -LiteralPath $marker -Value $sha -Encoding ASCII
  }
  $options = @()
  if ($NoBlender) { $options += '--no-blender' }
  if ($SkillsOnly) { $options += '--skills-only' }
  if ($NoPath) { $options += '--no-path' }
  if ($Repair) { $options += '--repair' }
  if ($TestRender) { $options += '--test-render' }
  & $python -I -B -X utf8 "$PSScriptRoot\setup.py" --root $Root --skills $SkillsDir @options
  if ($LASTEXITCODE -ne 0) { throw "Installer returned $LASTEXITCODE" }
} finally {
  $lock.Dispose()
}
