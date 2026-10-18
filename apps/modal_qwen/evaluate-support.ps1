param(
    [string]$OutputDir = 'tmp/t101/saved-v2',
    [string]$Candidates = 'tmp/t97/input-201-300.json',
    [string]$SourceDir = 'tmp/t97/retrieval-201-300-20261006',
    [switch]$Fresh,
    [switch]$SpanReferences
)

# Operational wiring; prompts/selection/evaluation belong to the packages.
$ErrorActionPreference = 'Stop'
if ($env:EDU_LAW_MODAL_ENABLED -ne '1') {
    throw 'Modal usage is paused; see docs/operations/modal-pause-20261008.md'
}
if ($Fresh -and -not $PSBoundParameters.ContainsKey('OutputDir')) {
    $OutputDir = 'tmp/t101/fresh-v1'
}
$taskRepoRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$taskPrevious = @{}
$taskValues = @{
    REMOTE_LLM_BASE_URL = 'https://buihaidang112299--edu-law-qwen35-4b-serve.modal.run/v1'
    WORKFLOW_LLM_PROVIDER = 'QWEN_REMOTE'
    REMOTE_LLM_DEEP_THINKING = '0'
    REMOTE_LLM_TIMEOUT_SECONDS = '600'
    REMOTE_LLM_PLANNER_MAX_TOKENS = '2048'
    REMOTE_LLM_SUPPORT_MAX_TOKENS = '4096'
    BOOKRAG_SUPPORT_MODE = 'DISABLED'
    BOOKRAG_SELECTION_POLICY = 'FUSED'
    BOOKRAG_EVIDENCE_RERANK_MODE = 'DISABLED'
    RETRIEVAL_RERANKER = 'DISABLED'
    PYTHONUTF8 = '1'
}
if ($Fresh) { $taskValues.BOOKRAG_SUPPORT_MODE = 'REQUIREMENT_SUPPORT' }
if ($Fresh -and $SpanReferences) { $taskValues.BOOKRAG_SUPPORT_MODE = 'SPAN_SUPPORT' }
foreach ($taskName in $taskValues.Keys) {
    $taskPrevious[$taskName] = [Environment]::GetEnvironmentVariable($taskName, 'Process')
    [Environment]::SetEnvironmentVariable($taskName, $taskValues[$taskName], 'Process')
}
$taskPreviousToken = [Environment]::GetEnvironmentVariable('REMOTE_LLM_TOKEN', 'Process')
Push-Location -LiteralPath $taskRepoRoot
try {
    $taskSecureToken = ConvertTo-SecureString -String ([IO.File]::ReadAllText(
        (Join-Path $PSScriptRoot '.credentials\remote-token.dpapi')))
    $taskCredential = New-Object System.Net.NetworkCredential('', $taskSecureToken)
    $env:REMOTE_LLM_TOKEN = $taskCredential.Password
    if ($Fresh) {
        & uv run --locked --offline edu-law-eval retrieval-comparison --candidates $Candidates --output-dir $OutputDir --include-hybrid --include-non-grounded --include-support-counterfactual --confirm-live-api
    } else {
        $taskExtraArgs = @()
        if ($SpanReferences) { $taskExtraArgs += '--span-references' }
        & uv run --locked --offline edu-law-eval requirement-support-saved --candidates $Candidates --source-dir $SourceDir --output-dir $OutputDir --confirm-live-api @taskExtraArgs
    }
    $taskExit = $LASTEXITCODE
} finally {
    [Environment]::SetEnvironmentVariable('REMOTE_LLM_TOKEN', $taskPreviousToken, 'Process')
    $taskCredential = $null
    foreach ($taskName in $taskValues.Keys) {
        [Environment]::SetEnvironmentVariable($taskName, $taskPrevious[$taskName], 'Process')
    }
    try {
        & (Join-Path $PSScriptRoot 'stop-containers.ps1') -ReportPath "$OutputDir/qwen-cleanup.json"
    } finally {
        & (Join-Path $PSScriptRoot 'stop-containers.ps1') -AppId 'ap-i7oXL49fCnbDrEle9nRLAs' -ReportPath "$OutputDir/reranker-cleanup.json"
        Pop-Location
    }
}
exit $taskExit
