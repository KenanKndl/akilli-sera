; Akıllı Sera - reset ve kesme vektörleri
;   USART alma: gelen byte halka tampona yazılır, ana döngü sonra işler.
;   Timer1    : 50 ms'de bir B_TIK, 500 ms'de bir B_GONDER bayrağını kaldırır.

    PROCESSOR 16F877A
    #include <xc.inc>
    #include "sera.inc"

    PSECT udata_shr
w_yedek:        DS 1
status_yedek:   DS 1
pclath_yedek:   DS 1
fsr_yedek:      DS 1
rx_gelen:       DS 1

    PSECT vektorler, class=CODE, delta=2, abs
    ORG     0x0000
    PAGESEL basla
    goto    basla

    ORG     0x0004
    ; Context saving: kesme, ana programın yarım kalan işini bozmamalı.
    ; STATUS swapf ile alınır, çünkü movf Z bitini değiştirir.
    movwf   w_yedek
    swapf   STATUS, W
    clrf    STATUS                  ; Bank 0
    movwf   status_yedek
    movf    PCLATH, W
    movwf   pclath_yedek
    clrf    PCLATH
    movf    FSR, W
    movwf   fsr_yedek

; --- USART alma ---
    btfss   RCIF
    goto    timer1
    btfsc   FERR                    ; bozuk byte: oku ve at
    goto    rx_at
    movf    RCREG, W
    movwf   rx_gelen
    movf    rx_yaz, W
    addlw   rx_tampon
    movwf   FSR
    movf    rx_gelen, W
    movwf   INDF
    incf    rx_yaz, W
    andlw   RX_MASKE
    xorwf   rx_oku, W
    btfsc   ZERO_BIT                ; tampon dolu: bu byte sayılmaz
    goto    rx_tasma
    incf    rx_yaz, W
    andlw   RX_MASKE
    movwf   rx_yaz
    goto    rx_tasma
rx_at:
    movf    RCREG, W
rx_tasma:
    btfss   OERR                    ; taşma olursa alıcı durur, yeniden açılmalı
    goto    timer1
    bcf     CREN
    bsf     CREN

; --- Timer1 ---
timer1:
    btfss   TMR1IF
    goto    kesme_cikis
    bcf     TMR1IF
    bcf     TMR1ON
    movlw   low(TMR1_BASLANGIC)
    movwf   TMR1L
    movlw   high(TMR1_BASLANGIC)
    movwf   TMR1H
    bsf     TMR1ON
    bsf     bayraklar, B_TIK
    decfsz  tik_sayaci, F
    goto    kesme_cikis
    movlw   TELEMETRI_TIK
    movwf   tik_sayaci
    bsf     bayraklar, B_GONDER

kesme_cikis:
    movf    fsr_yedek, W
    movwf   FSR
    movf    pclath_yedek, W
    movwf   PCLATH
    swapf   status_yedek, W
    movwf   STATUS
    swapf   w_yedek, F
    swapf   w_yedek, W
    retfie

    END
