param([string]$dir)
Add-Type -AssemblyName System.Speech
$data = Get-Content "$dir\sections.json" -Raw -Encoding UTF8 | ConvertFrom-Json
New-Item -ItemType Directory -Force "$dir\lines" | Out-Null
foreach ($lang in @("ja","en")) {
  $voices = if ($lang -eq "ja") { @("Microsoft Haruka Desktop") } else { @("Microsoft Zira Desktop","Microsoft David Desktop") }
  $si = 0
  foreach ($sec in $data.$lang) {
    $si++
    foreach ($v in $voices) { foreach ($rate in @(0, 2)) {
      $k = 0
      foreach ($ln in $sec) {
        $s = New-Object System.Speech.Synthesis.SpeechSynthesizer
        $s.SelectVoice($v); $s.Rate = $rate
        $tag = ($v -split ' ')[1]
        $s.SetOutputToWaveFile("$dir\lines\${lang}_${si}_${tag}_${rate}_$k.wav"); $s.Speak($ln); $s.Dispose()
        $k++
      }
    } }
  }
}
