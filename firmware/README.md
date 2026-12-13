# PIC kodu

PIC16F877A, 4 MHz kristal, saf Assembly (PIC-AS). MPLAB X projesi: `sera.X`

| Dosya | Görevi |
|---|---|
| `main.asm` | CONFIG bitleri, pin ayarları, ana döngü |
| `kesme.asm` | Reset/kesme vektörleri, context saving, USART alma, Timer1 |
| `usart.asm` | Telemetri gönderme, komutları ayrıştırma ve uygulama |
| `i2c.asm` | LM75 okuma, hata algılama, hattı kurtarma |
| `kontrol.asm` | ADC, PWM, buton/anahtar, otomatik mod, alarm |
| `sera.inc` | Eşikler, bit adları, ortak tanımlar |

## Nasıl çalışır

- Timer1 her 50 ms'de bir kesme üretir. Kesme yalnızca bayrak kaldırır, işi ana döngü yapar.
- 50 ms'de bir: girişler okunur (titreşim ayıklanır), kararlar verilir, çıkışlar yazılır.
- 500 ms'de bir: nem ve sıcaklık ölçülür, telemetri gönderilir.
- PC'den gelen byte'lar kesmede 16 byte'lık halka tampona alınır; gönderme sırasında komut kaçmaz.
- I2C beklemeleri süre sınırlıdır. Ana döngü yine de takılırsa WDT yaklaşık 2,3 sn'de PIC'i yeniden başlatır.

## Derleme

MPLAB X'te **Build**, ya da `derle.bat`. İki yapılandırma var:

| MPLAB X | `derle.bat` çıktısı | Sensör |
|---|---|---|
| `default` | `build/sera.hex` | LM75, **gerçek devre** |
| `simulasyon` | `build/sera_simulasyon.hex` | DS1621, yalnızca PICSimLab (orada LM75 yok) |

## Devre olmadan deneme

Ana klasördeki `simulasyon_baslat.bat` her şeyi açar. Elle yapmak için:

1. PICSimLab'de **File > Load Workspace** ile `simulasyon.pzw` dosyasını açın. Program içinde yüklü gelir.
2. Seri portu sanal çiftin birine ayarlayın (**File > Configure**, ör. COM3).
3. Arayüzü açıp çiftin diğer portuna bağlanın (ör. COM4).

"Spare parts" penceresinde: DS1621 sıcaklık, potansiyometre toprak nemi, anahtar su seviyesi, buton mod;
LED'ler sırayla fan, pompa, alarm. Kodu değiştirdiyseniz yeni `sera_simulasyon.hex`'i **File > Load Hex** ile yükleyin.
PICSimLab gerçek zamandan yavaş çalışabilir, paketler 500 ms'den seyrek gelebilir.
