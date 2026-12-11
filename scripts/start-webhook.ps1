# Start or reuse the local webhook gateway and Smee relay, then sync GitHub.
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $repoRoot
try {
    $runtimeRoot = Join-Path $repoRoot '.jenkins-local'
    $pythonExe = Join-Path $repoRoot '.venv\Scripts\python.exe'
    $relayScript = Join-Path $runtimeRoot 'relay\node_modules\smee-client\bin\smee.js'
    $configPath = Join-Path $runtimeRoot 'webhook-config.json'
    foreach ($requiredPath in @($pythonExe, $relayScript, $configPath)) {
        if (-not (Test-Path -LiteralPath $requiredPath)) { throw "Missing $requiredPath. See docs/github-webhook.md." }
    }
    Get-Command gh, node -ErrorAction Stop | Out-Null
    if (-not (Get-NetTCPConnection -State Listen -LocalPort 8080 -ErrorAction SilentlyContinue)) {
        throw 'Start Jenkins before starting the webhook services.'
    }
    & $pythonExe -m scripts.sync_webhook --prepare
    if ($LASTEXITCODE -ne 0) { throw 'Could not prepare the relay channel.' }
    $relayUrl = (Get-Content -LiteralPath $configPath -Raw | ConvertFrom-Json).relay_url

    $gatewayPidFile = Join-Path $runtimeRoot 'webhook.pid'
    $gatewayListener = Get-NetTCPConnection -State Listen -LocalPort 8787 -ErrorAction SilentlyContinue
    if ($gatewayListener) {
        # Windows virtualenv launchers can spawn the Python process that owns the socket.
        $gatewayProcessId = @($gatewayListener)[0].OwningProcess
        $gatewayCommand = (Get-CimInstance Win32_Process -Filter "ProcessId = $gatewayProcessId").CommandLine
        if ($gatewayCommand -notlike '*app.webhook_proxy*' -or $gatewayCommand -notlike ('*' + $configPath + '*')) {
            throw 'Port 8787 is not owned by this webhook gateway.'
        }
        Set-Content -LiteralPath $gatewayPidFile -Value $gatewayProcessId
    } else {
        $gatewayArguments = @('-u', '-m', 'app.webhook_proxy', '--config', ('"' + $configPath + '"'))
        $gatewayProcess = Start-Process -FilePath $pythonExe -ArgumentList $gatewayArguments `
            -WorkingDirectory $repoRoot -WindowStyle Hidden -PassThru `
            -RedirectStandardOutput (Join-Path $runtimeRoot 'webhook.out.log') `
            -RedirectStandardError (Join-Path $runtimeRoot 'webhook.err.log')
        Set-Content -LiteralPath $gatewayPidFile -Value $gatewayProcess.Id
        for ($attempt = 0; $attempt -lt 20; $attempt++) {
            if (Get-NetTCPConnection -State Listen -LocalPort 8787 -ErrorAction SilentlyContinue) { break }
            Start-Sleep -Milliseconds 500
        }
        if (-not (Get-NetTCPConnection -State Listen -LocalPort 8787 -ErrorAction SilentlyContinue)) {
            throw 'Webhook gateway failed to start. Check .jenkins-local/webhook.err.log.'
        }
    }

    $relayPidFile = Join-Path $runtimeRoot 'relay.pid'
    $relayRunning = $false
    if (Test-Path -LiteralPath $relayPidFile) {
        $relayProcessId = [int](Get-Content -LiteralPath $relayPidFile)
        $existingRelay = Get-CimInstance Win32_Process -Filter "ProcessId = $relayProcessId"
        $relayRunning = $existingRelay -and $existingRelay.CommandLine -like ('*' + $relayScript + '*') -and $existingRelay.CommandLine -like ('*' + $relayUrl + '*')
    }
    if (-not $relayRunning) {
        $relayArguments = @(('"' + $relayScript + '"'), '--url', $relayUrl, '--target', 'http://127.0.0.1:8787/github-webhook')
        $relayProcess = Start-Process -FilePath (Get-Command node).Source -ArgumentList $relayArguments `
            -WorkingDirectory $runtimeRoot -WindowStyle Hidden -PassThru `
            -RedirectStandardOutput (Join-Path $runtimeRoot 'relay.out.log') `
            -RedirectStandardError (Join-Path $runtimeRoot 'relay.err.log')
        Set-Content -LiteralPath $relayPidFile -Value $relayProcess.Id
    }
    & $pythonExe -m scripts.sync_webhook
    if ($LASTEXITCODE -ne 0) { throw 'Relay started, but GitHub webhook configuration failed.' }
    Write-Output 'Webhook services started. Check relay.out.log for connection status; Jenkins stays at http://localhost:8080/.'
} finally {
    Pop-Location
}
