# Monica Basic authentication cache, protected by Windows DPAPI for this user.
# Never print credentials or Authorization headers.
[CmdletBinding()]
param([switch]$Initialize, [string]$OutputPath)
$ErrorActionPreference = 'Stop'
$credentialDirectory = Join-Path $env:LOCALAPPDATA 'Codex/Monica'
$credentialPath = Join-Path $credentialDirectory 'credential.xml'
$monicaUri = 'https://pair-monica.ngrok.app/'
if ($Initialize) {
    $monicaUser = Read-Host 'Monica username'
    $monicaPassword = Read-Host 'Monica password (hidden)' -AsSecureString
    $credential = [System.Management.Automation.PSCredential]::new($monicaUser, $monicaPassword)
    if ($null -eq $credential) { throw 'Login cancelled; no credential was saved.' }
} else {
    if (-not (Test-Path -LiteralPath $credentialPath)) {
        throw 'Monica login is not configured. Run this script once with -Initialize.'
    }
    $credential = Import-Clixml -LiteralPath $credentialPath
}
# Credentials are sent only to this fixed HTTPS origin; do not follow redirects.
$response = Invoke-WebRequest -Uri $monicaUri -Credential $credential -MaximumRedirection 0 -UseBasicParsing
if ($response.StatusCode -ne 200) { throw 'Monica did not return HTTP 200.' }
if ($Initialize) {
    New-Item -ItemType Directory -Path $credentialDirectory -Force | Out-Null
    $credential | Export-Clixml -LiteralPath $credentialPath
}
if ($OutputPath) {
    $resolvedOutput = [IO.Path]::GetFullPath($OutputPath)
    [IO.File]::WriteAllText($resolvedOutput, $response.Content, [Text.UTF8Encoding]::new($false))
}
[PSCustomObject]@{
    Source = $monicaUri
    CheckedAt = [DateTimeOffset]::Now.ToString('o')
    StatusCode = [int]$response.StatusCode
    ContentLength = $response.Content.Length
    CredentialCached = Test-Path -LiteralPath $credentialPath
    OutputPath = $OutputPath
} | ConvertTo-Json
