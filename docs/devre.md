# Devre ve devreye alma

![Devre şeması](devre.svg)

## Pin tablosu

| PIC bacağı | Pin | Bağlantı | Yön |
|---|---|---|---|
| 1 | MCLR | 10k ile +5V'a, reset butonu ile GND'ye | giriş |
| 2 | RA0/AN0 | 1. potansiyometrenin orta ucu, toprak nemi (diğer uçlar +5V ve GND) | analog giriş |
| 3 | RA1/AN1 | 2. potansiyometrenin orta ucu, ortam ışığı (devrede bağlı, firmware okumuyor) | - |
| 11, 32 | VDD | +5V, **ikisi de bağlanmalı** | besleme |
| 12, 31 | VSS | GND, **ikisi de bağlanmalı** | besleme |
| 13, 14 | OSC1, OSC2 | 4 MHz kristal, iki ucundan 22 pF ile GND'ye | - |
| 17 | RC2/CCP1 | 330 Ω + mavi fan LED'i, GND'ye | PWM çıkış |
| 18 | RC3/SCL | LM75 SCL, 4.7k ile +5V'a | I2C |
| 23 | RC4/SDA | LM75 SDA, 4.7k ile +5V'a | I2C |
| 25 | RC6/TX | CH340G **RXD** (beyaz kablo) | çıkış |
| 26 | RC7/RX | CH340G **TXD** (yeşil kablo) | giriş |
| 33 | RB0 | Su seviye butonu +5V'a, 10k ile GND'ye (basılı = depo boş) | giriş |
| 34 | RB1 | Mod butonu +5V'a, 10k ile GND'ye (basılı = 1) | giriş |
| 35 | RB2 | 330 Ω + yeşil pompa LED'i, GND'ye | çıkış |
| 36 | RB3/PGM | 330 Ω + kırmızı alarm LED'i, GND'ye (LVP kapalı olduğu için normal çıkış) | çıkış |
| 39, 40 | RB6/PGC, RB7/PGD | Yalnızca PICkit 2 (ICSP) | - |

RB0 ve RB1'de dışarıda 10k pull-down var, bu yüzden PIC'in iç pull-up'ları kapalı (`OPTION_REG` bit 7 = 1).
İkisi birden açık olsaydı giriş 1,5-2 V civarında kalır, 0 mı 1 mi okunacağı belli olmazdı.

## Enerji vermeden önce

- [ ] USB-UART modülünün sinyal seviyesi **5V**. 3.3V, RC7 için yeterli olmayabilir.
- [ ] Multimetre ile +5V ve GND arasında kısa devre yok.
- [ ] VDD/VSS çiftlerinin her birinde, bacağa yakın 100 nF var.
- [ ] Kristal ve 22 pF'lar PIC'e olabildiğince yakın.
- [ ] LM75'in A0, A1, A2 uçları GND'de (adres 0x48). Modülde lehim köprüsüyle ayarlanıyor olabilir.
- [ ] LED'lerin uzun bacağı direnç tarafında.
- [ ] Devre tek yerden besleniyor. USB-UART takılıyken PICkit'ten besleme vermeyin.

## PIC'e yükleme

Önce hex dosyasını üretin: `firmware/derle.bat` (çıktı `firmware/build/sera.hex`) ya da MPLAB X'te **default** yapılandırmasıyla **Build**.
`simulasyon` yapılandırması yalnızca PICSimLab içindir, gerçek LM75A'yı okumaz.

**Programlamadan önce CH340G'nin kırmızı (+5V) kablosunu çıkarın.** Devreyi iki kaynak aynı anda beslememeli.
PICkit 2'yi ICSP soketine takın: 1 MCLR, 2 VDD, 3 GND, 4 PGD (bacak 40), 5 PGC (bacak 39), 6 boş. PICkit üzerindeki ok 1 numaralı uçtur.

**PICkit 2 ile (lab'daki programlayıcı):** "PICkit 2 Programmer" programında **File > Import Hex** ile `sera.hex`'i seçin, **Write** deyin.
Yapılandırma bitleri (XT, WDT açık, LVP kapalı) hex dosyasının içinde gelir, ayrıca bir şey seçmeyin.
Lab'ın eğitim kiti kullanılıyorsa aynı `sera.hex` kitin yazılımıyla yüklenir.

**PICkit 3 / 4 ile:** MPLAB X'te **Project Properties > Connected Hardware Tool** altında programlayıcıyı seçip **Make and Program Device**.

## Adım adım devreye alma

Aynı program her adımda kullanılır. Eksik parça programı durdurmaz, bu yüzden parçaları teker teker ekleyin
ve beklenen sonucu görmeden sonrakine geçmeyin.

| Adım | Bağlayın | Beklenen sonuç |
|---|---|---|
| 1 | PIC, besleme, MCLR, kristal, alarm LED'i | Alarm LED'i yanar (sensör yok) |
| 2 | USB-UART | Arayüz bağlanır; Sıcaklık "Yok" görünür ve Durum'da "Sıcaklık okunamıyor" uyarısı çıkar |
| 3 | LM75 ve pull-up'lar | En çok 1 saniyede oda sıcaklığı görünür |
| 4 | Potansiyometre | Çevirdikçe toprak nemi %0-100 arasında değişir |
| 5 | Su seviye butonu | Basılı tutunca "Su yok" olur, alarm yanar, pompa durur; bırakınca düzelir |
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
| Butonlar ters ya da kararsız çalışıyor | 10k pull-down'lar GND'de mi, butonun öbür ucu +5V'ta mı |
| Alarm LED'i bile yanmıyor | Kristal ve 22 pF'lar, MCLR 5 V mu, LED yönü, doğru hex yüklü mü |
| "Port açık ama veri gelmiyor" | TX/RX çapraz mı, GND ortak mı, doğru COM portu mu |
| Veri geliyor ama "Bozuk veri" | Kristal 4 MHz mi, GND bağlantısı, uzun kablo |
| Veri geliyor, komutlar işlemiyor | RC7 - TXD kablosu, modül 5V seviyesinde mi, mod Manuel mi |
| Sıcaklık hep "Yok" | SDA/SCL yer değişmiş olabilir, 4.7k'lar, LM75 adres uçları, modül beslemesi |
| Sıcaklık anlamsız bir değerde | PIC'e `default` derlemesi mi yüklendi (`simulasyon` LM75 ile çalışmaz) |
| PIC ara sıra yeniden başlıyor | 100 nF'lar, gevşek besleme kablosu |
