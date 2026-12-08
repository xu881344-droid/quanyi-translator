param(
    [Parameter(Mandatory = $true)][string]$ImagePath,
    [Parameter(Mandatory = $true)][string]$OutPath,
    [string]$Languages = ""
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$script:result = [ordered]@{
    ok      = $false
    error   = ""
    width   = 0
    height  = 0
    engines = @()
}

function Await-WinRT {
    param(
        [Parameter(Mandatory = $true)]$Operation,
        [Parameter(Mandatory = $true)][Type]$ResultType
    )
    $asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq 'AsTask' -and
        $_.GetParameters().Count -eq 1 -and
        $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
    })[0]
    $netTask = $asTaskGeneric.MakeGenericMethod($ResultType).Invoke($null, @($Operation))
    $netTask.Wait(-1) | Out-Null
    return $netTask.Result
}

function Write-Result {
    $json = $script:result | ConvertTo-Json -Depth 8 -Compress
    [System.IO.File]::WriteAllText($OutPath, $json, [System.Text.Encoding]::UTF8)
}

try {
    $null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
    $null = [Windows.Storage.FileAccessMode, Windows.Storage, ContentType = WindowsRuntime]
    $null = [Windows.Storage.Streams.IRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime]
    $null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime]
    $null = [Windows.Graphics.Imaging.SoftwareBitmap, Windows.Foundation, ContentType = WindowsRuntime]
    $null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
    $null = [Windows.Globalization.Language, Windows.Foundation, ContentType = WindowsRuntime]
    $null = [Windows.Foundation.IAsyncOperation`1, Windows.Foundation, ContentType = WindowsRuntime]

    $file = Await-WinRT ([Windows.Storage.StorageFile]::GetFileFromPathAsync($ImagePath)) ([Windows.Storage.StorageFile])
    $stream = Await-WinRT ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $decoder = Await-WinRT ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $softwareBitmap = Await-WinRT ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])

    $script:result.width = [int]$decoder.PixelWidth
    $script:result.height = [int]$decoder.PixelHeight

    $installed = @([Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages | ForEach-Object { $_.LanguageTag })
    $requested = @()
    if ($Languages -and $Languages.Trim().Length -gt 0) {
        $requested = @($Languages.Split(",") | ForEach-Object { $_.Trim() } | Where-Object { $_ })
    }
    else {
        $requested = $installed
    }

    $engines = @()
    $tried = @{}
    foreach ($tag in $requested) {
        if ($tried.ContainsKey($tag)) { continue }
        $tried[$tag] = $true
        try {
            $language = New-Object Windows.Globalization.Language($tag)
            $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($language)
            if ($null -eq $engine) { continue }
            $ocr = Await-WinRT ($engine.RecognizeAsync($softwareBitmap)) ([Windows.Media.Ocr.OcrResult])
            $lines = @()
            foreach ($line in $ocr.Lines) {
                $lines += [ordered]@{
                    text = [string]$line.Text
                }
            }
            $engines += [ordered]@{
                language = $tag
                text     = $ocr.Text
                lines    = $lines
            }
        }
        catch {
            $engines += [ordered]@{
                language = $tag
                text     = ""
                lines    = @()
                error    = $_.Exception.Message
            }
        }
    }

    $script:result.engines = $engines
    $script:result.ok = $true
}
catch {
    $script:result.error = $_.Exception.Message
}
Write-Result
