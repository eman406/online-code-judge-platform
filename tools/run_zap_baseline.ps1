param(
    [Parameter(Mandatory = $true)]
    [string]$TargetUrl,

    [switch]$ConfirmIsolatedTestTarget,

    [switch]$AllowRemoteNonproductionTarget
)

$ErrorActionPreference = 'Stop'

if (-not $ConfirmIsolatedTestTarget) {
    throw 'Refusing to scan without -ConfirmIsolatedTestTarget. Never target the live demo or production stack.'
}

$parsed = $null
if (-not [Uri]::TryCreate($TargetUrl, [UriKind]::Absolute, [ref]$parsed)) {
    throw 'TargetUrl must be an absolute http(s) URL.'
}
if ($parsed.Scheme -notin @('http', 'https') -or $parsed.UserInfo) {
    throw 'TargetUrl must use http/https and must not embed credentials.'
}

$localHosts = @('localhost', '127.0.0.1', '::1', 'host.docker.internal')
if ($parsed.Host -notin $localHosts -and -not $AllowRemoteNonproductionTarget) {
    throw 'Remote targets require -AllowRemoteNonproductionTarget and must be an isolated test deployment.'
}

$containerTarget = $parsed.AbsoluteUri
if ($parsed.Host -in @('localhost', '127.0.0.1', '::1')) {
    $builder = [UriBuilder]::new($parsed)
    $builder.Host = 'host.docker.internal'
    $containerTarget = $builder.Uri.AbsoluteUri
}

$reportDirectory = Join-Path $env:TEMP ("ocjp-zap-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $reportDirectory | Out-Null
$mount = "type=bind,source=$reportDirectory,target=/zap/wrk"

Write-Output 'Running unauthenticated ZAP baseline; this does not test authenticated roles.'
Write-Output 'The scanner image runs as a separate disposable container and does not mount the project or database.'
docker run --rm --mount $mount ghcr.io/zaproxy/zaproxy:stable zap-baseline.py `
    -t $containerTarget -m 3 -r baseline.html -J baseline.json
$dockerExitCode = $LASTEXITCODE
Write-Output "Reports: $reportDirectory"
if ($dockerExitCode -ne 0) {
    exit $dockerExitCode
}
