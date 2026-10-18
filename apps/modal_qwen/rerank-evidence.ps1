param(
    [string]$Candidates = 'tmp/t97/input-201-300.json',
    [string]$SourceDir = 'tmp/t97/retrieval-201-300-20261006',
    [string]$OutputDir = 'tmp/t98/saved-rerank-v1',
    [int]$MaxNewInputs = 0
)

# Operational wiring; ranking/scoring/checkpoints belong to public package APIs.
$ErrorActionPreference = 'Stop'
if ($env:EDU_LAW_MODAL_ENABLED -ne '1') {
    throw 'Modal usage is paused; see docs/operations/modal-pause-20261008.md'
}
$taskRepoRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$secureToken = ConvertTo-SecureString -String ([IO.File]::ReadAllText(
    (Join-Path $PSScriptRoot '.credentials\remote-token.dpapi')))
$credential = New-Object System.Net.NetworkCredential('', $secureToken)
$env:REMOTE_LLM_TOKEN = $credential.Password
$env:REMOTE_LLM_BASE_URL = 'https://buihaidang112299--edu-law-qwen35-4b-serve.modal.run/v1'
$env:WORKFLOW_LLM_PROVIDER = 'QWEN_REMOTE'
$env:REMOTE_LLM_DEEP_THINKING = '0'
$env:PYTHONUTF8 = '1'
$result = 1
Push-Location -LiteralPath $taskRepoRoot
try {
    $taskArgs = @('run', '--locked', '--offline', 'edu-law-eval', 'evidence-rerank-saved',
        '--candidates', $Candidates, '--source-dir', $SourceDir,
        '--output-dir', $OutputDir, '--confirm-live-api')
    if ($MaxNewInputs -gt 0) { $taskArgs += @('--max-new-inputs', $MaxNewInputs) }
    & uv @taskArgs
    $result = $LASTEXITCODE
} finally {
    try {
        & (Join-Path $PSScriptRoot 'stop-containers.ps1') `
            -ReportPath ($OutputDir.TrimEnd('/') + '/gpu-cleanup.json')
        if ($LASTEXITCODE -ne 0) { $result = 1 }
    } finally {
        Pop-Location
        Remove-Item Env:\REMOTE_LLM_TOKEN -ErrorAction SilentlyContinue
        $credential = $null
    }
}
exit $result
