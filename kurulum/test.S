; Kurulum denemesi: derleyicinin PIC16F877A icin calistigini dogrular.
    PROCESSOR 16F877A
    #include <xc.inc>
    CONFIG FOSC = XT, WDTE = OFF, PWRTE = ON, BOREN = ON, LVP = OFF, CPD = OFF, WRT = OFF, CP = OFF

    PSECT resetVec, class=CODE, delta=2
resetVec:
    goto    main

    PSECT code, class=CODE, delta=2
main:
    BANKSEL TRISD
    clrf    TRISD
    BANKSEL PORTD
    bsf     PORTD, 0
loop:
    goto    loop

    END resetVec
