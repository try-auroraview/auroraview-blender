param(
    [Parameter(Mandatory=$true)][string]$RendererBundle,
    [Parameter(Mandatory=$true)][string]$OffscreenClient,
    [Parameter(Mandatory=$true)][string]$McpClient,
    [string[]]$ExtraSitePackages = @(),
    [Alias('WebDir')][string]$WebDist = '',
    [Parameter(Mandatory=$true)][string]$OutputDir,
    [string]$Evidence,
    [Alias('ExternalUrl')][string]$DevUrl = '',
    [string]$Blender = 'C:\Program Files\Blender Foundation\Blender 5.1\blender.exe',
    [switch]$AlsoOpenFloatingCore,
    [switch]$BuildWeb
)

$ErrorActionPreference = 'Stop'
$blenderExe = (Resolve-Path -LiteralPath $Blender).Path
$bundleDirectory = (Resolve-Path -LiteralPath $RendererBundle).Path
$offscreenPath = (Resolve-Path -LiteralPath $OffscreenClient).Path
$mcpPath = (Resolve-Path -LiteralPath $McpClient).Path
$outFull = [IO.Path]::GetFullPath($OutputDir)
$evidenceFull = if ($Evidence) { [IO.Path]::GetFullPath($Evidence) } else { Join-Path $outFull 'evidence.json' }
$entry = Join-Path $PSScriptRoot 'launch_showcase.py'

New-Item -ItemType Directory -Force -Path $outFull | Out-Null
New-Item -ItemType Directory -Force -Path (Split-Path $evidenceFull) | Out-Null

if ($BuildWeb) {
    $webPkg = Join-Path $PSScriptRoot 'web'
    $distOut = if ($WebDist) { [IO.Path]::GetFullPath($WebDist) } else { Join-Path $webPkg 'dist' }
    npm --prefix $webPkg run build -- --outDir $distOut
    if ($LASTEXITCODE -ne 0) {
        throw "Vite web build failed with exit code $LASTEXITCODE"
    }
    $WebDist = $distOut
}

$configDirectory = Join-Path ([IO.Path]::GetTempPath()) ('auroraview-showcase-' + [Guid]::NewGuid())
New-Item -ItemType Directory -Force -Path $configDirectory | Out-Null
$temporaryDirectory = Join-Path $configDirectory 'temporary'
New-Item -ItemType Directory -Force -Path $temporaryDirectory | Out-Null

$oldConfig = $env:BLENDER_USER_CONFIG
$oldDemoTemp = $env:AURORAVIEW_DEMO_TEMP
$oldProcessTemp = $env:TEMP
$oldProcessTmp = $env:TMP
$oldUnbuffered = $env:PYTHONUNBUFFERED
try {
    $env:BLENDER_USER_CONFIG = $configDirectory
    $env:AURORAVIEW_DEMO_TEMP = $temporaryDirectory
    $env:TEMP = $temporaryDirectory
    $env:TMP = $temporaryDirectory
    $env:PYTHONUNBUFFERED = '1'

    $arguments = @(
        '--factory-startup', '--python-exit-code', '1',
        '--python', $entry,
        '--',
        '--renderer-bundle', $bundleDirectory,
        '--offscreen-client', $offscreenPath,
        '--mcp-client', $mcpPath,
        '--output-dir', $outFull,
        '--evidence', $evidenceFull
    )
    if ($WebDist) {
        $arguments += @('--web-dist', (Resolve-Path -LiteralPath $WebDist).Path)
    }
    foreach ($extra in $ExtraSitePackages) {
        if ($extra) {
            $arguments += @('--extra-site-packages', (Resolve-Path -LiteralPath $extra).Path)
        }
    }
    if ($DevUrl) {
        $arguments += @('--dev-url', $DevUrl)
    }
    if ($AlsoOpenFloatingCore) {
        $arguments += '--also-open-floating-core'
    }

    $logBase = $evidenceFull
    $process = Start-Process -FilePath $blenderExe -ArgumentList $arguments `
        -RedirectStandardOutput ($logBase + '.stdout.log') `
        -RedirectStandardError ($logBase + '.stderr.log') `
        -PassThru
    Write-Output ('Blender showcase PID=' + $process.Id + ' evidence=' + $evidenceFull)
} finally {
    $env:BLENDER_USER_CONFIG = $oldConfig
    $env:AURORAVIEW_DEMO_TEMP = $oldDemoTemp
    $env:TEMP = $oldProcessTemp
    $env:TMP = $oldProcessTmp
    $env:PYTHONUNBUFFERED = $oldUnbuffered
}
