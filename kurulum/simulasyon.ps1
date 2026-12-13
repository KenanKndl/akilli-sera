# Sanal devreyi ve arayüzü açar. Kullanım: simulasyon_baslat.bat
$ErrorActionPreference = 'Stop'

$Repo = Split-Path $PSScriptRoot -Parent
$Gui = Join-Path $Repo 'gui'
$Pythonw = Join-Path $Gui '.venv\Scripts\pythonw.exe'
$Devre = Join-Path $Repo 'firmware\simulasyon.pzw'
$PicSimLab = 'C:\Program Files\PicsimLab\picsimlab.exe'
$Ayar = Join-Path $env:APPDATA 'picsimlab\picsimlab.ini'

function Stop-WithMessage($Mesaj) {
    Write-Host $Mesaj -ForegroundColor Yellow
    exit 1
}

if (-not (Test-Path $PicSimLab) -or -not (Test-Path $Pythonw)) {
    Stop-WithMessage 'Eksik program var. Önce install_all.bat dosyasını çalıştırın.'
}
if (Get-Process picsimlab -ErrorAction SilentlyContinue) {
    Stop-WithMessage 'PICSimLab zaten açık. Kapatıp yeniden deneyin.'
}

# com0com'un sanal port çifti: biri PICSimLab'e, diğeri arayüze.
$portlar = @(Get-PnpDevice -PresentOnly |
    Where-Object { $_.InstanceId -like 'COM0COM\PORT\CNC[AB]0' -and $_.Status -eq 'OK' } |
    Sort-Object InstanceId |
    ForEach-Object { if ($_.FriendlyName -match '\((COM\d+)\)') { $Matches[1] } })
if ($portlar.Count -ne 2) {
    Stop-WithMessage 'Sanal COM portları bulunamadı (com0com). Ayrıntı: docs\kurulum.md, Bilinen sorunlar.'
}

# PICSimLab seri portu devre dosyasından değil kendi ayarından okur.
$satir = "picsimlab_wser`t= `"$($portlar[0])`""
if (Test-Path $Ayar) {
    $metin = [IO.File]::ReadAllText($Ayar)
    if ($metin -match '(?m)^picsimlab_wser\s*=') {
        $metin = $metin -replace '(?m)^picsimlab_wser\s*=[^\r\n]*', $satir
    } else {
        $metin = $metin.TrimEnd() + "`r`n$satir`r`n"
    }
} else {
    New-Item -ItemType Directory -Force (Split-Path $Ayar) | Out-Null
    # Sürüm ve kart satırları yoksa PICSimLab bu dosyayı varsayılanlarla ezer.
    $metin = "picsimlab_version`t= `"0.9.3`"`r`npicsimlab_lab`t= `"Breadboard`"`r`n$satir`r`n"
}
[IO.File]::WriteAllText($Ayar, $metin)

Start-Process $PicSimLab -ArgumentList "`"$Devre`""
Start-Process $Pythonw -ArgumentList 'main.py' -WorkingDirectory $Gui

Write-Host 'Sanal devre ve arayüz açılıyor.' -ForegroundColor Green
Write-Host "Arayüzde $($portlar[1]) portunu seçip Bağlan'a basın."
Write-Host 'Sıcaklık, nem, su anahtarı ve buton PICSimLab''in "Spare parts" penceresinde.'
exit 0
