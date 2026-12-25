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
& $Python -c "import pystray, tkinter" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "安装托盘依赖 pystray（仅打包用，不影响服务端）..."
    & $Python -m pip install "pystray>=0.19.5"
}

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

Write-Host "=== [3/6] 生成桌面图标与启动画面 ===" -ForegroundColor Green
& $Python (Join-Path $root "scripts\make_desktop_assets.py")
$icoPath = Join-Path $root "build\youChuang.ico"
$splashPath = Join-Path $root "build\splash.png"
if (-not (Test-Path $icoPath)) { throw "图标生成失败" }
if (-not (Test-Path $splashPath)) { throw "启动画面生成失败" }

# 准备 Tcl/Tk 脚本库（供 EXE 内置 tkinter 渲染启动画面；复制 Git 自带的 8.6 脚本库并放宽版本校验）
$tcltkDir = Join-Path $root "build\tcltk"
if (-not (Test-Path (Join-Path $tcltkDir "tcl8.6\init.tcl"))) {
    $cands = @()
    $gitCmd = Get-Command git -ErrorAction SilentlyContinue
    if ($gitCmd) {
        $gitRoot = Split-Path (Split-Path $gitCmd.Source -Parent) -Parent
        $cands += (Join-Path $gitRoot "mingw64\lib")
    }
    $cands += "C:\Program Files\Git\mingw64\lib"
    foreach ($cand in $cands) {
        if ((Test-Path (Join-Path $cand "tcl8.6\init.tcl")) -and (Test-Path (Join-Path $cand "tk8.6\tk.tcl"))) {
            New-Item -ItemType Directory -Path $tcltkDir -Force | Out-Null
            Copy-Item (Join-Path $cand "tcl8.6") (Join-Path $tcltkDir "tcl8.6") -Recurse -Force
            Copy-Item (Join-Path $cand "tk8.6") (Join-Path $tcltkDir "tk8.6") -Recurse -Force
            break
        }
    }
}
if (Test-Path (Join-Path $tcltkDir "tcl8.6\init.tcl")) {
    foreach ($f in @((Join-Path $tcltkDir "tcl8.6\init.tcl"), (Join-Path $tcltkDir "tk8.6\tk.tcl"))) {
        $txt = Get-Content -LiteralPath $f -Raw
        $txt = $txt -replace 'package require -exact Tcl 8\.6\.\d+', 'package require Tcl 8.6'
        $txt = $txt -replace 'package require -exact Tk\s+8\.6\.\d+', 'package require Tk 8.6'
        Set-Content -LiteralPath $f -Value $txt -Encoding ascii -NoNewline
    }
    Write-Host "Tcl/Tk 脚本库已准备：$tcltkDir"
} else {
    Write-Warning "未找到 Tcl/Tk 脚本库（通常随 Git for Windows 提供），将跳过启动画面打包"
}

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

1. 双击 YouChuang.exe 启动，会先显示启动画面，几秒后自动打开默认浏览器。
2. 若没有自动打开，手动在浏览器访问 http://127.0.0.1:8765（端口被占用时会自动顺延到 8766 等）。
3. 首次运行 Windows 可能弹出蓝色 SmartScreen 提示：点击「更多信息」->「仍要运行」。
   若弹出防火墙提示，希望手机连同一 Wi-Fi 访问时请选择允许专用网络。
4. 启动后程序常驻系统托盘（右下角柚子图标）：
   - 左键/双击图标：重新打开柚创页面
   - 右键「退出柚创」：停止本地服务并完全退出
5. 在网页「我的 -> 供应商 / API Key」里填入你的模型 Key 即可开始生成（无需改配置文件）。
6. 数据位置（都在 YouChuang.exe 所在文件夹内，卸载/搬家直接整文件夹复制即可）：
   - .youchuang_config\  配置、Key、用户与预设
   - .working_dir\       生成的图片、视频与任务文件
   - logs\               运行日志（启动失败时看这里）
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