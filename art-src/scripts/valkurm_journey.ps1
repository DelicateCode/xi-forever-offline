<# Rebuild the launcher atlas entirely from the named in-game screen captures.
   Example: .\valkurm_journey.ps1 -Sources D:\shots -Kit C:\FFXISOLO -Output D:\stage\valkurm.png
   Requires Windows, System.Drawing and the kit's normal Journey UI and bitmap font.
#>
param(
    [Parameter(Mandatory)][string]$Sources,
    [Parameter(Mandatory)][string]$Output,
    [Parameter(Mandatory)][string]$Kit
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
foreach ($path in @($Sources, $Output, $Kit)) {
    if (![IO.Path]::IsPathRooted($path)) { throw "Expected absolute path for $path" }
}
$pins = @{
    vis0   = '864B675EB67CFBEF415D08164617A0195E172D0E67EC63DB29E07754CC113198'
    winter = '8230D7907D17E7742A9A9F29AE9FF6FB3D7FEE2DC53832AE4BAEC1A67AAEA788'
    nayito = '564C275D4D3ED1E0BFD4DA9DA6A3BD221E4063036CCAA6FF4219954F696D0F5C'
    fall   = '2015C65A9EB204171415B07E1A8ED49EA3E44DE49C3F6BDE6FB3AC3E538B768F'
    vis2   = '814D7CD03650AA50EB8D687103B826E055A062E2B1F171F77148131B279C5D4E'
}
function Read-Capture([string]$Name) {
    $file = Join-Path $Sources "$Name.img"
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $pins[$Name]) {
        throw "Unexpected source file $Name.img"
    }
    return [Drawing.Bitmap]::FromFile($file)
}
function Copy-View([int]$Row, [string]$Name, [int]$Top) {
    $photo = Read-Capture $Name
    try {
        $height = [int]($photo.Width * 126 / 896)
        if ($Top + $height -gt $photo.Height) { throw "Invalid $Name crop" }
        $dest = [Drawing.Rectangle]::new(0, (126*$Row), 896, 126)
        $gfx.DrawImage($photo, $dest, 0, $Top, $photo.Width, $height, [Drawing.GraphicsUnit]::Pixel)
    } finally { $photo.Dispose() }
}

# Read the standard five-by-seven glyphs as data without running the UI build.
$font = @{' ' = @('...')*7}
$code = Get-Content -LiteralPath (Join-Path $Kit 'art-src/scripts/bit_buttons.py') -Encoding UTF8
foreach ($line in $code) {
    if ($line -match '^MICRO =') { break }
    if ($line -match "^\s*'([A-Z])': \[(.+)\],\s*$") {
        $font[$Matches[1]] = @([regex]::Matches($Matches[2],'[.#]+') | ForEach-Object { $_.Value })
    }
}
function Write-Caption([int]$Row, [string]$Title) {
    $y = 552 + 30*$Row
    $width = 14
    foreach ($c in $Title.ToCharArray()) {
        $rows = $font[[string]$c]
        if ($rows.Count -ne 7) { throw "Unknown glyph $c" }
        $width += $rows[0].Length + 3
    }
    $gfx.FillRectangle($ink,450,$y,$width,23)
    $gfx.DrawRectangle($gold,451,($y+1),($width-3),20)
    $x = 458
    foreach ($c in $Title.ToCharArray()) {
        $rows = $font[[string]$c]
        for ($v=0; $v -lt 7; $v++) {
            for ($u=0; $u -lt $rows[$v].Length; $u++) {
                if ($rows[$v][$u] -eq '#') {
                    $heights = @(1,2,2,1,2,2,1)
                    $tops = @(0,1,3,5,6,8,10)
                    $gfx.FillRectangle($ivory,($x+$u),($y+6+$tops[$v]),1,$heights[$v])
                }
            }
        }
        $x += $rows[0].Length + 3
    }
}

$atlas = [Drawing.Bitmap]::new(896,702)
$gfx = [Drawing.Graphics]::FromImage($atlas)
$ink = [Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml('#081f29'))
$ivory = [Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml('#fff8df'))
$gold = [Drawing.Pen]::new([Drawing.ColorTranslator]::FromHtml('#f7cf85'))
try {
    $gfx.CompositingMode = 'SourceCopy'
    $gfx.InterpolationMode = 'HighQualityBicubic'
    $gfx.PixelOffsetMode = 'Half'
    Copy-View 0 'vis0'   426
    Copy-View 1 'winter' 228
    Copy-View 2 'nayito' 110
    Copy-View 3 'fall'   141

    # Mirror a strip of real sand at its two edges so the footpath loops.
    $sand = Read-Capture 'vis2'
    try {
        foreach ($x in 0,448) {
            $dest = [Drawing.Rectangle]::new($x,520,448,32)
            $left = if ($x -eq 0) { 700 } else { $sand.Width - 700 - 896 }
            $gfx.DrawImage($sand,$dest,$left,1240,896,64,[Drawing.GraphicsUnit]::Pixel)
            if ($x -eq 0) { $sand.RotateFlip([Drawing.RotateFlipType]::RotateNoneFlipX) }
        }
    } finally { $sand.Dispose() }

    # Stock interface only. No sky, route or title pixels from other themes.
    $ui = [Drawing.Bitmap]::FromFile((Join-Path $Kit 'assets/loading/journey/default.png'))
    try {
        if ($ui.Width -ne 896 -or $ui.Height -ne 702) { throw 'Unsupported Journey layout' }
        $gfx.InterpolationMode = 'NearestNeighbor'
        foreach ($r in @(
            [Drawing.Rectangle]::new(0,552,450,150)
            [Drawing.Rectangle]::new(670,552,200,124)
            [Drawing.Rectangle]::new(670,680,33,13)
        )) {
            $gfx.DrawImage($ui,$r,$r,[Drawing.GraphicsUnit]::Pixel)
        }
    } finally { $ui.Dispose() }
    Write-Caption 0 'VALKURM DUNES'
    Write-Caption 1 'SHIPWRECK'
    Write-Caption 2 'OUTPOST'
    Write-Caption 3 'SUNSET'
    Write-Caption 4 'WORLD READY'
    $gfx.Flush()
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Output))
    $atlas.Save($Output,[Drawing.Imaging.ImageFormat]::Png)
} finally {
    $ink.Dispose()
    $ivory.Dispose()
    $gold.Dispose()
    $gfx.Dispose()
    $atlas.Dispose()
}
