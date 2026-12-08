param(
    [string]$Language = "zh-CN",
    [int]$TimeoutSeconds = 15,
    [string]$OutputFile = ""
)

$ErrorActionPreference = "Stop"

function Save-Result {
    param(
        [bool]$Ok,
        [string]$Text,
        [string]$ErrorCode,
        [double]$Confidence,
        [string]$RecognizedLanguage
    )
    if (-not $OutputFile) { return }
    $payload = [ordered]@{
        ok = $Ok
        text = $Text
        error = $ErrorCode
        confidence = $Confidence
        language = $RecognizedLanguage
    }
    $json = $payload | ConvertTo-Json -Compress
    [System.IO.File]::WriteAllText(
        $OutputFile,
        $json,
        (New-Object System.Text.UTF8Encoding($false))
    )
}

try {
    if (-not $OutputFile) {
        throw "missing OutputFile"
    }
    Add-Type -AssemblyName System.Speech
    $recognizerInfo = [System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers() |
        Where-Object { $_.Culture.Name -eq $Language } |
        Select-Object -First 1
    if ($null -eq $recognizerInfo) {
        Save-Result $false "" "no_recognizer" 0 $Language
        exit 0
    }

    $engine = New-Object System.Speech.Recognition.SpeechRecognitionEngine($recognizerInfo)
    $engine.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
    $engine.InitialSilenceTimeout = [TimeSpan]::FromSeconds(8)
    $engine.BabbleTimeout = [TimeSpan]::FromSeconds(5)
    $engine.EndSilenceTimeout = [TimeSpan]::FromSeconds(0.8)
    $engine.EndSilenceTimeoutAmbiguous = [TimeSpan]::FromSeconds(1.2)
    $engine.SetInputToDefaultAudioDevice()

    $seconds = [Math]::Max(3, [Math]::Min(45, $TimeoutSeconds))
    $result = $engine.Recognize([TimeSpan]::FromSeconds($seconds))
    if ($null -eq $result) {
        Save-Result $false "" "no_speech" 0 $Language
    }
    else {
        Save-Result $true $result.Text "" $result.Confidence $Language
    }
}
catch {
    $message = $_.Exception.Message
    if ($message -match "audio|microphone|input device") {
        Save-Result $false "" "mic_unavailable" 0 $Language
    }
    elseif ($message -match "recognizer") {
        Save-Result $false "" "no_recognizer" 0 $Language
    }
    else {
        Save-Result $false "" ("error: " + $message) 0 $Language
    }
}
