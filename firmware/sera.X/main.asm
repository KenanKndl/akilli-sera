; Akıllı Sera - başlangıç ayarları ve ana döngü
;
; Pinler (ayrıntı: docs/devre.md):
;   RA0/AN0  toprak nemi potansiyometresi    RC6/RC7  USART TX/RX, 9600 baud
;   RB0      su seviye butonu (+5V'a, 10k pull-down; basılı = depo boş)
;   RB1      mod butonu (+5V'a, 10k pull-down; basılı = 1)
;   RB2      pompa LED'i (yeşil)             RB3      alarm LED'i (kırmızı)
;   RC2      fan LED'i (PWM, mavi)           RC3/RC4  LM75A SCL/SDA
; RB3 aynı zamanda PGM bacağıdır; LVP = OFF olduğu için normal çıkış olarak çalışır.

    PROCESSOR 16F877A
    #include <xc.inc>
    #include "sera.inc"

    CONFIG FOSC = XT, WDTE = ON, PWRTE = ON, BOREN = ON
    CONFIG LVP = OFF, CPD = OFF, WRT = OFF, CP = OFF

; Ortak RAM (0x70-0x7F): her bank'tan erişilir, bu yüzden kesmeyle paylaşılanlar burada.
    PSECT udata_shr
bayraklar:      DS 1
tik_sayaci:     DS 1
rx_yaz:         DS 1                ; kesmenin yazacağı sıra
rx_oku:         DS 1                ; ana döngünün okuyacağı sıra

    PSECT udata_bank0
rx_tampon:      DS RX_BOYUT
sicaklik:       DS 1                ; °C, işaretli
nem:            DS 1                ; ADC'nin üst 8 biti
fan:            DS 1                ; PWM, 0-255
durum:          DS 1                ; D_... bitleri
giris:          DS 1                ; titreşimi ayıklanmış girişler, G_... bitleri
giris_ham:      DS 1                ; bir önceki ham okuma

    PSECT code, class=CODE, delta=2
basla:
    BANKSEL PORTB
    clrf    PORTB
    clrf    PORTC
    clrf    PORTD

    BANKSEL TRISA
    movlw   0x0E                    ; ADC sola yaslı, yalnızca AN0 analog
    movwf   ADCON1
    movlw   0b10001111              ; PORTB iç pull-up KAPALI (dışarıda 10k pull-down var), WDT 1:128 (~2,3 sn)
    movwf   OPTION_REG
    movlw   0xFF
    movwf   TRISA
    movwf   TRISD                   ; PORTD kullanılmıyor, giriş kalsın
    movlw   0b11110011              ; RB2 ve RB3 çıkış (LED), RB0 ve RB1 giriş (buton)
    movwf   TRISB
    movlw   0b11111011              ; RC2 çıkış; I2C ve USART pinleri 1 kalmalı
    movwf   TRISC
    BANKSEL PORTB

    clrf    sicaklik
    clrf    nem
    clrf    fan
    clrf    durum
    bsf     durum, D_OTOMATIK
    ; Mod butonu basılı sayılarak başlanır: açılışta basılı kalmışsa mod değişmez.
    movlw   1 << G_MOD
    movwf   giris
    movwf   giris_ham
    clrf    bayraklar
    movlw   TELEMETRI_TIK
    movwf   tik_sayaci

    call    usart_kur
    call    adc_pwm_kur
    call    i2c_kur

    movlw   low(TMR1_BASLANGIC)
    movwf   TMR1L
    movlw   high(TMR1_BASLANGIC)
    movwf   TMR1H
    bcf     TMR1IF
    movlw   0b00000001              ; iç saat, 1:1, Timer1 açık
    movwf   T1CON
    BANKSEL PIE1
    bsf     TMR1IE
    bsf     RCIE
    BANKSEL PORTB
    bsf     PEIE
    bsf     GIE

; Ana döngü hiçbir yerde uzun süre beklemez. Takılırsa WDT PIC'i yeniden başlatır.
ana_dongu:
    clrwdt
    call    komut_isle
    btfss   bayraklar, B_TIK
    goto    ana_dongu
    bcf     bayraklar, B_TIK

    ; 50 ms'de bir
    call    komut_zaman_asimi
    call    girisleri_oku
    call    kontrol

    btfss   bayraklar, B_GONDER
    goto    ana_dongu
    bcf     bayraklar, B_GONDER

    ; 500 ms'de bir
    call    nem_oku
    call    sicaklik_oku
    bsf     bayraklar, B_OLCULDU
    call    kontrol
    call    telemetri_gonder
    goto    ana_dongu

    END     basla
