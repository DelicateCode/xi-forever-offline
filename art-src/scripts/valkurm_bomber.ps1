# Valkurm runner. Windows PowerShell 7 and System.Drawing.
# Source order: front portrait, side profile, transparent front pose, CC0 explosion.
# See sources in the developer handoff. Only the resulting PNG is needed at runtime.
param([Parameter(Mandatory)][string]$Sources,[Parameter(Mandatory)][string]$Output)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$source=@{}
$pins=@{
    goblin1='A11FD5B1A9CDB711F451D463686065C163A336C6DBF38657A127612062C70682'
    goblin2='9654680990EA13F03C5603A81119E734B720BCDB20708F8486EE36AD8DA1DA43'
    goblin3='EB9BD295F0E2378CB8934DE942EC1B4D622B488E076CD6110222A93A1487841F'
    bomb='CBD3951807FBEE2FF8B650254F022B8BD4294946506DF6DB569E256F281BECF5'
}
foreach($k in $pins.Keys){
    $p=(Resolve-Path -LiteralPath (Join-Path $Sources "$k.png")).Path
    if((Get-FileHash -LiteralPath $p).Hash -ne $pins[$k]){throw "Expected original $k.png"}
    $source[$k]=[Drawing.Bitmap]::FromFile($p)
}
function Get-PenLayer($b){
    $pen=[Drawing.Graphics]::FromImage($b)
    $pen.InterpolationMode='HighQualityBicubic'
    $pen.SmoothingMode='AntiAlias'
    $pen.PixelOffsetMode='Half'
    return $pen
}
function Copy-Cell($g,$pic,$x,$y,$w,$h,$a,$b,$c,$d){
    $g.DrawImage($pic,[Drawing.Rectangle]::new($x,$y,$w,$h),$a,$b,$c,$d,[Drawing.GraphicsUnit]::Pixel)
}
function Add-Square($g,[int]$x,[int]$y,[int]$w,[int]$h,$color,[int]$alpha=255){
    $brush=[Drawing.SolidBrush]::new([Drawing.Color]::FromArgb($alpha,[Drawing.ColorTranslator]::FromHtml("#$color")))
    $g.FillRectangle($brush,$x,$y,$w,$h)
    $brush.Dispose()
}
# All points are in original upload coordinates. Store only the clipped bounds
# of each layer so its rotation centre can still use the source coordinates.
$cuts=@{}
function Select-Part($name,$file,[string]$coords,[double]$shade=1){
    $im=$source[$file]
    $n=[int[]]($coords.Trim() -split '[, \r\n]+')
    $poly=[Drawing.Drawing2D.GraphicsPath]::new()
    $points=for($i=0;$i -lt $n.Length;$i+=2){[Drawing.Point]::new($n[$i],$n[$i+1])}
    $poly.AddPolygon([Drawing.Point[]]$points)
    $box=[Drawing.Rectangle]::Ceiling($poly.GetBounds())
    $box.Inflate(3,3)
    $layer=[Drawing.Bitmap]::new($box.Width,$box.Height)
    $pen=Get-PenLayer $layer
    $pen.TranslateTransform(-$box.Left,-$box.Top)
    $pen.SetClip($poly)
    $pen.DrawImageUnscaled($im,0,0)
    if($shade -lt 1){
        $brush=[Drawing.SolidBrush]::new([Drawing.Color]::FromArgb([int](255*(1-$shade)),31,17,22))
        $pen.FillPath($brush,$poly)
        $brush.Dispose()
    }
    $pen.Dispose();$poly.Dispose()
    $cuts[$name]=@{image=$layer;left=$box.Left;top=$box.Top}
}
function Put-Part($name,[double]$ax,[double]$ay,[double]$x,[double]$y,[double]$rotation=0,[double]$sx=1,[double]$sy=1){
    $part=$cuts[$name]
    if(!$part){throw "Missing cut $name"}
    $state=$g.Save()
    $g.TranslateTransform($x,$y)
    $g.RotateTransform($rotation)
    $g.ScaleTransform($sx,$sy)
    $im=$part.image
    $g.DrawImage($im,[Drawing.RectangleF]::new(($part.left-$ax),($part.top-$ay),$im.Width,$im.Height))
    $g.Restore($state)
}
Select-Part mask goblin2 '119,160 132,139 145,126 162,110 199,95 219,79 247,69 279,66 300,70 322,72 342,78 372,83 389,91 405,108 419,142 410,137 385,137 363,130 346,126 328,140 310,158 280,179 274,190 273,207 265,225 251,240 233,246 217,244 194,236 183,224 175,207 178,186 189,159 176,150 146,153 130,161'
Select-Part pack goblin2 '281,74 305,55 339,36 365,36 394,40 418,46 452,53 471,68 479,92 475,113 532,111 539,118 536,133 494,135 480,143 481,153 511,178 532,203 541,235 541,257 532,275 513,286 501,288 493,300 473,307 440,305 399,293 357,230 307,165'
Select-Part pan goblin2 '448,296 462,301 463,324 476,328 491,335 503,345 512,364 511,383 504,398 483,414 466,421 442,419 425,407 418,390 421,371 434,350 444,337'
Select-Part chest goblin2 '257,190 336,126 379,147 399,189 411,238 391,271 392,302 406,323 378,343 338,342 295,332 280,317 282,293 284,272 266,263 247,224'
Select-Part shoulder goblin2 '350,176 370,165 389,173 409,205 423,238 430,263 422,282 399,291 383,283 367,261 354,242 329,218 333,199'
Select-Part fist goblin2 '294,252 307,233 317,229 332,234 349,244 356,238 364,241 373,263 393,257 420,255 429,248 430,276 420,289 401,294 379,292 359,286 340,278 326,270 303,268'
Select-Part sleeve goblin2 '271,214 283,235 279,268 260,282 226,300 218,298 206,278 209,264 227,247 246,232'
Select-Part cuff goblin2 '203,266 211,273 218,289 223,302 207,305 195,283'
Select-Part waist goblin1 '166,169 180,174 219,174 229,171 237,192 223,204 181,204 164,194'
Select-Part glove goblin1 '129,218 139,214 153,216 158,223 158,231 163,244 160,250 155,255 152,260 138,259 133,254 129,245'
Select-Part orb goblin3 '165,90 166,84 168,79 172,74 176,71 181,70 186,71 191,74 194,78 197,85 197,94 195,100 191,105 186,108 181,109 176,108 172,105 168,100 166,95'
Select-Part collar goblin2 '286,272 314,272 318,290 284,289'
$thigh='359,294 390,296 410,303 418,315 417,341 409,351 385,360 374,368 365,382 353,385 344,378 341,360 344,334 344,311'
$shin='348,353 366,352 376,363 394,380 395,413 400,438 395,460 363,460 355,449 357,413 348,389 343,370'
$boot='357,432 399,435 397,451 402,465 401,475 386,477 383,483 325,485 306,484 305,475 315,463 346,449 355,451'
foreach($p in @('thigh','shin','boot')){
    Select-Part $p goblin2 (Get-Variable -Name $p -ValueOnly)
    Select-Part "rear$p" goblin2 (Get-Variable -Name $p -ValueOnly) .62
}
# Split the transparent front into independently pivoting limbs for the
# airborne spin. The cropped wrist receives the portrait's empty mitten.
Select-Part front goblin3 '0,0 418,0 418,124 308,117 295,139 280,166 271,208 292,224 260,255 192,261 160,213 150,137 142,116 0,135'
Select-Part right goblin3 '285,124 303,94 365,189 361,237 311,237 293,216 276,211 276,181'
Select-Part left goblin3 '144,109 161,135 170,192 151,211 119,230 87,206 105,173'
Select-Part legR goblin3 '265,207 301,232 340,268 361,355 367,405 254,405 232,353 254,289 259,267 247,247'
Select-Part legL goblin3 '168,206 202,247 186,273 212,325 116,366 68,357 81,314 114,306 113,263 133,235'

function Add-Leg([int]$i,[bool]$far,[double]$hipY){
    # Solve hip, knee and ankle against a contact track. During stance a boot
    # travels 12 screen pixels per tick, the speed of the scrolling sand.
    $prefix=if($far){'rear'}else{''}
    $hx=if($far){324}else{349}
    $hy=307
    $dx=@(-54,-3,48,96,117,74,-9,-68)[$i]
    $dy=@(0,0,0,99,66,61,93,130)[$i]
    $ankle=@(0,0,-15,-47,-73,-61,-25,12)[$i]
    if($i -le 2){$dy=(132-$hipY)/.234-15-@(35,35,52)[$i]}
    $d=[Math]::Sqrt($dx*$dx+$dy*$dy)
    $a=[Math]::Atan2($dy,$dx)+[Math]::Acos([Math]::Clamp(($d*$d+84*84-94*94)/(2*84*$d),-1.0,1.0))
    $kx=84*[Math]::Cos($a);$ky=84*[Math]::Sin($a)
    $shank=[Math]::Atan2(($dy-$ky),($dx-$kx))*180/[Math]::PI
    Put-Part ($prefix+'boot') 376 450 ($hx+$dx) ($hy+$dy) $ankle 1.05 1
    Put-Part ($prefix+'shin') 356 364 ($hx+$kx) ($hy+$ky) ($shank-76.9) 1.1 1.067
    Put-Part ($prefix+'thigh') 381 311 $hx $hy ($a*180/[Math]::PI-115.2) 1.11 1.41
}
function Add-Fuse([int]$i,[double]$x,[double]$y){
    # Iron shell cut from the dark lens. The fuse tip follows the hand.
    Put-Part orb 181 90 $x $y 0 4.06 3.35
    Put-Part collar 301 281 $x ($y-67) 1 1.18 1.14
    $tx=$x+32+@(3,6,1,-5,-2,4,6,1)[$i]
    $ty=$y-114+@(0,2,-2,4,2,-4,-2,1)[$i]
    foreach($c in @('382119','eab15b')){
        $width=if($c -eq '382119'){11}else{5}
        $pen=[Drawing.Pen]::new([Drawing.ColorTranslator]::FromHtml("#$c"),$width)
        $g.DrawBezier($pen,[single]$x,[single]($y-75),[single]($x-8),[single]($y-106),[single]($tx+4),[single]($ty+32),[single]$tx,[single]$ty)
        $pen.Dispose()
    }
    foreach($r in 36,28,20,13,9,5){
        $color=if($r -gt 16){[Drawing.Color]::FromArgb(51,255,92,5)}elseif($r -gt 7){[Drawing.Color]::FromArgb(211,255,186,17)}else{[Drawing.Color]::Ivory}
        $brush=[Drawing.SolidBrush]::new($color)
        $g.FillEllipse($brush,[single]($tx-$r),[single]($ty-$r),[single](2*$r),[single](2*$r))
        $brush.Dispose()
    }
    for($j=0;$j -lt 7;$j++){
        $a=$j*2.39996+$i*.42
        $r=20+(($i*11+$j*17)%34)
        $px=$tx+[Math]::Cos($a)*$r;$py=$ty+[Math]::Sin($a)*$r
        Add-Square $g $px $py 8 8 'ff8108'
        Add-Square $g ($px+2) ($py+2) 5 5 'fff5a8'
    }
}
function Paint-Runner([int]$i,[bool]$armed){
    $hipY=@(88,92,88,83)[$i%4]
    $rock=@(0,2,1,-2,0,2,1,-2)[$i%8]
    $state=$g.Save()
    $g.TranslateTransform(71,$hipY)
    $g.ScaleTransform(-.232,.234)
    $g.TranslateTransform(-335,-292)
    Add-Leg (($i+4)%8) $true $hipY
    # The forward arm supports the bomb. Its glove replaces the axe grip.
    $rebound=@(0,-6,-10,-6,0,6,9,5)[$i]
    $bombY=191+$rebound
    Put-Part sleeve 268 246 266 239 (14-$rebound*.39) 2.12 1.35
    Put-Part cuff 208 290 141 ($bombY+81) 18 1.45 1.42
    Put-Part pan 454 301 448 296 @(6,14,12,1,-9,-15,-11,-2)[$i]
    Put-Part pack 396 239 396 239 ($rock-1)
    Put-Part chest 335 292 335 292 $rock
    Put-Part waist 202 188 327 261 1 1.32 1.36
    Add-Leg $i $false $hipY
    $armState=$g.Save()
    $g.TranslateTransform(367,192)
    $g.RotateTransform(@(-34,-13,14,37,49,35,3,-24)[$i])
    $g.TranslateTransform(-367,-192)
    Put-Part shoulder 367 192 367 192
    Put-Part fist 404 269 404 269 (@(16,12,3,-4,-10,-7,4,14)[$i])
    $g.Restore($armState)
    Put-Part mask 286 184 281 (183-$rebound*.35) (-2-$rock)
    if($armed){Add-Fuse $i 78 $bombY}
    Put-Part glove 145 217 132 ($bombY+72) 113 1.4 1.94
    $g.Restore($state)
}
function Paint-Reaction([int]$t,[int]$px,[int]$py,[double]$spin,[double]$depth){
    $state=$g.Save()
    $g.TranslateTransform($px,$py)
    $g.RotateTransform($spin)
    $poseScale=.275*$depth
    $g.ScaleTransform($poseScale,$poseScale)
    $g.TranslateTransform(-222,-193)
    $open=if($t -le 10){[Math]::Sin($t*[Math]::PI/11)}else{0}
    $tilt=if($t -ge 11){@(8,2,-6,-11,-14,-13,-9,-4,1,5,7,6,5)[$t-11]}else{0}
    Put-Part legL 174 229 174 229 (30*$open-17) 1 1.16
    Put-Part legR 272 230 272 230 (-28*$open)
    $arm=$g.Save()
    $g.TranslateTransform(147,146)
    $g.RotateTransform((42*$open-4+$tilt*.5))
    $g.TranslateTransform(-147,-146)
    Put-Part left 147 146 147 146
    Put-Part glove 145 217 104 211 34 1.16 1.16
    $g.Restore($arm)
    Put-Part right 302 154 302 154 (-68*$open-6-$tilt*.7)
    Put-Part front 227 200 227 200 $tilt
    $g.Restore($state)
}
$sheet=[Drawing.Bitmap]::new(1800,1050)
$canvas=Get-PenLayer $sheet
for($i=0;$i -lt 8;$i++){
    $run=[Drawing.Bitmap]::new(600,600)
    $g=Get-PenLayer $run
    $g.ScaleTransform(4,4)
    Paint-Runner $i $true
    $g.Dispose()
    Copy-Cell $canvas $run (150*$i) 0 150 150 0 0 600 600
    $run.Dispose()
}
function Add-Shadow($g,$x,$length){
    $brush=[Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(112,30,17,29))
    $g.FillEllipse($brush,[int]($x-$length),127,[int](2*$length),10)
    $brush.Dispose()
}
function Add-Blast($g,[int]$cell,[int]$x,[int]$y,[double]$scale){
    $n=[int](32*$scale)
    Copy-Cell $g $source.bomb ($x-$n) ($y-$n) ($n*2) ($n*2) (100*$cell+20) 20 64 64
}
# Short ballistic arc, then a second, smaller bounce. The first burst cell
# appears at tick 0 and the last cell is held for as long as PLAY stays up.
for($t=0;$t -lt 24;$t++){
    $frame=[Drawing.Bitmap]::new(1800,600)
    $g=Get-PenLayer $frame
    $g.ScaleTransform(4,4)
    $u=[Math]::Min(1.0, $t/11.0)
    $px=[int](270-105*(1-[Math]::Pow(1-$u,1.5)))
    $lift=4*$u*(1-$u)*14
    if($t -gt 11 -and $t -lt 16){$lift=7*[Math]::Sin(($t-11)*[Math]::PI/5)}
    $py=[int](75-$lift)
    Add-Shadow $g $px (35-.56*$lift)
    $spin=if($t -in 1..11){-360*$u}else{0}
    $depth=1-.24*[Math]::Sin([Math]::PI*$u)
    if($t -eq 0){
        $state=$g.Save()
        $g.TranslateTransform(195,0)
        Paint-Runner 3 $false
        $g.Restore($state)
    }else{Paint-Reaction $t $px $py $spin $depth}
    # Flaring fuse, a hot centre, then separate lobes expanding into smoke.
    $cx=326;$cy=56
    if($t -lt 10){
        $heat=205-21*$t
        foreach($r in 88,80,73,66,60,54,48,42,36,30,24,18){
            $halo=[Drawing.SolidBrush]::new([Drawing.Color]::FromArgb([int]($heat*.105),255,176,49))
            $g.FillEllipse($halo,($cx-$r),($cy-$r),(2*$r),(2*$r))
            $halo.Dispose()
        }
    }
    if($t -in 2..17){
        foreach($j in 0..5){
            $age=$t-2-($j%3)
            if($age -lt 0 -or $age -gt 13){continue}
            $phase=$j*[Math]::PI/3+.28
            $r=21+$age*4
            $x=$cx+[Math]::Cos($phase)*$r*1.18
            $y=$cy+[Math]::Sin($phase)*$r*.68+8-$age
            $index=@(12,13,13,14,14,15,15,16,16,17,17,18,18,18)[$age]
            Add-Blast $g $index $x $y (1.45+.13*($j%3))
        }
    }
    if($t -lt 15){
        $cell=@(12,12,13,13,14,14,15,15,16,16,17,17,18,18,18)[$t]
        $s=@(1.65,3,3.3,4.0,4.1,4.25,3.75,3.6,3.4,3.35,3.1,3,2.9,2.8,2.7)[$t]
        Add-Blast $g $cell $cx ($cy+9-$t) $s
        if($t -in 2..6){Add-Blast $g 12 $cx ($cy+5) (2.5-.2*$t)}
    }
    if($t -in 1..21){
        for($i=0;$i -lt 38;$i++){
            $a=$i*2.39996
            $v=3.6+($i%7)*1.43
            $x=$cx+[Math]::Cos($a)*$v*($t+1)
            $y=$cy+([Math]::Sin($a)*$v-4.5)*$t+.48*$t*$t
            if($y -gt 131 -or $y -lt 3){continue}
            $size=if($t -lt 9){4}else{2}
            Add-Square $g $x $y ($size+2) ($size+2) 'd7491c' (255-10*$t)
            Add-Square $g $x $y $size $size 'ffe46c' (255-7*$t)
        }
    }
    if($t -in 11..17){
        foreach($i in 1..10){
            $age=$t-10
            $x=$px+[Math]::Pow(-1,$i)*(15+$age*(3+$i/2))
            $y=130-($i%3+2)*$age+.6*$age*$age
            Add-Square $g $x $y 6 3 'ffe2a6' (255-33*$age)
        }
    }
    # Three small, orbiting fuse stars give the survivor a dazed finish.
    if($t -ge 12){
        foreach($i in 0..2){
            $a=$t*.37+2*$i*[Math]::PI/3
            $x=$px+37*[Math]::Cos($a)
            $y=18+8*[Math]::Sin($a)
            Add-Square $g ($x-7) ($y-2) 15 5 '804224'
            Add-Square $g ($x-2) ($y-7) 5 15 '804224'
            Add-Square $g ($x-6) ($y-1) 13 3 'ffcf42'
            Add-Square $g ($x-1) ($y-6) 3 13 'ffef6b'
            Add-Square $g ($x-2) ($y-2) 5 5 'fff5c4'
        }
    }
    $g.Dispose()
    Copy-Cell $canvas $frame (450*($t%4)) (150*(1+[int][Math]::Floor($t/4))) 450 150 0 0 1800 600
    $frame.Dispose()
}
foreach($p in $cuts.Values){$p.image.Dispose()}
$canvas.Dispose()
$sheet.Save([IO.Path]::GetFullPath($Output),[Drawing.Imaging.ImageFormat]::Png)
$sheet.Dispose()
foreach($pic in $source.Values){$pic.Dispose()}
