param(
    [string]$OutputDir = 'tmp/t83/retrieval-bookrag-adaptive-20261004',
    [string]$Candidates = 'data/benchmarks/archive/v1/gold-300-candidates-v1.json',
    [switch]$RetryErrors,
    [switch]$IncludeHybrid,
    [switch]$IncludeRouterOnly,
    [switch]$IncludeNonGrounded,
    [ValidateSet('DISABLED', 'RELEVANCE', 'FACET_COVERAGE')]
    [string]$RerankMode = 'DISABLED'
)

# Operational wiring only; all evaluation behavior belongs to edu_law_eval.
$ErrorActionPreference = 'Stop'
if ($env:EDU_LAW_MODAL_ENABLED -ne '1') {
    throw 'Modal usage is paused; see docs/operations/modal-pause-20261008.md'
}
$repoRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$secureToken = ConvertTo-SecureString -String ([IO.File]::ReadAllText(
    (Join-Path $PSScriptRoot '.credentials\remote-token.dpapi')))
$credential = New-Object System.Net.NetworkCredential('', $secureToken)
$env:REMOTE_LLM_TOKEN = $credential.Password
$env:REMOTE_LLM_BASE_URL = 'https://buihaidang112299--edu-law-qwen35-4b-serve.modal.run/v1'
$env:WORKFLOW_LLM_PROVIDER = 'QWEN_REMOTE'
$env:REMOTE_LLM_DEEP_THINKING = '0'
$env:REMOTE_LLM_TIMEOUT_SECONDS = '600'
$env:PYTHONUTF8 = '1'
$taskPreviousRerankMode = $env:BOOKRAG_EVIDENCE_RERANK_MODE
$env:BOOKRAG_EVIDENCE_RERANK_MODE = $RerankMode
Push-Location -LiteralPath $repoRoot
try {
    $cliArgs = @('run', '--locked', '--offline', 'edu-law-eval', 'retrieval-comparison',
        '--candidates', $Candidates,
        '--output-dir', $OutputDir, '--confirm-live-api')
    if ($RetryErrors) { $cliArgs += '--retry-errors' }
    if ($IncludeHybrid) { $cliArgs += '--include-hybrid' }
    if ($IncludeRouterOnly) { $cliArgs += '--include-router-only' }
    if ($IncludeNonGrounded) { $cliArgs += '--include-non-grounded' }
    & uv @cliArgs
    $result = $LASTEXITCODE
} finally {
    Pop-Location
    Remove-Item Env:\REMOTE_LLM_TOKEN -ErrorAction SilentlyContinue
    $credential = $null
    $env:BOOKRAG_EVIDENCE_RERANK_MODE = $taskPreviousRerankMode
}
exit $result
