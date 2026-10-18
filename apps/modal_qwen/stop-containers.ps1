param(
    [string]$ReportPath = 'tmp/modal-gpu-cleanup.json',
    [string]$AppId = 'ap-WkAAZ6yL8ZLyGh4QfFYJbU'
)

$ErrorActionPreference = 'Stop'
$taskRepoRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$taskReport = [IO.Path]::GetFullPath((Join-Path $taskRepoRoot $ReportPath))
$taskTempRoot = (Join-Path $taskRepoRoot 'tmp') + [IO.Path]::DirectorySeparatorChar
if (-not $taskReport.StartsWith($taskTempRoot, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Cleanup report must stay under repository tmp/'
}
$taskPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if ($AppId -notmatch '^ap-[A-Za-z0-9]+$') { throw 'Invalid Modal app ID' }
$taskAppId = $AppId
$taskBeforeJson = & $taskPython -m modal container list --app-id $taskAppId --json
if ($LASTEXITCODE -ne 0) { throw 'Container inventory failed' }
$taskBefore = @((ConvertFrom-Json -InputObject ($taskBeforeJson -join "`n")) |
    Where-Object { $null -ne $_ })
$taskStopped = @()
foreach ($taskContainer in $taskBefore) {
    if ($taskContainer.app_id -ne $taskAppId) { throw 'Unexpected app in inventory' }
    & $taskPython -m modal container stop $taskContainer.container_id --graceful --yes
    if ($LASTEXITCODE -ne 0) { throw 'Container graceful stop failed' }
    $taskStopped += $taskContainer.container_id
}
$taskAfter = @()
for ($taskPoll = 0; $taskPoll -lt 12; $taskPoll++) {
    $taskAfterJson = & $taskPython -m modal container list --app-id $taskAppId --json
    if ($LASTEXITCODE -ne 0) { throw 'Container verification failed' }
    $taskAfter = @((ConvertFrom-Json -InputObject ($taskAfterJson -join "`n")) |
        Where-Object { $null -ne $_ })
    if ($taskAfter.Count -eq 0) { break }
    # Modal removal is asynchronous; a successful stop is not yet proof of idle.
    Start-Sleep -Seconds 2
}
[IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($taskReport)) | Out-Null
[ordered]@{
    verifiedAtUtc = [DateTime]::UtcNow.ToString('o')
    appId = $taskAppId
    containersBefore = $taskBefore
    gracefulStopped = $taskStopped
    containersAfter = $taskAfter
} | ConvertTo-Json -Depth 8 | Set-Content -Encoding utf8 -LiteralPath $taskReport
Write-Output ('Stopped containers: ' + $taskStopped.Count)
Write-Output ('Remaining containers: ' + $taskAfter.Count)
if ($taskAfter.Count -ne 0) { throw 'Container remains; recheck required' }
