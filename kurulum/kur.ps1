# SAGE (Akıllı Sera) kurulumu. Kullanım: install_all.bat
#   install_all.bat            eksik programları kurar
#   install_all.bat -Kontrol   hiçbir şey kurmadan durumu gösterir
param(
    [switch]$Kontrol,
    [string]$KullaniciSid  # Yönetici izni istenirken script kendisi doldurur.
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$Repo = Split-Path $PSScriptRoot -Parent
$Gui = Join-Path $Repo 'gui'
$VenvPython = Join-Path $Gui '.venv\Scripts\python.exe'
$Python = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'
$PicAs = 'C:\Program Files\Microchip\xc8\v3.10\pic-as\bin\pic-as.exe'
$Dfp = Join-Path $env:USERPROFILE '.mchp_packs\Microchip\PIC16Fxxx_DFP\1.9.176'
$PicSimLab = 'C:\Program Files\PicsimLab\picsimlab.exe'
$Com0com = 'C:\Program Files (x86)\com0com'
$Mplab = 'C:\Program Files\Microchip\MPLABX\v6.20'
$MplabIde = Join-Path $Mplab 'mplab_platform\bin\mplab_ide64.exe'
$MplabAyarlari = 'mplab_ide.conf', 'mplab_ipe.conf' | ForEach-Object { Join-Path $Mplab "mplab_platform\etc\$_" }
$MplabSayfa = 'https://www.microchip.com/en-us/tools-resources/archives/mplab-ecosystem'
$Temp = Join-Path $env:TEMP 'akilli-sera-kurulum'

$Dosyalar = @{
    Python = @{
        Ad = 'python-3.13.17-amd64.exe'
        Url = 'https://www.python.org/ftp/python/3.13.17/python-3.13.17-amd64.exe'
        Sha256 = '5DA012101BA2E17113A9A1CD901E9CE1441086F2B7ECB5DE06EC94163899A190'
    }
    XC8 = @{
        Ad = 'xc8-v3.10-full-install-windows-x64-installer.exe'
        Url = 'https://ww1.microchip.com/downloads/aemDocuments/documents/DEV/ProductDocuments/SoftwareTools/xc8-v3.10-full-install-windows-x64-installer.exe'
        Sha256 = 'BA2992D849166B4EC29A2D5611BD47E1D48BEA079669066BD1DF5ACB4B91E1EF'
    }
    DFP = @{
        Ad = 'Microchip.PIC16Fxxx_DFP.1.9.176.atpack'
        Url = 'https://packs.download.microchip.com/Microchip.PIC16Fxxx_DFP.1.9.176.atpack'
        Sha256 = 'C5C3CE16F908635A6858FC128494B82AE9AA61B7F5AB932A12843BBDFA8F8F62'
    }
    PICSimLab = @{
        Ad = 'PICSimLab_0.9.3_260920_win64_setup.exe'
        Url = 'https://github.com/lcgamboa/picsimlab/releases/download/v0.9.3/PICSimLab_0.9.3_260920_win64_setup.exe'
        Sha256 = 'ACB584B83C60E93AE35060D458BB2E2F28E2287683E2DE83FFF3999357902DC4'
    }
    com0com = @{
        Ad = 'com0com-3.0.0.0-i386-and-x64-signed.zip'
        Url = 'https://sourceforge.net/projects/com0com/files/com0com/3.0.0.0/com0com-3.0.0.0-i386-and-x64-signed.zip/download'
        Sha256 = '6E5D4359865277430D4AE88C73FB7E648A0ED8E81AEA5002478179CFCB0BB0E1'
    }
}
$MplabSha256 = '28DB195FB4277853A42CF34DA7A6F68A6453B77ED8530C9D9499E4CC67D17782'

# --- Yardımcılar ---

function Get-Download($Dosya) {
    $hedef = Join-Path $Temp $Dosya.Ad
    if ((Test-Path $hedef) -and (Get-FileHash $hedef).Hash -eq $Dosya.Sha256) { return $hedef }
    Write-Host "  İndiriliyor: $($Dosya.Ad)"
    & curl.exe --fail --location --silent --show-error --retry 3 --output $hedef $Dosya.Url
    if ($LASTEXITCODE -ne 0) { throw "İndirilemedi: $($Dosya.Url)" }
    if ((Get-FileHash $hedef).Hash -ne $Dosya.Sha256) {
        Remove-Item $hedef
        throw "$($Dosya.Ad) beklenen dosya değil (SHA-256 tutmuyor), kurulmadı."
    }
    return $hedef
}

function Invoke-Installer($Yol, $Argumanlar) {
    Write-Host '  Kuruluyor, birkaç dakika sürebilir...'
    $secenekler = @{ FilePath = $Yol; PassThru = $true; Wait = $true }
    if ($Argumanlar) { $secenekler.ArgumentList = $Argumanlar }
    $islem = Start-Process @secenekler
    if ($islem.ExitCode -notin 0, 3010) { throw "Kurulum programı hata verdi (kod $($islem.ExitCode))." }
}

function Invoke-Checked($Aciklama, $Program, $Argumanlar) {
    & $Program @Argumanlar | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "$Aciklama başarısız oldu (kod $LASTEXITCODE)." }
}

function Get-VirtualPorts {
    @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue |
        Where-Object { $_.InstanceId -like 'COM0COM\PORT\*' -and $_.Status -eq 'OK' } |
        ForEach-Object { if ($_.FriendlyName -match '\((COM\d+)\)') { $Matches[1] } })
}

function Test-GuiPackages {
    if (-not (Test-Path $VenvPython)) { return $false }
    $kod = "from importlib.metadata import version as v; import sys; sys.exit([v('customtkinter'), v('matplotlib'), v('pyserial'), v('pillow')] != ['5.2.2', '3.11.2', '3.5', '13.0.0'])"
    # PS 5.1, hata akışına yazılanı istisnaya çevirmesin.
    $ErrorActionPreference = 'SilentlyContinue'
    & $VenvPython -c $kod 2>$null
    return $LASTEXITCODE -eq 0
}

function Test-Mplab {
    # Kurulum sürerken dosyalar yerinde görünür; bitmesini bekle.
    (Test-Path $MplabIde) -and -not (Get-Process 'MPLABX-v6.20-windows-installer*' -ErrorAction SilentlyContinue)
}

# Türkçe Windows'ta MPLAB X simülatörü açılmıyor ("null" hatası). Yalnızca MPLAB X'i
# İngilizce başlatmak sorunu çözüyor; Windows'un dili değişmez.
function Test-MplabLanguage {
    if (-not (Test-Mplab)) { return $false }
    foreach ($ayar in $MplabAyarlari) {
        if ([IO.File]::ReadAllText($ayar) -notmatch '(?m)^default_options=".*-J-Duser\.language=en') { return $false }
    }
    return $true
}

function Test-Compile {
    if (-not (Test-Path $PicAs) -or -not (Test-Path "$Dfp\xc8")) { return $false }
    $klasor = Join-Path $Temp 'derleme'
    New-Item -ItemType Directory -Force $klasor | Out-Null
    $hex = Join-Path $klasor 'test.hex'
    if (Test-Path $hex) { Remove-Item $hex }
    $ErrorActionPreference = 'SilentlyContinue'
    Push-Location $klasor
    & $PicAs '-mcpu=16F877A' "-mdfp=$Dfp\xc8" '-Wl,-presetVec=0h' -o test.hex "$PSScriptRoot\test.S" 2>&1 | Out-Null
    $kod = $LASTEXITCODE
    Pop-Location
    return $kod -eq 0 -and (Test-Path $hex)
}

# --- Kurulum adımları ---

function Install-Python {
    Invoke-Installer (Get-Download $Dosyalar.Python) '/quiet InstallAllUsers=0 PrependPath=1 Include_launcher=0'
}

function Install-XC8 {
    # --netservername zorunlu ama ücretsiz lisansta kullanılmıyor.
    Invoke-Installer (Get-Download $Dosyalar.XC8) '--mode unattended --unattendedmodeui none --netservername localhost --LicenseType FreeMode'
}

function Install-Dfp {
    $paket = Get-Download $Dosyalar.DFP
    if (Test-Path $Dfp) { Remove-Item $Dfp -Recurse -Force }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [System.IO.Compression.ZipFile]::ExtractToDirectory($paket, $Dfp)
}

function Install-PicSimLab {
    Invoke-Installer (Get-Download $Dosyalar.PICSimLab) '/S'
}

function Install-Com0com {
    if (-not (Test-Path "$Com0com\setupc.exe")) {
        $arsiv = Get-Download $Dosyalar.com0com
        $klasor = Join-Path $Temp 'com0com'
        Expand-Archive $arsiv $klasor -Force
        Invoke-Installer "$klasor\Setup_com0com_v3.0.0.0_W7_x64_signed.exe" '/S'
    }
    Push-Location $Com0com
    try {
        $liste = & .\setupc.exe list | Out-String
        if ($liste -notmatch 'CNCA\d') {
            # COM#: portlar normal COM portu gibi görünsün, numarayı Windows versin.
            Invoke-Checked 'Sanal port oluşturma' '.\setupc.exe' @('--silent', 'install', 'PortName=COM#', 'PortName=COM#')
            Start-Sleep -Seconds 5
        }
    } finally { Pop-Location }
    if ((Get-VirtualPorts).Count -lt 2) {
        throw 'Sürücü kuruldu ama sanal portlar çalışmıyor. Secure Boot açıksa Windows bu eski sürücüyü reddediyor olabilir. Güvenlik ayarlarınızı değiştirmeyin; gerçek devre için bu program gerekmez.'
    }
}

function Install-Mplab {
    if (Get-Process 'MPLABX-v6.20-windows-installer*' -ErrorAction SilentlyContinue) {
        throw 'MPLAB X kurulumu zaten açık. Bitince install_all.bat''ı yeniden çalıştırın.'
    }
    $indirilenler = (New-Object -ComObject Shell.Application).NameSpace('shell:Downloads').Self.Path
    Write-Host '  MPLAB X otomatik indirilemiyor, tarayıcıdan indirmeniz gerekiyor (yaklaşık 920 MB).'
    $sayfaAcildi = $false
    while ($true) {
        $dosya = Get-ChildItem $indirilenler -Filter 'MPLABX-v6.20-windows-installer*.exe' -ErrorAction SilentlyContinue |
            Where-Object { (Get-FileHash $_.FullName).Hash -eq $MplabSha256 } | Select-Object -First 1
        if ($dosya) { break }
        if (-not $sayfaAcildi) {
            Start-Process $MplabSayfa
            $sayfaAcildi = $true
            Write-Host "  Açılan sayfada Windows için 'MPLAB X v6.20' bağlantısına tıklayın."
            Write-Host "  ('MPLAB IDE v6.20' eski ve farklı bir programdır.) Kayıt yeri: $indirilenler"
        } else {
            Write-Host '  Tamamlanmış dosya bulunamadı.' -ForegroundColor Yellow
        }
        $yanit = Read-Host '  İndirme bitince Enter, şimdilik atlamak için A'
        if ($yanit -eq 'A') { throw 'Atlandı. Dosyayı indirip install_all.bat''ı yeniden çalıştırın.' }
    }
    Write-Host '  Kurulum penceresi açılıyor. Adımları ilerletin, sürücü sorulursa Yükle deyin.'
    Write-Host '  Son ekranda XC8 indirme önerisinin işaretini kaldırın, o zaten kurulu.'
    Invoke-Installer $dosya.FullName
}

function Set-MplabLanguage {
    if (-not (Test-Mplab)) { throw 'Önce MPLAB X kurulumu bitmeli.' }
    foreach ($ayar in $MplabAyarlari) {
        $metin = [IO.File]::ReadAllText($ayar)
        if ($metin -match '(?m)^default_options=".*-J-Duser\.language=en') { continue }
        $yeni = $metin -replace '(?m)^default_options="', 'default_options="-J-Duser.language=en -J-Duser.country=US '
        if ($yeni -eq $metin) { throw "Beklenen satır bulunamadı: $ayar" }
        [IO.File]::WriteAllText($ayar, $yeni)
    }
}

function Install-GuiPackages {
    if (-not (Test-Path $Python)) { throw 'Önce Python kurulmalı.' }
    if (-not (Test-Path $VenvPython)) { Invoke-Checked 'Python ortamı' $Python @('-m', 'venv', "$Gui\.venv") }
    Invoke-Checked 'Paket kurulumu' $VenvPython @('-m', 'pip', 'install', '--quiet', '--disable-pip-version-check', '-r', "$Gui\requirements.txt")
}

$Adimlar = @(
    @{ Ad = 'Python 3.13'; Var = { Test-Path $Python }; Kur = { Install-Python } }
    @{ Ad = 'Arayüzün Python paketleri'; Var = { Test-GuiPackages }; Kur = { Install-GuiPackages } }
    @{ Ad = 'XC8 3.10 (PIC-AS)'; Var = { Test-Path $PicAs }; Kur = { Install-XC8 } }
    @{ Ad = 'PIC16F destek paketi 1.9.176'; Var = { Test-Path "$Dfp\xc8" }; Kur = { Install-Dfp } }
    @{ Ad = 'Deneme kodunu derleme'; Var = { Test-Compile }; Kur = { throw 'XC8 veya destek paketi çalışmıyor.' } }
    @{ Ad = 'PICSimLab 0.9.3'; Var = { Test-Path $PicSimLab }; Kur = { Install-PicSimLab } }
    @{ Ad = 'com0com sanal portları'; Var = { (Get-VirtualPorts).Count -ge 2 }; Kur = { Install-Com0com } }
    @{ Ad = 'MPLAB X IDE 6.20'; Var = { Test-Mplab }; Kur = { Install-Mplab } }
    @{ Ad = 'MPLAB X dil ayarı'; Var = { Test-MplabLanguage }; Kur = { Set-MplabLanguage } }
)

# --- Çalıştırma ---

if (-not [Environment]::Is64BitOperatingSystem) { throw '64 bit Windows gerekiyor.' }

$kimlik = [Security.Principal.WindowsIdentity]::GetCurrent()
$yonetici = ([Security.Principal.WindowsPrincipal]$kimlik).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $Kontrol -and -not $yonetici) {
    Write-Host 'Yönetici izni isteniyor. Kurulum yeni pencerede devam edecek.'
    $argumanlar = "/c `"`"$Repo\install_all.bat`" -KullaniciSid $($kimlik.User.Value)`""
    try { Start-Process cmd.exe -Verb RunAs -ArgumentList $argumanlar }
    catch { Write-Host 'Yönetici izni verilmedi, hiçbir şey kurulmadı.' -ForegroundColor Yellow; exit 1 }
    exit 0
}

if ($KullaniciSid -and $KullaniciSid -ne $kimlik.User.Value) {
    Write-Host 'Yönetici izni başka bir hesapla verildi. Python yanlış hesaba kurulacağı için durduruldu.' -ForegroundColor Red
    Write-Host 'Kendi hesabınız yönetici değilse docs\kurulum.md içindeki elle kurulum adımlarını izleyin.'
    exit 1
}

New-Item -ItemType Directory -Force $Temp | Out-Null
Write-Host "`nSAGE kurulumu`n" -ForegroundColor Cyan

if (-not $Kontrol) {
    Write-Host 'Eksik olanlar resmî sitelerinden indirilip kurulacak:'
    $Adimlar | Where-Object { $_.Ad -notin 'Deneme kodunu derleme', 'MPLAB X dil ayarı' } | ForEach-Object { Write-Host "  - $($_.Ad)" }
    Write-Host "`nDevam ederseniz bu programların lisans sözleşmelerini kabul etmiş olursunuz."
    Write-Host 'com0com bir Windows sürücüsü kurar. Windows güvenlik ayarlarınız değiştirilmez.'
    if ((Read-Host "`nDevam edilsin mi? (E/H)") -ne 'E') { Write-Host 'Hiçbir şey kurulmadı.'; exit 0 }
}

$sonuclar = foreach ($adim in $Adimlar) {
    Write-Host "`n$($adim.Ad)" -ForegroundColor Cyan
    $durum = 'TAMAM'; $not = ''
    try {
        if (& $adim.Var) { Write-Host '  Hazır.' }
        elseif ($Kontrol) { $durum = 'EKSİK'; Write-Host '  Eksik.' -ForegroundColor Yellow }
        else {
            & $adim.Kur | Out-Host
            if (-not (& $adim.Var)) { throw 'Kurulum bitti ama kontrol başarısız.' }
            Write-Host '  Kuruldu.' -ForegroundColor Green
        }
    } catch {
        $durum = 'HATA'; $not = $_.Exception.Message
        Write-Host "  $not" -ForegroundColor Red
    }
    [pscustomobject]@{ Program = $adim.Ad; Durum = $durum; Not = $not }
}

Write-Host "`n--- Sonuç ---" -ForegroundColor Cyan
foreach ($s in $sonuclar) {
    $renk = if ($s.Durum -eq 'TAMAM') { 'Green' } else { 'Yellow' }
    Write-Host ('{0,-7} {1}' -f $s.Durum, $s.Program) -ForegroundColor $renk
}
$portlar = Get-VirtualPorts
if ($portlar.Count -ge 2) {
    Write-Host "`nSanal port çifti: $($portlar -join ' <-> '). Birini PICSimLab'de, diğerini arayüzde seçin."
}
if ($sonuclar.Durum -ne 'TAMAM') {
    Write-Host "`nEksik kalanlar için install_all.bat'ı yeniden çalıştırabilirsiniz; hazır olanlar atlanır."
    exit 1
}
Write-Host "`nHer şey hazır. Bu pencereyi kapatabilirsiniz." -ForegroundColor Green
exit 0
