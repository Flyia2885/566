param(
    [string]$Destination = ""
)

$ErrorActionPreference = "Stop"
$packageRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$exePath = Join-Path $packageRoot "LightPipeline\LightPipeline.exe"

if (-not (Test-Path -LiteralPath $exePath -PathType Leaf)) {
    throw "未找到 LightPipeline.exe，请先完整解压交付包，并保持 WindowsApp 目录结构不变。"
}

if ([string]::IsNullOrWhiteSpace($Destination)) {
    $Destination = [Environment]::GetFolderPath("Desktop")
}
if (-not (Test-Path -LiteralPath $Destination -PathType Container)) {
    New-Item -ItemType Directory -Path $Destination -Force | Out-Null
}

$shortcutPath = Join-Path $Destination "光影流水线.lnk"
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $exePath
$shortcut.WorkingDirectory = Split-Path -Parent $exePath
$shortcut.IconLocation = "$exePath,0"
$shortcut.Description = "光影流水线 - 本地图片处理工具"
$shortcut.WindowStyle = 1
$shortcut.Save()

Write-Host "已创建桌面快捷方式：$shortcutPath"
Write-Host "启动目标：$exePath"
