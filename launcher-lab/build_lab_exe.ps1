# Builds "XI Forever Offline LAB.exe" (the lab launcher as an exe) in the kit folder, beside the usual exe.
# Same recipe as build_release.ps1 (its Python, PyInstaller and module list), but it never touches the usual exe or its
# build files: its own name, and its work files in launcher-lab\build. The lab's own launcher_*.py files are still read
# from launcher-lab when it runs, so they can change without a rebuild; launcher_gui.pyw (the lab copy) is inside it.
# Run from anywhere:   powershell -ExecutionPolicy Bypass -File "launcher-lab\build_lab_exe.ps1"
$ErrorActionPreference = "Stop"
$lab = $PSScriptRoot
$kit = Split-Path $lab -Parent
$py = Join-Path $kit "build\venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "build\venv is missing: run build_release.ps1 once first (it makes the build Python)" }

# the same pinned packages as build_release.ps1 (read from it): without pywebview and its helpers VanaSync's window
# (vanasync\shell_host.py) would not work in the lab exe
$release = Get-Content (Join-Path $kit "build_release.ps1") -Raw
$pins = [regex]::Matches(($release -split "pip install")[1].Split("`n")[0..6] -join "`n", '"([A-Za-z0-9_.\-]+==[0-9][^"]*)"') | ForEach-Object { $_.Groups[1].Value }
& $py -m pip install --disable-pip-version-check @pins
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

$skip = "idlelib test lib2to3 ensurepip turtledemo turtle pydoc_data venv distutils msilib"
$std = & $py -c "import sys; skip=set('$skip'.split()); print('\n'.join(sorted(n for n in sys.stdlib_module_names if not n.startswith('_') and n not in skip)))"
# the launcher's modules, as build_release.ps1 lists them (read from it, so the two never drift apart)
$modules = [regex]::Matches($release, '"((?:launcher_|server_)[a-z0-9_]+)"') | ForEach-Object { $_.Groups[1].Value } | Sort-Object -Unique
$hidden = @($std -split "`r?`n" | Where-Object { $_ }) + @("bcrypt", "certifi", "mariadb", "PIL.Image", "PIL.ImageTk", "PIL.ImageDraw",
          "PIL.ImageFont", "PIL.ImageFilter", "PIL.ImageChops", "PIL.ImageStat") + $modules
$opts = @("--noconfirm", "--onefile", "--windowed", "--name", "XI Forever Offline LAB",
          "--icon", (Join-Path $kit "assets\ui\icon.ico"),
          "--distpath", $kit, "--workpath", (Join-Path $lab "build\work"), "--specpath", (Join-Path $lab "build"),
          "--paths", $kit, "--collect-all", "mariadb", "--collect-data", "certifi",
          "--collect-all", "webview", "--collect-all", "pythonnet", "--collect-all", "clr_loader")
foreach ($m in $hidden) { $opts += @("--hidden-import", $m) }
& $py -m PyInstaller @opts (Join-Path $lab "launcher_gui.pyw")
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }
Write-Host "`nBuilt: $(Join-Path $kit 'XI Forever Offline LAB.exe')" -ForegroundColor Green
