param(
    [string]$Python = "python",
    [switch]$SkipZip
)
$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $root

Write-Host "=== [1/6] 检查 Python 与依赖 ===" -ForegroundColor Green
& $Python -c "import PyInstaller" 2>$null
if ($LASTEXITCODE -ne 0) {
    & $Python -m pip install "pyinstaller>=6.11,<7"
}
& $Python -c "import fastapi, uvicorn, moviepy, imageio_ffmpeg, edge_tts, dotenv, PIL; print('runtime deps ok')"
if ($LASTEXITCODE -ne 0) { throw "缺少运行依赖，请先执行: pip install -r requirements.txt" }

Write-Host "=== [2/6] 准备内置 ffmpeg / ffprobe ===" -ForegroundColor Green
$ffBinDir = Join-Path $root "build\ffmpeg_bin"
New-Item -ItemType Directory -Path $ffBinDir -Force | Out-Null
$imageioFfmpeg = (& $Python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())").Trim()
Copy-Item -LiteralPath $imageioFfmpeg -Destination (Join-Path $ffBinDir "ffmpeg.exe") -Force
& (Join-Path $ffBinDir "ffmpeg.exe") -version | Select-Object -First 1 | Out-Null

$ffprobeTarget = Join-Path $ffBinDir "ffprobe.exe"
if (-not (Test-Path $ffprobeTarget)) {
    $probeDl = Join-Path $root "build\ffprobe_dl"
    if (Test-Path $probeDl) { Remove-Item $probeDl -Recurse -Force }
    New-Item -ItemType Directory -Path $probeDl -Force | Out-Null
    $npmCmd = Get-Command npm -ErrorAction SilentlyContinue
    if ($npmCmd) {
        Write-Host "通过 npm 下载轻量 ffprobe (@ffprobe-installer/win32-x64@5.1.0)..."
        & npm pack "@ffprobe-installer/win32-x64@5.1.0" --pack-destination $probeDl 2>&1 | Out-Null
        $tgz = Get-ChildItem $probeDl -Filter *.tgz | Select-Object -First 1
        if ($tgz) {
            & tar -xzf $tgz.FullName -C $probeDl
            $probeFile = Get-ChildItem $probeDl -Recurse -Filter ffprobe.exe | Select-Object -First 1
            if ($probeFile) { Copy-Item $probeFile.FullName -Destination $ffprobeTarget -Force }
        }
    }
    if (-not (Test-Path $ffprobeTarget)) {
        $sysProbe = Get-Command ffprobe -ErrorAction SilentlyContinue
        if ($sysProbe) { Copy-Item $sysProbe.Source -Destination $ffprobeTarget -Force }
    }
    Remove-Item $probeDl -Recurse -Force -ErrorAction SilentlyContinue
}
if (Test-Path $ffprobeTarget) {
    & $ffprobeTarget -version | Select-Object -First 1
} else {
    Write-Warning "未能准备 ffprobe.exe，时长/流探测将依赖 ffmpeg 回退或系统 PATH"
}

Write-Host "=== [3/6] 生成 Windows 图标 ===" -ForegroundColor Green
$icoPath = Join-Path $root "build\youChuang.ico"
& $Python -c "from PIL import Image; im = Image.open(r'static/icon.png').convert('RGBA'); im.save(r'$icoPath', format='ICO', sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])"
if (-not (Test-Path $icoPath)) { throw "图标生成失败" }

Write-Host "=== [4/6] PyInstaller 构建（onedir，非压缩单文件） ===" -ForegroundColor Green
$distDir = Join-Path $root "dist\YouChuang"
if (Test-Path $distDir) { Remove-Item $distDir -Recurse -Force }
& $Python -m PyInstaller --clean --noconfirm youchuang.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 构建失败" }

Write-Host "=== [5/6] 附带 ffmpeg 与使用说明 ===" -ForegroundColor Green
Copy-Item -LiteralPath $ffBinDir -Destination (Join-Path $distDir "ffmpeg") -Recurse -Force
$guide = @"
柚创 YouChuang 桌面版（Windows x64）
========================================

1. 双击 YouChuang.exe 启动；启动成功后会自动打开默认浏览器。
2. 若没有自动打开，手动在浏览器访问控制台里显示的地址（默认 http://127.0.0.1:8765）。
3. 首次运行 Windows 可能弹出蓝色 SmartScreen 提示：点击「更多信息」->「仍要运行」。
   若弹出防火墙提示，希望手机连同一 Wi-Fi 访问时请选择允许专用网络。
4. 在网页「我的 -> 供应商 / API Key」里填入你的模型 Key 即可开始生成（无需改配置文件）。
5. 数据位置（都在 YouChuang.exe 所在文件夹内，卸载/搬家直接整文件夹复制即可）：
   - .youchuang_config\  配置、Key、用户与预设
   - .working_dir\       生成的图片、视频与任务文件
   - logs\               运行日志
6. 关闭黑色控制台窗口即可停止服务（窗口不要删，可以最小化）。
7. 请勿把整个文件夹放进需要管理员权限的 C:\Program Files 下，建议解压到桌面或 D 盘。
"@
Set-Content -LiteralPath (Join-Path $distDir "使用说明.txt") -Value $guide -Encoding UTF8

if (-not $SkipZip) {
    Write-Host "=== [6/6] 压缩分发 zip ===" -ForegroundColor Green
    $zipPath = Join-Path $root "dist\YouChuang-windows-x64.zip"
    if (Test-Path $zipPath) { Remove-Item $zipPath -Force }
    Compress-Archive -LiteralPath $distDir -DestinationPath $zipPath -CompressionLevel Optimal -Force
    $sizeMB = [math]::Round((Get-Item $zipPath).Length / 1MB, 1)
    Write-Host "打包完成: $zipPath ($sizeMB MB)" -ForegroundColor Green
} else {
    Write-Host "目录构建完成（跳过 zip）: $distDir" -ForegroundColor Green
}