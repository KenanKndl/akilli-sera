; Akıllı Sera - sıcaklık sensörü (ikincil seri kanal, MSSP ile donanımsal I2C, 100 kHz)
;
; Her bekleme süre sınırlıdır: sensör yoksa veya kablo koparsa program kilitlenmez,
; D_SENSOR biti 1 olur. Sensör geri takılınca kendiliğinden düzelir.

    PROCESSOR 16F877A
    #include <xc.inc>
    #include "sera.inc"

    PSECT udata_shr                 ; Bank 1'deyken de kullanılıyor
i2c_hata:       DS 1                ; bit 0 = 1: bu aktarımda hata oldu
i2c_sayac:      DS 1

    PSECT udata_bank0
i2c_veri:       DS 1

    PSECT code, class=CODE, delta=2

; Hattı kurtarır ve MSSP'yi kurar. PIC bir okumanın ortasında resetlenirse sensör
; SDA'yı 0'da tutabilir; 9 saat darbesi ve STOP onu serbest bırakır.
i2c_kur:
    clrf    SSPCON                  ; MSSP kapalı, pinler elle sürülecek
    clrf    PORTC                   ; SCL/SDA çıkış yapılınca 0 versin
    movlw   9
    movwf   i2c_sayac
    BANKSEL TRISC
    bsf     TRISC, 4                ; SDA serbest
i2c_darbe:
    bcf     TRISC, 3                ; SCL = 0
    call    i2c_yarim
    bsf     TRISC, 3                ; SCL = 1 (pull-up)
    call    i2c_yarim
    decfsz  i2c_sayac, F
    goto    i2c_darbe
    bcf     TRISC, 3                ; STOP: SCL 1 iken SDA 0'dan 1'e
    call    i2c_yarim
    bcf     TRISC, 4
    call    i2c_yarim
    bsf     TRISC, 3
    call    i2c_yarim
    bsf     TRISC, 4
    call    i2c_yarim

    movlw   9                       ; 4 MHz / (4 * (9 + 1)) = 100 kHz
    movwf   SSPADD
    movlw   0b10000000              ; 100 kHz için slew rate kontrolü kapalı
    movwf   SSPSTAT
    clrf    SSPCON2
    BANKSEL SSPCON
    movlw   0b00101000              ; SSPEN = 1, I2C master
    movwf   SSPCON
    bcf     SSPIF
    bcf     BCLIF
    clrf    i2c_hata

#ifdef SENSOR_DS1621
    call    i2c_start
    movlw   SENSOR_YAZ
    call    i2c_yaz
    movlw   SENSOR_BASLAT
    call    i2c_yaz
    call    i2c_stop
#endif
    return

; Yaklaşık 8 us: call + 4 nop + return
i2c_yarim:
    nop
    nop
    nop
    nop
    return

; Sıcaklığı okur. Tek seferlik parazit alarm vermesin diye bir kez daha dener.
sicaklik_oku:
    call    sensor_oku
    btfss   i2c_hata, 0
    goto    sensor_tamam
    call    i2c_kur
    call    sensor_oku
    btfss   i2c_hata, 0
    goto    sensor_tamam
    call    i2c_kur
    bsf     durum, D_SENSOR         ; sicaklik'ta son geçerli değer kalır
    return
sensor_tamam:
    movf    i2c_veri, W
    movwf   sicaklik
    bcf     durum, D_SENSOR
    return

; İlk byte tam derecedir; 0,5 derecelik ikinci byte okunmaz.
sensor_oku:
    clrf    i2c_hata
    call    i2c_start
    movlw   SENSOR_YAZ
    call    i2c_yaz
    movlw   SENSOR_SICAKLIK
    call    i2c_yaz
    call    i2c_restart
    movlw   SENSOR_OKU
    call    i2c_yaz
    call    i2c_oku
    goto    i2c_stop

; --- Temel I2C işlemleri. Önceki adım hata verdiyse hiçbir şey yapmazlar. ---

i2c_start:
    btfsc   i2c_hata, 0
    return
    BANKSEL SSPCON2
    bsf     SEN
    goto    i2c_bekle

i2c_restart:
    btfsc   i2c_hata, 0
    return
    BANKSEL SSPCON2
    bsf     RSEN
    goto    i2c_bekle

i2c_stop:
    btfsc   i2c_hata, 0
    return
    BANKSEL SSPCON2
    bsf     PEN
    goto    i2c_bekle

; W'yi gönderir, karşı tarafın ACK vermesini bekler.
i2c_yaz:
    btfsc   i2c_hata, 0
    return
    movwf   SSPBUF
    call    i2c_bekle
    BANKSEL SSPCON2
    btfsc   ACKSTAT
    bsf     i2c_hata, 0             ; ACK yok: sensör cevap vermedi
    BANKSEL SSPBUF
    return

; Bir byte okuyup i2c_veri'ye yazar, NACK ile okumayı bitirir.
i2c_oku:
    btfsc   i2c_hata, 0
    return
    BANKSEL SSPCON2
    bsf     RCEN
    call    i2c_bekle
    btfsc   i2c_hata, 0
    return
    movf    SSPBUF, W
    movwf   i2c_veri
    BANKSEL SSPCON2
    bsf     ACKDT                   ; NACK: başka byte istemiyoruz
    bsf     ACKEN
    ; i2c_bekle ile devam eder

; MSSP'nin işi bitirmesini bekler, en çok 1,5 ms. Çıkışta Bank 0 seçilidir.
i2c_bekle:
    BANKSEL PIR1
    clrf    i2c_sayac
i2c_bekle_dongu:
    btfsc   SSPIF
    goto    i2c_bitti
    nop
    decfsz  i2c_sayac, F
    goto    i2c_bekle_dongu
    bsf     i2c_hata, 0
    return
i2c_bitti:
    bcf     SSPIF
    return

    END
