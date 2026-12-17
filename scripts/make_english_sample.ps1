# PowerShell script: generates a short English speech sample using Windows TTS (no internet needed).
# Run: powershell -ExecutionPolicy Bypass -File scripts\make_english_sample.ps1
Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$outPath = Join-Path $PSScriptRoot "samples\english_sample.wav"
$synth.SetOutputToWaveFile($outPath)
$synth.Speak("Good morning class. Today we will learn about Ohm's law. Voltage equals current times resistance. When we double the current in a circuit with fixed resistance, the voltage doubles too. Does anyone have a question about that?")
$synth.Dispose()
Write-Host "Wrote $outPath ($((Get-Item $outPath).Length) bytes)"