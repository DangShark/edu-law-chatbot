param(
    [ValidateSet('Smoke', 'Saved', 'Fresh')][string]$Mode = 'Smoke',
    [string]$OutputDir = 'tmp/t99/smoke',
    [string]$BaseUrl = 'https://buihaidang112299--edu-law-vietnamese-reranker-serve.modal.run',
    [string]$Candidates = 'tmp/t97/input-201-300.json'
)

# Auth/process/cleanup wiring only; evaluation and ranking live in packages.
$ErrorActionPreference = 'Stop'
if ($env:EDU_LAW_MODAL_ENABLED -ne '1') {
    throw 'Modal usage is paused; see docs/operations/modal-pause-20261008.md'
}
$taskRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$taskOutput = [IO.Path]::GetFullPath((Join-Path $taskRoot $OutputDir))
$taskTmp = (Join-Path $taskRoot 'tmp') + [IO.Path]::DirectorySeparatorChar
if (-not $taskOutput.StartsWith($taskTmp, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Output must stay under repository tmp/'
}
$taskQwen = Join-Path $taskRoot 'apps\modal_qwen'
$taskPython = Join-Path $taskQwen '.venv\Scripts\python.exe'
$secureToken = ConvertTo-SecureString -String ([IO.File]::ReadAllText(
    (Join-Path $taskQwen '.credentials\remote-token.dpapi')))
$credential = New-Object System.Net.NetworkCredential('', $secureToken)
$taskPreviousMode = $env:RETRIEVAL_RERANKER
$taskPreviousUrl = $env:RERANKER_BASE_URL
$env:RERANKER_TOKEN = $credential.Password
$env:RERANKER_BASE_URL = $BaseUrl
$env:RETRIEVAL_RERANKER = 'VIETNAMESE_REMOTE'
$env:PYTHONUTF8 = '1'
$taskExit = 1
Push-Location -LiteralPath $taskRoot
try {
    if ($Mode -eq 'Smoke') {
        & uv run --locked --offline edu-law-eval cross-encoder-smoke `
            --output ($OutputDir + '/report.json') --confirm-live-api
    } elseif ($Mode -eq 'Saved') {
        & uv run --locked --offline edu-law-eval cross-encoder-saved `
            --candidates $Candidates --source-dir tmp/t97/retrieval-201-300-20261006 `
            --output-dir $OutputDir --confirm-live-api
    } else {
        & (Join-Path $taskQwen 'evaluate-retrieval.ps1') -Candidates $Candidates `
            -OutputDir $OutputDir -IncludeHybrid -IncludeNonGrounded
    }
    $taskExit = $LASTEXITCODE
} finally {
    try {
        $taskAppsJson = & $taskPython -m modal app list --json
        if ($LASTEXITCODE -ne 0) { throw 'App inventory failed' }
        $taskApps = @((ConvertFrom-Json -InputObject ($taskAppsJson -join "`n")) |
            Where-Object { $_.description -eq 'edu-law-vietnamese-reranker' -and $_.state -eq 'deployed' })
        if ($taskApps.Count -ne 1) { throw 'Classifier deployment identity not unique' }
        & (Join-Path $taskQwen 'stop-containers.ps1') -AppId $taskApps[0].app_id `
            -ReportPath ($OutputDir + '/reranker-gpu-cleanup.json')
        if ($LASTEXITCODE -ne 0) { $taskExit = 1 }
    } finally {
        try {
            & (Join-Path $taskQwen 'stop-containers.ps1') `
                -ReportPath ($OutputDir + '/qwen-gpu-cleanup.json')
            if ($LASTEXITCODE -ne 0) { $taskExit = 1 }
        } finally {
            Pop-Location
            Remove-Item Env:\RERANKER_TOKEN -ErrorAction SilentlyContinue
            $credential = $null
            $env:RETRIEVAL_RERANKER = $taskPreviousMode
            $env:RERANKER_BASE_URL = $taskPreviousUrl
        }
    }
}
exit $taskExit
