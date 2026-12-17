param(
    [Parameter(Mandatory=$true)][string]$PagesDir,
    [Parameter(Mandatory=$true)][string]$OutFile
)

Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]

$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]

function Await($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}

$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if (-not $engine) {
    Write-Error "Windows.Media.Ocr engine unavailable."
    exit 1
}

$files = Get-ChildItem -Path $PagesDir -Filter "*.jpg" | Sort-Object {
    $parts = $_.BaseName -split '-'
    [int]$parts[1]
}

$sb = [System.Text.StringBuilder]::new()
foreach ($f in $files) {
    $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($f.FullName)) ([Windows.Storage.StorageFile])
    $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $w = [double]$bitmap.PixelWidth
    $res = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
    $stream.Dispose()

    $midX = $w * 0.48
    $left = New-Object System.Collections.Generic.List[object]
    $right = New-Object System.Collections.Generic.List[object]

    foreach ($line in $res.Lines) {
        $words = @($line.Words)
        if ($words.Count -eq 0) { continue }
        $first = $words[0].BoundingRect
        $last = $words[$words.Count - 1].BoundingRect
        $xMin = [double]$first.X
        $xMax = [double]$last.X + [double]$last.Width
        $yTop = [double]$first.Y
        if ($xMin -gt ($w * 0.94) -or $xMax -lt ($w * 0.04)) { continue }
        $item = [PSCustomObject]@{ Y = [math]::Round($yTop / 12.0); X = $xMin; Text = $line.Text }
        if ($xMin -lt $midX -and ($xMax - $xMin) -gt ($w * 0.55)) {
            $left.Add($item)
        } elseif ((($xMin + $xMax) / 2.0) -lt $midX) {
            $left.Add($item)
        } else {
            $right.Add($item)
        }
    }

    $null = $sb.AppendLine("=== PAGE $($f.BaseName) ===")
    foreach ($it in ($left | Sort-Object Y, X)) {
        $null = $sb.AppendLine($it.Text)
    }
    $null = $sb.AppendLine("--- RIGHT COLUMN ---")
    foreach ($it in ($right | Sort-Object Y, X)) {
        $null = $sb.AppendLine($it.Text)
    }
    $null = $sb.AppendLine("")
}

$outDir = Split-Path -Parent $OutFile
if (-not (Test-Path $outDir)) { New-Item -ItemType Directory -Path $outDir -Force | Out-Null }
[System.IO.File]::WriteAllText($OutFile, $sb.ToString(), [System.Text.Encoding]::UTF8)
Write-Host "OCR OK: $($files.Count) pages -> $OutFile"
