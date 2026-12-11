# Links the phone to the PC so the app (port 8000) and relay (port 47811) are reachable
# on the phone as localhost. Works over USB or over Wi-Fi (wireless debugging).
# Run:  powershell -ExecutionPolicy Bypass -File tools\phone_link.ps1
# One-time Wi-Fi pairing: phone Settings > Developer options > Wireless debugging >
# "Pair device with pairing code", then on the PC:  adb pair <IP:port shown> <code>
$adb = "D:\Download\Chrome\platform-tools-latest-windows\platform-tools\adb.exe"

# Connect over Wi-Fi if the phone advertises wireless debugging and isn't connected yet
$svc = & $adb mdns services 2>$null | Select-String "_adb-tls-connect" | Select-Object -First 1
if ($svc) {
    $addr = ($svc.Line -split "\s+") | Where-Object { $_ -match "^\d+\.\d+\.\d+\.\d+:\d+$" } | Select-Object -First 1
    if ($addr -and -not ((& $adb devices) -match [regex]::Escape($addr))) { & $adb connect $addr | Out-Null }
}

$devs = & $adb devices | Select-Object -Skip 1 | Where-Object { $_ -match "\tdevice$" } | ForEach-Object { ($_ -split "\t")[0] }
if (-not $devs) { Write-Host "No phone found. Plug in USB, or turn on Wireless debugging (same Wi-Fi as the PC)."; exit 1 }
foreach ($d in $devs) {
    & $adb -s $d reverse tcp:8000 tcp:8000 | Out-Null
    & $adb -s $d reverse tcp:47811 tcp:47811 | Out-Null
    $kind = if ($d -match ":|_adb-tls") { "Wi-Fi" } else { "USB" }
    Write-Host "Linked ($kind): $d  ->  app http://localhost:8000, relay ws://localhost:47811"
}
