param([ValidateSet('Warm', 'Smoke', 'Api')][string]$Mode = 'Smoke')

# Operational wiring only; provider/workflow logic is the package's public API.
$ErrorActionPreference = 'Stop'
if ($env:EDU_LAW_MODAL_ENABLED -ne '1') {
    throw 'Modal usage is paused; see docs/operations/modal-pause-20261008.md'
}
$repoRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$tokenFile = Join-Path $PSScriptRoot '.credentials\remote-token.dpapi'
if (-not (Test-Path -LiteralPath $tokenFile -PathType Leaf)) {
    throw 'Encrypted Modal host token is missing. Follow the Modal runbook.'
}
$protectedToken = [System.IO.File]::ReadAllText($tokenFile)
$secureToken = ConvertTo-SecureString -String $protectedToken
$tokenCredential = New-Object System.Net.NetworkCredential('', $secureToken)
$env:REMOTE_LLM_TOKEN = $tokenCredential.Password
$env:REMOTE_LLM_BASE_URL = 'https://buihaidang112299--edu-law-qwen35-4b-serve.modal.run/v1'
$env:WORKFLOW_LLM_PROVIDER = 'QWEN_REMOTE'
$env:REMOTE_LLM_DEEP_THINKING = '0'
$env:REMOTE_LLM_TIMEOUT_SECONDS = '600'
$env:PYTHONUTF8 = '1'
Push-Location -LiteralPath $repoRoot
try {
    $healthUri = $env:REMOTE_LLM_BASE_URL -replace '/v1$', '/health'
    $health = Invoke-RestMethod -Uri $healthUri `
        -Headers @{Authorization = "Bearer $env:REMOTE_LLM_TOKEN"} -TimeoutSec 600
    if ($health.status -ne 'READY') { throw 'Modal model is not ready.' }
    if ($Mode -eq 'Warm') {
        $health | ConvertTo-Json -Depth 5
        $result = 0
    } elseif ($Mode -eq 'Smoke') {
        # Explicit non-existent dotenv path: smoke uses only process environment.
        & uv run --locked --offline edu-law-rag workflow-provider-smoke `
            --env-file tmp/t81/modal-smoke-no-dotenv --confirm-live-api
        $result = $LASTEXITCODE
    } else {
        & uv run --locked --offline uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
        $result = $LASTEXITCODE
    }
} finally {
    Pop-Location
    Remove-Item Env:\REMOTE_LLM_TOKEN -ErrorAction SilentlyContinue
    $tokenCredential = $null
}
exit $result
