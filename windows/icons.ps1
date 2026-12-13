param([string]$Source,[string]$Out)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$logo=[Drawing.Image]::FromFile($Source)
try {
    foreach($size in 16,24,32,48,64,128,256) {
        $bitmap=New-Object Drawing.Bitmap($size,$size)
        $surface=[Drawing.Graphics]::FromImage($bitmap)
        $surface.InterpolationMode=[Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
        $surface.PixelOffsetMode=[Drawing.Drawing2D.PixelOffsetMode]::HighQuality
        $surface.DrawImage($logo,0,0,$size,$size)
        $surface.Dispose()
        $bitmap.Save([IO.Path]::Combine($Out,"$size.png"),[Drawing.Imaging.ImageFormat]::Png)
        $bitmap.Dispose()
    }
} finally { $logo.Dispose() }
