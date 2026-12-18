; Akıllı Sera - ADC, PWM, girişler ve otomatik mod kararları

    PROCESSOR 16F877A
    #include <xc.inc>
    #include "sera.inc"

    PSECT udata_bank0
gecici:         DS 1
yeni_basilan:   DS 1

    PSECT code, class=CODE, delta=2

adc_pwm_kur:
    movlw   0b01000001              ; ADC saati Fosc/8, kanal AN0, ADC açık
    movwf   ADCON0
    BANKSEL PR2
    movlw   255                     ; PWM frekansı 4 MHz / (4 * 256) = 3,9 kHz
    movwf   PR2
    BANKSEL CCPR1L
    clrf    CCPR1L
    movlw   0b00001100              ; CCP1 PWM modu
    movwf   CCP1CON
    movlw   0b00000100              ; Timer2 açık, 1:1
    movwf   T2CON
    return

; AN0'ı okur, üst 8 biti nem'e yazar (yaklaşık 20 us sürer). Kanal hiç değişmediği
; için iki okuma arasındaki süre örnekleme kondansatörünün dolmasına yeter.
nem_oku:
    bsf     GO_nDONE
nem_bekle:
    btfsc   GO_nDONE
    goto    nem_bekle
    movf    ADRESH, W
    movwf   nem
    return

; RB0 ve RB1'i okur. 50 ms arayla iki kez aynı okunan değer kabul edilir,
; böylece buton titreşimi ayıklanır. Mod butonuna her basış modu değiştirir.
; Butonlar +5V'a bağlı, girişlerde 10k pull-down var: basılı = 1.
; Su butonu basılıyken depo boştur; G_SU "su var" anlamına geldiği için o bit ters çevrilir.
girisleri_oku:
    movf    PORTB, W
    xorlw   1 << G_SU               ; RB0 = 0 (basılı değil) -> G_SU = 1 (su var)
    andlw   GIRIS_MASKE
    movwf   gecici
    xorwf   giris_ham, W
    btfss   ZERO_BIT
    goto    giris_degisiyor
    movf    gecici, W
    xorwf   giris, W                ; W = değişen girişler
    andwf   gecici, W               ; yalnızca yeni basılanlar
    movwf   yeni_basilan
    movf    gecici, W
    movwf   giris
    movlw   1 << D_OTOMATIK
    btfsc   yeni_basilan, G_MOD
    xorwf   durum, F
giris_degisiyor:
    movf    gecici, W
    movwf   giris_ham
    return

; Girişlere ve ölçümlere göre fanı, pompayı ve alarmı belirleyip çıkışlara yazar.
kontrol:
    bcf     durum, D_SU
    btfsc   giris, G_SU
    bsf     durum, D_SU

    btfss   durum, D_OTOMATIK
    goto    cikislar
    btfss   bayraklar, B_OLCULDU    ; ölçüm yokken karar verme: nem 0 sanılıp pompa açılırdı
    goto    cikislar

; Otomatik mod: fan
    btfsc   durum, D_SENSOR         ; sıcaklık bilinmiyorsa güvenli taraf: fan çalışsın
    goto    fan_ac
    btfsc   sicaklik, 7             ; sıfırın altı
    goto    fan_kapat
    movlw   FAN_AC
    subwf   sicaklik, W
    btfsc   CARRY_BIT               ; C = 1: sicaklik >= FAN_AC
    goto    fan_ac
    movlw   FAN_KAPAT + 1
    subwf   sicaklik, W
    btfsc   CARRY_BIT               ; iki eşik arası: olduğu gibi kalsın
    goto    otomatik_pompa
fan_kapat:
    clrf    fan
    goto    otomatik_pompa
fan_ac:
    movlw   FAN_HIZI
    movwf   fan

; Otomatik mod: pompa
otomatik_pompa:
    movlw   POMPA_AC + 1
    subwf   nem, W
    btfss   CARRY_BIT               ; C = 0: nem <= POMPA_AC
    bsf     durum, D_POMPA
    movlw   POMPA_KAPAT
    subwf   nem, W
    btfsc   CARRY_BIT               ; C = 1: nem >= POMPA_KAPAT
    bcf     durum, D_POMPA

cikislar:
    btfss   durum, D_SU             ; su yoksa pompa hiçbir modda çalışmaz
    bcf     durum, D_POMPA

    bcf     durum, D_ALARM
    btfss   durum, D_SU
    bsf     durum, D_ALARM
    btfsc   durum, D_SENSOR
    bsf     durum, D_ALARM

    movf    fan, W
    movwf   CCPR1L

    ; LED'ler tek seferde yazılır; ayrı ayrı bsf/bcf kısa yanıp sönmeye yol açabilir.
    ; PORTB'nin giriş bitlerine (RB0, RB1) yazılan değerin etkisi yoktur.
    clrf    gecici
    btfsc   durum, D_POMPA
    bsf     gecici, LED_POMPA
    btfsc   durum, D_ALARM
    bsf     gecici, LED_ALARM
    movf    gecici, W
    movwf   PORTB
    return

    END
