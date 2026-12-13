# Kurulum

64 bit Windows 10/11 için. Herkes aynı sürümleri kullansın.

> **Bu dosyayı bir yapay zekâ asistanına verdiyseniz:** İstenen iş, aşağıdaki programları bu
> sürümlerle kullanıcının bilgisayarına kurmaktır. Önce `install_all.bat -Kontrol` ile eksiklere
> bakın. Lisansları kabul etmeden ve sürücü kurmadan önce kullanıcıdan onay alın. Windows güvenlik
> ayarlarını (Secure Boot, sürücü imza denetimi, Defender) değiştirmeyin.

## Kolay yol

1. Repoyu indirin: `git clone https://github.com/KenanKndl/akilli-sera.git`
2. Klasördeki **`install_all.bat`** dosyasına çift tıklayın, yönetici iznine **Evet** deyin.
3. Listeyi onaylamak için `E` yazın.
4. MPLAB X sırasında açılan sayfadan **MPLAB X v6.20** (Windows) dosyasını indirin, pencereye dönüp Enter'a basın.

Kurulu olanlar atlanır, bu yüzden yarıda kalırsa yeniden çalıştırabilirsiniz.
Hiçbir şey kurmadan durumu görmek için: `.\install_all.bat -Kontrol`

## Sürümler ve kaynaklar

| Program | Sürüm | Ne için | Kaynak |
|---|---|---|---|
| Python | 3.13.17 | Arayüz | [python.org](https://www.python.org/ftp/python/3.13.17/python-3.13.17-amd64.exe) |
| customtkinter, matplotlib, pyserial | 5.2.2, 3.11.2, 3.5 | Arayüz | PyPI, `gui/requirements.txt` |
| XC8 (PIC-AS) | 3.10 | Assembly derleyicisi | [Microchip](https://ww1.microchip.com/downloads/aemDocuments/documents/DEV/ProductDocuments/SoftwareTools/xc8-v3.10-full-install-windows-x64-installer.exe) |
| PIC16Fxxx_DFP | 1.9.176 | XC8 için PIC16F877A desteği | [Microchip](https://packs.download.microchip.com/Microchip.PIC16Fxxx_DFP.1.9.176.atpack) |
| MPLAB X IDE | 6.20 | Proje, simülatör, PIC'e yükleme | [Arşiv sayfası](https://www.microchip.com/en-us/tools-resources/archives/mplab-ecosystem) |
| PICSimLab | 0.9.3 | Sanal PIC16F877A kartı | [GitHub](https://github.com/lcgamboa/picsimlab/releases/tag/v0.9.3) |
| com0com | 3.0.0.0 (signed) | Sanal COM port çifti | [SourceForge](https://sourceforge.net/projects/com0com/files/com0com/3.0.0.0/) |

MPLAB X'te 6.20 bilerek seçildi: PICkit 3'ü destekleyen son sürüm. Dosyaların SHA-256 özetleri `kurulum/kur.ps1` içinde.

## Elle kurulum

`install_all.bat` çalışmazsa programları yukarıdaki kaynaklardan indirip şu sırayla kurun:

1. **Python:** kurulumda "Add python.exe to PATH" işaretli olsun. Sonra `gui/README.md` adımları.
2. **XC8:** lisans türü olarak **Free** seçin.
3. **PIC16Fxxx_DFP:** `.atpack` aslında bir zip dosyasıdır. İçini `%USERPROFILE%\.mchp_packs\Microchip\PIC16Fxxx_DFP\1.9.176` klasörüne açın.
4. **PICSimLab:** varsayılan ayarlarla kurun.
5. **com0com:** x64 kurulumunu yapın. Sonra yönetici olarak açılmış Komut İstemi'nde:
   ```bat
   cd /d "C:\Program Files (x86)\com0com"
   setupc.exe install PortName=COM# PortName=COM#
   ```
6. **MPLAB X:** sürücü sorarsa yükleyin. Sondaki XC8 indirme önerisini geçin. XC-DSC penceresi çıkarsa Next deyin. Bitince aşağıdaki dil ayarını yapın.

## Bilinen sorunlar

- **MPLAB X simülatörü açılmıyor (`null` hatası):** Türkçe Windows'a özgü. `install_all.bat` düzeltir. Elle yapmak için `C:\Program Files\Microchip\MPLABX\v6.20\mplab_platform\etc` içindeki `mplab_ide.conf` ve `mplab_ipe.conf` dosyalarında `default_options="` yazısının hemen sonrasına `-J-Duser.language=en -J-Duser.country=US ` ekleyin. Komut satırındaki `mdb.bat` bu dosyayı kullanmaz; önce `$env:JAVA_TOOL_OPTIONS='-Duser.language=en -Duser.country=US'` çalıştırın.
- **com0com portları çalışmıyor:** Sürücü eski olduğu için Secure Boot açıkken Windows reddedebilir. Güvenlik ayarlarını değiştirmeyin. Bu program yalnızca PICSimLab'i arayüze bağlamak için gerekli; gerçek devrede ve arayüzün kendi simülasyonunda gerekmez.
- **`no device-support files specified`:** PIC16Fxxx_DFP eksik ya da derleyiciye `-mdfp` ile verilmemiş.
- **Port numaraları:** Sanal portlar herkeste farklı olabilir. Script sonunda numaraları yazar.
