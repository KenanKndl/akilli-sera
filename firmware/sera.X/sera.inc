; Akıllı Sera - bütün dosyaların ortak tanımları
; DİKKAT: #define satırlarında açıklama // ile yazılmalı. ; ile yazılırsa açıklama sabitin
; parçası olur ve "FAN_KAPAT + 1" gibi ifadelerde + 1 kısmı yok sayılır.
; PIC16F877A, 4 MHz kristal. Paket biçimi: docs/protokol.md, bağlantılar: docs/devre.md

; --- Sensör ---
; Gerçek devrede LM75 kullanılır. PICSimLab'de LM75 olmadığı için simülasyon
; derlemesi SENSOR_DS1621 tanımıyla aynı adresteki DS1621'i okur.
#define SENSOR_YAZ      0x90        // adres 0x48 (A2 = A1 = A0 = GND), yazma
#define SENSOR_OKU      0x91        // aynı adres, okuma
#ifdef SENSOR_DS1621
#define SENSOR_SICAKLIK 0xAA        // DS1621 "sıcaklığı oku" komutu
#define SENSOR_BASLAT   0xEE        // DS1621 "ölçüme başla" komutu
#else
#define SENSOR_SICAKLIK 0x00        // LM75 sıcaklık kayıtçısı
#endif

; --- Otomatik mod eşikleri (açma ve kapama farklı: röle/LED titremesin) ---
#define FAN_AC          28          // °C, bu değer ve üstünde fan çalışır
#define FAN_KAPAT       26          // °C, bu değer ve altında fan durur
#define FAN_HIZI        200         // otomatik modda PWM değeri (0-255)
#define POMPA_AC        90          // nem (0-255), bu değer ve altında sular, ~%35
#define POMPA_KAPAT     155         // nem, bu değer ve üstünde durur, ~%60

; --- Zamanlama ---
; Timer1 4 MHz'te 1 us'de bir artar: 50000 sayım = 50 ms, 10 taşma = 500 ms.
#define TMR1_BASLANGIC  (65536 - 50000)
#define TELEMETRI_TIK   10
#define KOMUT_TIK       4           // yarım kalan komut 150-200 ms sonra atılır

; --- Protokol ---
#define TELEMETRI_BASLANGIC 0xAA
#define KOMUT_BASLANGIC     0x55

; durum bitleri (telemetride olduğu gibi gönderilir)
#define D_SU            0           // depoda su var
#define D_POMPA         1           // pompa açık
#define D_OTOMATIK      2           // otomatik mod
#define D_ALARM         3           // su yok veya sensör hatası
#define D_SENSOR        4           // sıcaklık sensörü okunamıyor

; bayraklar bitleri: kesme 1 yapar, ana döngü 0'a çeker
#define B_TIK           0           // 50 ms doldu
#define B_GONDER        1           // 500 ms doldu
#define B_OLCULDU       2           // ilk ölçüm yapıldı (bir daha 0 olmaz)

; giris bitleri (titreşimi ayıklanmış hâlleri)
#define G_SU            0           // RB0: 1 = depoda su var (buton basılı değil)
#define G_MOD           1           // RB1: 1 = mod butonu basılı
#define GIRIS_MASKE     0b00000011  // G_SU ve G_MOD

; LED bacakları (PORTB)
#define LED_POMPA       2           // RB2, yeşil
#define LED_ALARM       3           // RB3, kırmızı

#define RX_BOYUT        16          // 2'nin kuvveti olmalı
#define RX_MASKE        0x0F        // RX_BOYUT - 1

#define CARRY_BIT       STATUS, 0
#define ZERO_BIT        STATUS, 2

; --- Dosyalar arası paylaşılan adlar ---
    GLOBAL  bayraklar, tik_sayaci, rx_yaz, rx_oku, rx_tampon
    GLOBAL  sicaklik, nem, fan, durum, giris, giris_ham
    GLOBAL  basla
    GLOBAL  usart_kur, telemetri_gonder, komut_isle, komut_zaman_asimi
    GLOBAL  i2c_kur, sicaklik_oku
    GLOBAL  adc_pwm_kur, nem_oku, girisleri_oku, kontrol
