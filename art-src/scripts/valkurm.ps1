# Cut the Valkurm Dunes photo set from the public in-game captures listed in valkurm-sources.json.
# PowerShell 7 on Windows, Python + Pillow for the kit's lettering and crystal renderer.
param(
    [Parameter(Mandatory)][string]$Sources,
    [Parameter(Mandatory)][string]$Output,
    [Parameter(Mandatory)][string]$Work,
    [string]$Kit=(Join-Path $PSScriptRoot '../..'),
    [switch]$ReuseFrames,
    [switch]$SkipJourney
)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$Sources=(Resolve-Path -LiteralPath $Sources).Path
$Kit=(Resolve-Path -LiteralPath $Kit).Path
$press=(New-Item -ItemType Directory -Path "$Output/assets/press" -Force).FullName
$ui=(New-Item -ItemType Directory -Path "$press/valkurm-ui" -Force).FullName
$frames=(New-Item -ItemType Directory -Path "$Work/frames" -Force).FullName
if(!$ReuseFrames){
    python -B "$PSScriptRoot/valkurm_frames.py" --kit $Kit --out $frames
    if($LASTEXITCODE){throw 'Frame build failed'}
}
$photos=@{}
$inventory=Get-Content -Raw -LiteralPath "$PSScriptRoot/valkurm-sources.json"|ConvertFrom-Json
foreach($item in $inventory){
    $file=Join-Path $Sources ($item.id+'.img')
    if((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $item.sha256){throw "Source differs from the credited capture $($item.id)"}
    $photos[$item.id]=[Drawing.Image]::FromFile($file)
}

function New-DuneCanvas([int]$w,[int]$h){
    $script:bitmap=[Drawing.Bitmap]::new($w,$h,[Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $script:g=[Drawing.Graphics]::FromImage($bitmap)
    $g.InterpolationMode='HighQualityBicubic'
    $g.PixelOffsetMode='HighQuality'
    $g.SmoothingMode='AntiAlias'
    $g.TextRenderingHint='AntiAliasGridFit'
}
function Copy-DuneRegion($id,$box,$to){
    $rect=[Drawing.Rectangle]::new([int]$to[0],[int]$to[1],[int]$to[2],[int]$to[3])
    $src=$photos[$id]
    if(!$src -or $box[0] -lt 0 -or $box[1] -lt 0 -or ($box[0]+$box[2]) -gt $src.Width -or ($box[1]+$box[3]) -gt $src.Height){throw "Invalid crop for $id"}
    $g.DrawImage($src,$rect,[int]$box[0],[int]$box[1],[int]$box[2],[int]$box[3],[Drawing.GraphicsUnit]::Pixel)
}
function Save-DuneCanvas($file){
    $g.Dispose()
    $bitmap.Save($file,[Drawing.Imaging.ImageFormat]::Png)
    $bitmap.Dispose()
}
function Write-DuneType([string]$label,[string]$family,[int]$size,[string]$style,$color,$posX,$posY,[string]$align='Center'){
    $f=[Drawing.Font]::new($family,$size,[Drawing.FontStyle]$style,[Drawing.GraphicsUnit]::Pixel)
    $styleSpec=[Drawing.StringFormat]::GenericTypographic.Clone()
    $styleSpec.Alignment=$align
    $styleSpec.LineAlignment='Center'
    $brush=[Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($color))
    $g.DrawString($label,$f,$brush,[Drawing.PointF]::new($posX,$posY),$styleSpec)
    $brush.Dispose()
    $styleSpec.Dispose()
    $f.Dispose()
}

# Image areas are filled exclusively by rectangular crops of in-game screenshots.
# The only other layers are the launcher typography, its trims and the source captions.
function Add-DuneCredit($title){
    $w=$bitmap.Width
    $h=$bitmap.Height
    $tag=[Drawing.Rectangle]::new(0,($h-66),$w,66)
    $ink=[Drawing.Drawing2D.LinearGradientBrush]::new($tag,[Drawing.Color]::FromArgb(0,4,21,29),[Drawing.Color]::FromArgb(168,4,21,29),[single]90)
    $g.FillRectangle($ink,$tag)
    $ink.Dispose()
    Write-DuneType "$title    /    © SQUARE ENIX" 'Segoe UI' 15 'Regular' '#fff6dc' ($w-20) ($h-18) 'Far'
}
function Add-DuneTitle {
    $cx=1130
    $g.TranslateTransform(0,35)
    Write-DuneType 'X I    /    F O R E V E R   O F F L I N E' 'Segoe UI' 21 'Bold' '#144255' $cx 376
    Write-DuneType 'Valkurm Dunes' 'Palatino Linotype' 96 'Italic' '#082f40' $cx 463
    $pen=[Drawing.Pen]::new([Drawing.ColorTranslator]::FromHtml('#916636'),2)
    $g.DrawLine($pen,896,524,1118,524)
    $g.DrawLine($pen,1142,524,1364,524)
    $g.DrawPolygon($pen,[Drawing.Point[]]@([Drawing.Point]::new(1124,524),[Drawing.Point]::new(1130,518),[Drawing.Point]::new(1136,524),[Drawing.Point]::new(1130,530)))
    $pen.Dispose()
    $g.ResetTransform()
}

$slides=@(
    @('01_white_sands','vis0',@(0,82,2560,1024),'Vicchan'),
    @('02_party','znitch',@(0,176,1440,576),'Znitch · Shiva'),
    @('03_train','pair',@(),"WE ARE VANA’DIEL"),
    @('04_boat','mosq',@(8,0,1420,568),'Mosquiton · Lakshmi'),
    @('05_outpost','nayito',@(0,0,1425,570),'Nayito · Odin'),
    @('06_sunset','fall',@(0,45,920,368),'Horu · Quetzalcoatl'),
    @('07_twilight','vis2',@(0,134,2560,1024),'Vicchan')
)
foreach($s in $slides){
    New-DuneCanvas 1600 640
    if($s[1] -eq 'pair'){
        Copy-DuneRegion party @(0,0,750,600) @(0,0,800,640)
        Copy-DuneRegion gobs @(24,0,750,600) @(800,0,800,640)
        $g.FillRectangle([Drawing.Brushes]::BurlyWood,798,0,4,640)
    }else{Copy-DuneRegion $s[1] $s[2] @(0,0,1600,640)}
    if($s[1] -eq 'vis0'){Add-DuneTitle}
    Add-DuneCredit $s[3]
    Save-DuneCanvas "$press/valkurm_$($s[0])__center__theme-valkurm.png"
}

# Medallions in all three button states use the same photograph and focus point.
$focus=@{
    sun=@('fall',478,86,220)
    palm=@('vis3',1040,0,1440)
    harbor=@('official',56,18,143)
    tree=@('vis1',1050,170,1190)
    camp=@('nayito',496,84,360)
    watch=@('nayito',82,0,334)
    beach=@('vis0',0,10,960)
    sheep=@('vis0',421,696,250)
    friends=@('znitch',350,335,440)
    hat=@('znitch',356,435,208)
    dunes=@('vis2',655,355,895)
    fly=@('party',221,99,211)
    fighter=@('gobs',358,211,202)
    gob=@('gobs',302,213,122)
    crate=@('mosq',491,285,390)
    skiff=@('winter',223,185,337)
    sea=@('official',24,12,118)
    torch=@('fall',649,68,234)
}
$subjects=@{
    play='sun';stop='gob';start_world='beach';home='sun';world='harbor';squad='friends'
    system='watch';coop='hat';exit='gob';rules='fly';options='palm';dualbox='friends'
    dualbox_small='friends';hardcore='fighter';config='tree';tools='skiff';settings='dunes'
    hc_card_iron='crate';hc_card_steel='fighter';hc_card_silver='fly';hc_card_random='hat'
    addons='sheep';logo_tile='sun';coop_head_host='camp';coop_head_visit='skiff'
    coop_stop='gob';coop_visit='skiff';coop_again='sun';coop_play='beach';coop_host='camp'
    coop_home='sun';coop_ban='gob';coop_kick='fighter';coop_cancel='torch';coop_unban='hat'
    coop_carry_save='crate';coop_save='crate';coop_copylink='friends';coop_forget='gob'
}
$others=@('camp','tree','sea','fly','sheep','watch','torch','friends','beach','skiff','dunes')
$mounts=Get-Content -LiteralPath "$frames/mounts.json" -Raw|ConvertFrom-Json -AsHashtable
foreach($f in Get-ChildItem $frames -File -Filter *.png){
    $slot=$mounts[$f.Name]
    if(!$slot){Copy-Item -LiteralPath $f.FullName -Destination "$ui/$($f.Name)" -Force;continue}
    $baseName=$f.BaseName -replace '_(hover|off)$',''
    $symbol=$subjects[$baseName]
    if(!$symbol){$symbol=$others[([int](($baseName.ToCharArray() |ForEach-Object {[int]$_}|Measure-Object -Sum).Sum)%$others.Count)]}
    $cut=$focus[$symbol]
    $source=$photos[$cut[0]]
    if(!$source -or $cut[1] -lt 0 -or $cut[2] -lt 0 -or ($cut[1]+$cut[3]) -gt $source.Width -or ($cut[2]+$cut[3]) -gt $source.Height){throw "Invalid button crop for $symbol"}
    $frame=[Drawing.Image]::FromFile($f.FullName)
    New-DuneCanvas $frame.Width $frame.Height
    $g.DrawImageUnscaled($frame,0,0)
    $frame.Dispose()
    $r=[double]$slot[2]
    $x=[double]$slot[0]-$r
    $y=[double]$slot[1]-$r
    $sz=[int][Math]::Ceiling($r*2)
    # Anti-aliased circular crop via a texture brush on a high-resolution swatch.
    $swatch=[Drawing.Bitmap]::new($sz,$sz)
    $sg=[Drawing.Graphics]::FromImage($swatch)
    $sg.InterpolationMode='HighQualityBicubic'
    $sg.PixelOffsetMode='HighQuality'
    $sg.DrawImage($photos[$cut[0]],[Drawing.Rectangle]::new(0,0,$sz,$sz),[int]$cut[1],[int]$cut[2],[int]$cut[3],[int]$cut[3],[Drawing.GraphicsUnit]::Pixel)
    $sg.Dispose()
    $brush=[Drawing.TextureBrush]::new($swatch,[Drawing.Drawing2D.WrapMode]::Clamp)
    $brush.TranslateTransform([single]$x,[single]$y)
    $disc=[Drawing.RectangleF]::new($x,$y,($r*2),($r*2))
    $g.FillEllipse($brush,$disc)
    if($f.BaseName.EndsWith('_off')){
        $muted=[Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(151,16,44,53))
        $g.FillEllipse($muted,$disc)
        $muted.Dispose()
    }
    $brush.Dispose()
    $swatch.Dispose()
    Save-DuneCanvas "$ui/$($f.Name)"
}
foreach($im in $photos.Values){$im.Dispose()}
if(!$SkipJourney){
    & "$PSScriptRoot/valkurm_journey.ps1" -Kit $Kit -Sources $Sources -Output "$Output/assets/loading/journey/valkurm.png"
}
