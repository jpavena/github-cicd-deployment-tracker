# Start the project's existing portable Jenkins installation on localhost.
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$runtimeRoot = Join-Path $repoRoot '.jenkins-local'
$jenkinsWar = Join-Path $runtimeRoot 'jenkins.war'
$javaRoot = Join-Path $runtimeRoot 'java'
if (-not (Test-Path -LiteralPath $jenkinsWar) -or -not (Test-Path -LiteralPath $javaRoot)) {
    throw 'Portable Jenkins is not installed here. See docs/jenkins-setup.md.'
}
if (Get-NetTCPConnection -State Listen -LocalPort 8080 -ErrorAction SilentlyContinue) {
    throw 'Port 8080 is already in use. Check whether Jenkins is already running at http://localhost:8080.'
}
Get-Command git, python -ErrorAction Stop | Out-Null
$javaExe = (Get-ChildItem -LiteralPath $javaRoot -Filter java.exe -Recurse | Select-Object -First 1).FullName
if (-not $javaExe) { throw 'Portable Java executable was not found.' }
$previousJenkinsHome = $env:JENKINS_HOME
$temporaryGitSettings = @{}
try {
    # Do not carry a parent shell's per-command Git overrides into the server.
    Get-ChildItem Env: | Where-Object { $_.Name -match '^GIT_CONFIG_(COUNT|KEY_\d+|VALUE_\d+)$' } | ForEach-Object {
        $temporaryGitSettings[$_.Name] = $_.Value
        [System.Environment]::SetEnvironmentVariable($_.Name, $null, 'Process')
    }
    $env:JENKINS_HOME = Join-Path $runtimeRoot 'home'
    $jenkinsArguments = @(
        '-Xms256m', '-Xmx1024m',
        '-jar', ('"' + $jenkinsWar + '"'),
        '--httpPort=8080', '--httpListenAddress=127.0.0.1'
    )
    $jenkinsProcess = Start-Process -FilePath $javaExe -ArgumentList $jenkinsArguments `
        -WorkingDirectory $runtimeRoot -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $runtimeRoot 'jenkins.out.log') `
        -RedirectStandardError (Join-Path $runtimeRoot 'jenkins.err.log')
    Set-Content -LiteralPath (Join-Path $runtimeRoot 'jenkins.pid') -Value $jenkinsProcess.Id
    Write-Output ('Started Jenkins process ' + $jenkinsProcess.Id + '. Allow it to finish starting, then open http://localhost:8080.')
} finally {
    $env:JENKINS_HOME = $previousJenkinsHome
    foreach ($settingName in $temporaryGitSettings.Keys) {
        [System.Environment]::SetEnvironmentVariable($settingName, $temporaryGitSettings[$settingName], 'Process')
    }
}
