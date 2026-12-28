# Tzacol launcher for Windows (PowerShell 5.1 and 7). It only needs Docker Desktop: the generator runs in a container
# that sees this project and nothing else, and this script starts the environment. ASCII only, for PowerShell 5.1.
$ErrorActionPreference = 'Stop'

$Root = $PSScriptRoot
$Project = (Get-Location).ProviderPath
$Version = (Get-Content -LiteralPath (Join-Path $Root 'VERSION') -Raw).Trim()
$Image = "tzacol:$Version"
$Generated = Join-Path $Project '.devcontainer'
$ComposeFile = Join-Path $Generated 'docker-compose.yml'
$EnvFile = Join-Path $Generated '.env'

function Show-Usage {
  @'
Usage: tzacol.ps1 <command>     (run it inside your project)

  init [--advanced]         asks about the project and writes tzacol.json
       [--yes]              writes it with what it detects, without asking
  check                     says what would be generated, without writing
  up [--overwrite]          generates what is missing, builds and starts the environment
     [--lan [NAMES]]        opens ports of the project to your network, until the next up without it
     [--bridge FOLDER]      where the bridge lives on this computer (remembered)
     [--ca FILE]            adds a company root certificate (.crt, PEM)
     [--empty]              starts the new version of a database without the data of the previous one
  upgrade                   the same as up, after updating Tzacol
  shell                     opens a terminal inside
  down                      stops the environment; data stays
  backup                    saves a copy of the databases in the bridge
  backup list               the copies there are
  restore NAME|latest       puts one back, after saving what there is now [--yes]
  bridge list|read|send|reply ...
                            messages with the agent inside the container
  version

Language of the questions: $env:TZACOL_LANG = 'es' or 'en'.
'@
}

function Stop-Tzacol([string]$Message) {
  [Console]::Error.WriteLine("tzacol: $Message")
  exit 1
}

# PowerShell 5.1 turns what a program writes to stderr into an error when it is redirected; the exit code decides.
function Invoke-Quiet([scriptblock]$Block) {
  $ErrorActionPreference = 'Continue'
  $output = & $Block 2>$null
  return $output
}

function Assert-Docker {
  if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { Stop-Tzacol 'Docker is not installed. See https://docs.docker.com/get-started/get-docker/' }
  Invoke-Quiet { docker info } | Out-Null
  if ($LASTEXITCODE -ne 0) { Stop-Tzacol 'Docker is not answering. Start Docker Desktop and try again.' }
}

# The image carries a fingerprint of its sources, so an update of Tzacol always rebuilds it.
function Assert-Image {
  $lines = foreach ($item in 'VERSION', 'generator', 'src', 'catalog', 'template') {
    Get-ChildItem -LiteralPath (Join-Path $Root $item) -Recurse -File | Where-Object { $_.Extension -ne '.pyc' } |
      ForEach-Object { "$($_.FullName.Substring($Root.Length)) $((Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash)" }
  }
  $sha = [System.Security.Cryptography.SHA256]::Create()
  $bytes = [System.Text.Encoding]::UTF8.GetBytes((($lines | Sort-Object) -join "`n"))
  $want = [System.BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-', '').ToLower()
  $have = Invoke-Quiet { docker image inspect --format '{{index .Config.Labels \"tzacol.sources\"}}' $Image }
  if ($PSVersionTable.PSVersion.Major -ge 7 -and "$have" -ne $want) {
    $have = Invoke-Quiet { docker image inspect --format '{{index .Config.Labels "tzacol.sources"}}' $Image }
  }
  if ("$have".Trim() -ne $want) {
    Write-Host "Preparing Tzacol $Version..."
    docker build -q -t $Image --label "tzacol.sources=$want" -f (Join-Path $Root 'generator/Dockerfile') $Root | Out-Null
    if ($LASTEXITCODE -ne 0) { Stop-Tzacol 'the generator image could not be built.' }
  }
}

function Get-Language {
  $wanted = if ($env:TZACOL_LANG) { $env:TZACOL_LANG } else { (Get-Culture).TwoLetterISOLanguageName }
  if ($wanted -like 'es*') { return 'es' }
  return 'en'
}

function Get-GitValue([string]$Key) {
  if (-not (Get-Command git -ErrorAction SilentlyContinue)) { return '' }
  return "$(Invoke-Quiet { git config --global $Key })".Trim()
}

function Get-UsedPorts {
  $listeners = [System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
  return (@($listeners | ForEach-Object { $_.Port }) | Sort-Object -Unique) -join ','
}

function Get-TerminalFlag {
  if ([Console]::IsInputRedirected -or [Console]::IsOutputRedirected) { return '-i' }
  return '-it'
}

# The address other computers use.
function Get-LanAddress {
  $ErrorActionPreference = 'SilentlyContinue'
  $network = Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway } | Select-Object -First 1
  return "$(@($network.IPv4Address)[0].IPAddress)"
}

# With -Captured the output is for this script, so it does not get the format of a terminal.
function Invoke-Generator([string[]]$Arguments, [string]$Bridge = '', [string]$LanAddress = '', [string]$Copies = '', [switch]$Captured) {
  $flag = if ($Captured) { '-i' } else { Get-TerminalFlag }
  $run = @('run', '--rm', $flag, '--network', 'none', '-v', "${Project}:/project",
    '-e', 'TZACOL_PROJECT=/project', '-e', "TZACOL_PROJECT_NAME=$(Split-Path $Project -Leaf)", '-e', "TZACOL_LANG=$(Get-Language)",
    '-e', "TZACOL_VOLUMES=$(@(docker volume ls -q --filter name=-tzacol_) -join ',')",
    '-e', "TZACOL_USED_PORTS=$(Get-UsedPorts)", '-e', "TZACOL_LAN_IP=$LanAddress", '-e', "TZACOL_GIT_NAME=$(Get-GitValue 'user.name')", '-e', "TZACOL_GIT_EMAIL=$(Get-GitValue 'user.email')")
  if ($Bridge) { $run += @('-e', "TZACOL_BRIDGE=$Bridge") }
  if ($Copies) { $run += @('-v', "${Copies}:/copies", '-e', 'TZACOL_COPIES=/copies') }
  $run += $Image
  $run += $Arguments
  docker @run
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

function Assert-Environment {
  if (-not (Test-Path -LiteralPath $ComposeFile)) { Stop-Tzacol 'there is no environment here yet. Run: tzacol init, then tzacol up' }
}

function Get-BridgeFolder {
  if (Test-Path -LiteralPath $EnvFile) {
    foreach ($line in Get-Content -LiteralPath $EnvFile -Encoding UTF8) {
      if ($line -match '^TZACOL_BRIDGE="(.*)"$') { return ($Matches[1] -replace '\\(.)', '$1') }
    }
  }
  foreach ($line in Get-Content -LiteralPath $ComposeFile -Encoding UTF8) {
    if ($line -match '^name: (.*)-tzacol$') { return (Join-Path (Split-Path $Project -Parent) "$($Matches[1])-bridge") }
  }
}

function Invoke-Compose([string[]]$Arguments) {
  docker compose -f $ComposeFile @Arguments
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

function Start-Environment([string[]]$Options) {
  $generate = @('generate'); $bridge = ''; $ca = ''; $address = ''
  for ($i = 0; $i -lt $Options.Count; $i++) {
    $next = if ($i + 1 -lt $Options.Count) { $Options[$i + 1] } else { '' }
    switch ($Options[$i]) {
      '--overwrite' { $generate += '--overwrite' }
      '--empty' { $generate += '--empty' }
      '--lan' {
        $address = Get-LanAddress
        if ($next -and -not $next.StartsWith('--')) { $generate += "--lan=$next"; $i++ } else { $generate += '--lan=' }
      }
      '--bridge' {
        if (-not $next) { Stop-Tzacol '--bridge needs a folder' }
        # Docker accepts forward slashes on Windows, and they need no escaping in the .env file.
        $bridge = (New-Item -ItemType Directory -Path $next -Force).FullName.Replace('\', '/'); $i++
      }
      '--ca' {
        if (-not $next -or -not (Test-Path -LiteralPath $next -PathType Leaf)) { Stop-Tzacol '--ca needs a file that exists' }
        $ca = $next; $i++
      }
      default { Stop-Tzacol "unknown option: $($Options[$i])" }
    }
  }
  if ($ca) {
    $certificate = [System.IO.File]::ReadAllText((Resolve-Path -LiteralPath $ca).ProviderPath)
    if ($certificate -notmatch 'BEGIN CERTIFICATE') { Stop-Tzacol "$ca is not a PEM certificate (it must contain BEGIN CERTIFICATE)" }
  }
  Invoke-Generator $generate $bridge
  if ($ca) { [System.IO.File]::WriteAllText((Join-Path $Generated 'certs/company.crt'), $certificate.Replace("`r`n", "`n")) }
  $folder = Get-BridgeFolder
  foreach ($name in 'in', 'out', 'backup', 'backup/databases') { New-Item -ItemType Directory -Path (Join-Path $folder $name) -Force | Out-Null }
  Invoke-Compose @('up', '-d', '--build', '--wait')
  Invoke-Compose @('exec', '-T', 'app', 'tz-setup')
  Write-Host ''
  Write-Host "Ready. Bridge: $folder"
  Invoke-Generator @('ports') '' $address
  Write-Host 'Next: tzacol.ps1 shell, or open the folder in your editor and choose "Reopen in Container".'
  $loaded = $false
  if (Get-Command ssh-add -ErrorAction SilentlyContinue) {
    Invoke-Quiet { ssh-add -l } | Out-Null
    $loaded = $LASTEXITCODE -eq 0
  }
  if (-not $loaded) {
    Write-Host "Note: there is no SSH key loaded on this computer, so git push will not work inside. See $(Join-Path $Root 'docs/ssh.md')"
  }
}

# Each database brings its own backup.sh, which runs in its container: the client is always of the version of the server.
function Invoke-InDatabase([string]$Action, [string]$Database, [string]$Copy, [string]$Problem) {
  $inside = "${Database}:/tmp/tzacol-copy"
  $steps = @(
    , @('exec', '-T', $Database, 'rm', '-rf', '/tmp/tzacol-copy')
    , @('cp', (Join-Path $Root "catalog/databases/$Database/backup.sh"), "${Database}:/tmp/tzacol-backup.sh")
  )
  if ($Action -eq 'restore') { $steps += , @('cp', (Join-Path $Copy $Database), $inside) }
  $steps += , @('exec', '-T', $Database, 'bash', '/tmp/tzacol-backup.sh', $Action, '/tmp/tzacol-copy')
  if ($Action -eq 'save') { $steps += , @('cp', $inside, (Join-Path $Copy $Database)) }
  $steps += , @('exec', '-T', $Database, 'rm', '-rf', '/tmp/tzacol-copy')
  foreach ($step in $steps) {
    docker compose -f $ComposeFile @step | Out-Host
    if ($LASTEXITCODE -ne 0) { Stop-Tzacol $Problem }
  }
}

function Get-CopiesFolder {
  Assert-Environment
  return (New-Item -ItemType Directory -Path (Join-Path (Get-BridgeFolder) 'backup/databases') -Force).FullName
}

function Save-Copy([string]$Copies, [string]$Name) {
  $databases = @(Invoke-Generator @('copies', 'databases') -Copies $Copies -Captured)
  Invoke-Compose (@('up', '-d', '--no-recreate', '--wait') + $databases)
  $copy = (New-Item -ItemType Directory -Path (Join-Path $Copies $Name)).FullName
  foreach ($database in $databases) {
    Write-Host "Copying $database..."
    Invoke-InDatabase 'save' $database $copy "$database could not be copied. $copy is incomplete: you can delete it."
  }
  Invoke-Generator @('copies', 'note', $Name) -Copies $Copies
}

# Docker would tell every file it moves.
function Invoke-WithoutProgress([scriptblock]$Block) {
  $before = $env:COMPOSE_PROGRESS
  try { $env:COMPOSE_PROGRESS = 'quiet'; & $Block } finally { $env:COMPOSE_PROGRESS = $before }
}

function Invoke-Backup([string[]]$Arguments) {
  $copies = Get-CopiesFolder
  if (-not $Arguments) { Save-Copy $copies (Get-Date -Format 'yyyy-MM-dd-HHmmss'); Write-Host "In: $copies" }
  elseif ($Arguments[0] -eq 'list') { Invoke-Generator @('copies', 'list') -Copies $copies }
  else { Stop-Tzacol "unknown option: $($Arguments[0])" }
}

function Invoke-Restore([string[]]$Arguments) {
  $copies = Get-CopiesFolder
  $picked = "$(Invoke-Generator (@('copies', 'choose') + $Arguments) -Copies $copies -Captured)".Trim() -split ' '
  $before = "$(Get-Date -Format 'yyyy-MM-dd-HHmmss')-before-restore"
  Save-Copy $copies $before
  foreach ($database in @($picked | Select-Object -Skip 1)) {
    Write-Host "Restoring $database..."
    Invoke-InDatabase 'restore' $database (Join-Path $copies $picked[0]) "$database could not be restored. To go back: tzacol.ps1 restore $before"
  }
  Write-Host "Done. To go back to what there was: tzacol.ps1 restore $before"
}

function Invoke-Bridge([string[]]$Arguments) {
  Assert-Environment
  $folder = Get-BridgeFolder
  if (-not (Test-Path -LiteralPath (Join-Path $folder 'in'))) { Stop-Tzacol 'the bridge does not exist yet. Run: tzacol up' }
  # Files to send are read from the current folder.
  $run = @('run', '--rm', (Get-TerminalFlag), '--network', 'none', '-v', "${Project}:/project:ro", '-w', '/project',
    '-v', "$(Join-Path $folder 'in'):/bridge/in", '-v', "$(Join-Path $folder 'out'):/bridge/out:ro",
    '-e', 'TZ_IN_DIR=/bridge/in', '-e', 'TZ_OUT_DIR=/bridge/out',
    '-e', "TZ_BRIDGE_SHOWN=$folder", $Image, 'bridge')
  $run += $Arguments
  docker @run
  exit $LASTEXITCODE
}

$command = if ($args.Count) { [string]$args[0] } else { 'help' }
$rest = @($args | Select-Object -Skip 1 | ForEach-Object { [string]$_ })
switch ($command) {
  { $_ -in 'help', '-h', '--help' } { Show-Usage }
  { $_ -in 'version', '--version' } { $Version }
  { $_ -in 'init', 'check' } { Assert-Docker; Assert-Image; Invoke-Generator (@($command) + $rest) }
  { $_ -in 'up', 'upgrade' } { Assert-Docker; Assert-Image; Start-Environment $rest }
  'shell' { Assert-Docker; Assert-Environment; docker compose -f $ComposeFile exec app bash @rest }
  'down' { Assert-Docker; Assert-Environment; Invoke-Compose (@('down') + $rest) }
  'backup' { Assert-Docker; Assert-Image; Invoke-WithoutProgress { Invoke-Backup $rest } }
  'restore' { Assert-Docker; Assert-Image; Invoke-WithoutProgress { Invoke-Restore $rest } }
  'bridge' { Assert-Docker; Assert-Image; Invoke-Bridge $rest }
  default { [Console]::Error.WriteLine("tzacol: unknown command: $command"); Show-Usage; exit 2 }
}
