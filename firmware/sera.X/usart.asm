; Akıllı Sera - PC haberleşmesi (donanımsal USART, 9600 baud, 8N1)
; Paket biçimi: docs/protokol.md

    PROCESSOR 16F877A
    #include <xc.inc>
    #include "sera.inc"

    PSECT udata_bank0
saglama:        DS 1
k_sira:         DS 1                ; komutun beklenen byte'ı, 0-3
k_komut:        DS 1
k_deger:        DS 1
k_sure:         DS 1                ; son byte'tan beri geçen 50 ms sayısı
k_gelen:        DS 1

    PSECT code, class=CODE, delta=2

usart_kur:
    clrf    rx_yaz
    clrf    rx_oku
    clrf    k_sira
    clrf    k_sure
    BANKSEL SPBRG
    movlw   25                      ; 4 MHz / (16 * (25 + 1)) = 9615 baud, hata %0,16
    movwf   SPBRG
    movlw   0b00100100              ; TXEN = 1, BRGH = 1
    movwf   TXSTA
    BANKSEL RCSTA
    movlw   0b10010000              ; SPEN = 1, CREN = 1
    movwf   RCSTA
    return

; --- Gönderme ---

; 6 byte'lık telemetri paketini gönderir.
telemetri_gonder:
    movlw   TELEMETRI_BASLANGIC
    call    byte_gonder
    clrf    saglama                 ; başlangıç byte'ı sağlamaya girmez
    movf    sicaklik, W
    call    veri_gonder
    movf    nem, W
    call    veri_gonder
    movf    fan, W
    call    veri_gonder
    movf    durum, W
    call    veri_gonder
    movf    saglama, W
    goto    byte_gonder

; W'yi sağlamaya ekleyip gönderir.
veri_gonder:
    addwf   saglama, F
; W'yi gönderir. TXIF = 1 ise gönderme tamponu boştur (en çok 1 ms bekler).
byte_gonder:
    btfss   TXIF
    goto    byte_gonder
    movwf   TXREG
    return

; --- Komut alma ---

; Kesmenin tampona yazdığı bütün byte'ları işler.
komut_isle:
    movf    rx_yaz, W
    xorwf   rx_oku, W
    btfsc   ZERO_BIT
    return                          ; tampon boş
    movf    rx_oku, W
    addlw   rx_tampon
    movwf   FSR
    bcf     STATUS, 7               ; IRP = 0: FSR Bank 0/1'i gösterir
    movf    INDF, W
    movwf   k_gelen
    incf    rx_oku, W
    andlw   RX_MASKE
    movwf   rx_oku
    clrf    k_sure
    call    komut_byte
    goto    komut_isle

; k_gelen'i sıradaki alana yerleştirir: başlangıç, komut, değer, sağlama.
komut_byte:
    movf    k_sira, W
    btfsc   ZERO_BIT
    goto    k_baslangic
    xorlw   1
    btfsc   ZERO_BIT
    goto    k_komut_al
    xorlw   1 ^ 2
    btfsc   ZERO_BIT
    goto    k_deger_al

    ; sağlama
    clrf    k_sira
    movf    k_komut, W
    addwf   k_deger, W
    xorwf   k_gelen, W
    btfss   ZERO_BIT
    return                          ; sağlama tutmadı, komutu yok say
    goto    komut_uygula

k_baslangic:
    movf    k_gelen, W
    xorlw   KOMUT_BASLANGIC
    btfsc   ZERO_BIT
    incf    k_sira, F
    return
k_komut_al:
    movf    k_gelen, W
    movwf   k_komut
    incf    k_sira, F
    return
k_deger_al:
    movf    k_gelen, W
    movwf   k_deger
    incf    k_sira, F
    return

; 50 ms'de bir çağrılır. Kablo paketin ortasında koparsa yarım komutu atar;
; yoksa sonraki komut yanlış yerden okunurdu.
komut_zaman_asimi:
    movf    k_sira, W
    btfsc   ZERO_BIT
    return
    incf    k_sure, F
    movlw   KOMUT_TIK
    subwf   k_sure, W
    btfsc   CARRY_BIT
    clrf    k_sira
    return

komut_uygula:
    movf    k_komut, W
    xorlw   'M'
    btfsc   ZERO_BIT
    goto    komut_mod
    btfsc   durum, D_OTOMATIK       ; fan ve pompa komutu yalnızca manuel modda
    return
    movf    k_komut, W
    xorlw   'F'
    btfsc   ZERO_BIT
    goto    komut_fan
    movf    k_komut, W
    xorlw   'P'
    btfsc   ZERO_BIT
    goto    komut_pompa
    return                          ; bilinmeyen komut

komut_mod:
    movf    k_deger, W
    bcf     durum, D_OTOMATIK
    btfss   ZERO_BIT                ; bcf Z'yi değiştirmez, Z hâlâ k_deger'e ait
    bsf     durum, D_OTOMATIK
    return
komut_fan:
    movf    k_deger, W
    movwf   fan
    return
komut_pompa:
    movf    k_deger, W
    bcf     durum, D_POMPA
    btfss   ZERO_BIT
    bsf     durum, D_POMPA
    return

    END
