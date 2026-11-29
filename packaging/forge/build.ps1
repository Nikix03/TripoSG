param(
    [Parameter(Mandatory)][ValidatePattern('^[0-9]+\.[0-9]+\.[0-9]+(?:[-.][a-zA-Z0-9]+)*$')]
    [string]$ProductVersion,
    [Parameter(Mandatory)][string]$Payload,
    [Parameter(Mandatory)][string]$OutputDirectory,
    [string]$Compiler,
    [string]$HubPayload,
    [switch]$ValidateOnly
)

$ErrorActionPreference = 'Stop'
$payloadPath = (Resolve-Path -LiteralPath $Payload).Path
$outputPath = (Resolve-Path -LiteralPath $OutputDirectory).Path
if (-not (Test-Path -LiteralPath $outputPath -PathType Container)) {
    throw 'OutputDirectory must be a directory.'
}
if (-not (Test-Path -LiteralPath (Join-Path $payloadPath 'AETHRYXStudio.exe') -PathType Leaf) -or
    -not (Test-Path -LiteralPath (Join-Path $payloadPath '_internal') -PathType Container)) {
    throw 'Expected a reviewed onedir payload with AETHRYXStudio.exe and _internal.'
}
$artifact = Join-Path $outputPath "AETHRYX-Studio-Internal-$ProductVersion-x64.exe"
$hubOptions = @()
if ($HubPayload) {
    $hubPath = (Resolve-Path -LiteralPath $HubPayload).Path
    if (-not (Test-Path -LiteralPath (Join-Path $hubPath 'AETHRYXHub.exe') -PathType Leaf) -or
        -not (Test-Path -LiteralPath (Join-Path $hubPath '_internal') -PathType Container)) {
        throw 'Expected a reviewed onedir Hub payload.'
    }
    $hubOptions += "/DHubPayload=$hubPath"
}
if (Test-Path -LiteralPath $artifact) {
    throw "Output already exists: $artifact"
}
if ($ValidateOnly) {
    return
}
if (-not $Compiler) {
    throw 'Specify the path to the authorized ISCC.exe.'
}
$compilerPath = (Resolve-Path -LiteralPath $Compiler).Path
$definition = Join-Path $PSScriptRoot 'internal.iss'
& $compilerPath "/DProductVersion=$ProductVersion" "/DPayload=$payloadPath" @hubOptions "/O$outputPath" $definition
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $artifact -PathType Leaf)) {
    throw 'Forge compilation did not produce the expected installer.'
}
Get-FileHash -LiteralPath $artifact -Algorithm SHA256
