# Devre ve devreye alma

![Devre şeması](devre.svg)

## Pin tablosu

| PIC bacağı | Pin | Bağlantı | Yön |
|---|---|---|---|
| 1 | MCLR | 10k ile +5V'a, reset butonu ile GND'ye | giriş |
| 2 | RA0/AN0 | 10k potansiyometrenin orta ucu (diğer uçlar +5V ve GND) | analog giriş |
| 11, 32 | VDD | +5V, **ikisi de bağlanmalı** | besleme |
| 12, 31 | VSS | GND, **ikisi de bağlanmalı** | besleme |
| 13, 14 | OSC1, OSC2 | 4 MHz kristal, iki ucundan 22 pF ile GND'ye | - |
| 17 | RC2/CCP1 | 330 Ω + fan LED'i, GND'ye | PWM çıkış |
| 18 | RC3/SCL | LM75 SCL, 4.7k ile +5V'a | I2C |
| 19 | RD0 | 330 Ω + pompa LED'i, GND'ye | çıkış |
| 20 | RD1 | 330 Ω + alarm LED'i, GND'ye | çıkış |
| 23 | RC4/SDA | LM75 SDA, 4.7k ile +5V'a | I2C |
| 25 | RC6/TX | USB-UART **RXD** | çıkış |
| 26 | RC7/RX | USB-UART **TXD** | giriş |
| 33 | RB0 | Su seviye anahtarı, GND'ye (kapalı = su var) | giriş |
| 34 | RB1 | Mod butonu, GND'ye | giriş |
| 39, 40 | RB6/PGC, RB7/PGD | Yalnızca PICkit | - |

RB0 ve RB1'e harici direnç gerekmez, PIC'in iç pull-up'ları açık.

## Enerji vermeden önce

- [ ] USB-UART modülünün sinyal seviyesi **5V**. 3.3V, RC7 için yeterli olmayabilir.
- [ ] Multimetre ile +5V ve GND arasında kısa devre yok.
- [ ] VDD/VSS çiftlerinin her birinde, bacağa yakın 100 nF var.
- [ ] Kristal ve 22 pF'lar PIC'e olabildiğince yakın.
- [ ] LM75'in A0, A1, A2 uçları GND'de (adres 0x48). Modülde lehim köprüsüyle ayarlanıyor olabilir.
- [ ] LED'lerin uzun bacağı direnç tarafında.
- [ ] Devre tek yerden besleniyor. USB-UART takılıyken PICkit'ten besleme vermeyin.

## PIC'e yükleme

PICkit'i bağlayın: MCLR, +5V, GND, PGD, PGC. PICkit üzerindeki ok 1 numaralı uçtur (MCLR).

1. MPLAB X'te `firmware/sera.X` projesini açın.
2. Üstteki yapılandırma listesinde **default** seçili olsun. `simulasyon` yalnızca PICSimLab içindir, gerçek LM75'i okumaz.
3. **Project Properties > Connected Hardware Tool** altında PICkit'i seçin.
4. **Make and Program Device** düğmesine basın.

## Adım adım devreye alma

Aynı program her adımda kullanılır. Eksik parça programı durdurmaz, bu yüzden parçaları teker teker ekleyin
ve beklenen sonucu görmeden sonrakine geçmeyin.

| Adım | Bağlayın | Beklenen sonuç |
|---|---|---|
| 1 | PIC, besleme, MCLR, kristal, alarm LED'i | Alarm LED'i yanar (su yok, sensör yok) |
| 2 | USB-UART | Arayüz bağlanır; Sıcaklık "Yok" görünür ve Durum'da "Sıcaklık okunamıyor" uyarısı çıkar |
| 3 | LM75 ve pull-up'lar | En çok 1 saniyede oda sıcaklığı görünür |
| 4 | Potansiyometre | Çevirdikçe toprak nemi %0-100 arasında değişir |
| 5 | Su anahtarı | Kapatınca "Su var" olur, alarm söner |
| 6 | Mod butonu | Her basışta arayüzdeki mod değişir |
| 7 | Fan ve pompa LED'leri | Manuel modda kaydırıcı parlaklığı, anahtar pompayı değiştirir |

Otomatik mod: nem %35 ve altında pompa açılır, yaklaşık %61'de kapanır. Sıcaklık 28 °C'de fan açılır,
26 °C'de kapanır (LM75'e parmağınızı koyarak deneyebilirsiniz). Eşikler `firmware/sera.X/sera.inc` içinde.

## Ölçülecekler (rapor için de kullanılabilir)

| Nokta | Beklenen |
|---|---|
| VDD - VSS (iki çiftte de) | 4,75 - 5,25 V |
| MCLR | yaklaşık 5 V, reset'e basınca 0 V |
| RC6, RC3, RC4 (boşta) | yaklaşık 5 V |
| RC6, osiloskop | 500 ms'de bir yaklaşık 6 ms süren paket, 1 bit yaklaşık 104 µs |
| RC2, osiloskop | yaklaşık 3,9 kHz, fan %50 iken doluluk yaklaşık %50 |
| RC3, osiloskop | 500 ms'de bir yaklaşık 100 kHz saat darbeleri |

## Sorun giderme

| Belirti | Bakılacak yer |
|---|---|
| PICkit PIC'i görmüyor | MCLR/PGC/PGD kabloları, iki VDD ve iki VSS, besleme |
| Alarm LED'i bile yanmıyor | Kristal ve 22 pF'lar, MCLR 5 V mu, LED yönü, doğru hex yüklü mü |
| "Port açık ama veri gelmiyor" | TX/RX çapraz mı, GND ortak mı, doğru COM portu mu |
| Veri geliyor ama "Bozuk veri" | Kristal 4 MHz mi, GND bağlantısı, uzun kablo |
| Veri geliyor, komutlar işlemiyor | RC7 - TXD kablosu, modül 5V seviyesinde mi, mod Manuel mi |
| Sıcaklık hep "Yok" | SDA/SCL yer değişmiş olabilir, 4.7k'lar, LM75 adres uçları, modül beslemesi |
| Sıcaklık anlamsız bir değerde | PIC'e `default` derlemesi mi yüklendi (`simulasyon` LM75 ile çalışmaz) |
| PIC ara sıra yeniden başlıyor | 100 nF'lar, gevşek besleme kablosu |
