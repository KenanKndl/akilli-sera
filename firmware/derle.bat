@echo off
rem sera.X projesini derler. MPLAB X acmadan hizli derleme icindir.
rem   build\sera.hex             gercek devre (LM75)
rem   build\sera_simulasyon.hex  PICSimLab (DS1621)
setlocal
cd /d "%~dp0sera.X"
set "AS=C:\Program Files\Microchip\xc8\v3.10\pic-as\bin\pic-as.exe"
set "DFP=%USERPROFILE%\.mchp_packs\Microchip\PIC16Fxxx_DFP\1.9.176\xc8"
set "KAYNAK=main.asm kesme.asm usart.asm i2c.asm kontrol.asm"
if not exist ..\build mkdir ..\build
"%AS%" -mcpu=16F877A "-mdfp=%DFP%" -xassembler-with-cpp -o ..\build\sera.elf %KAYNAK% || goto hata
"%AS%" -mcpu=16F877A "-mdfp=%DFP%" -xassembler-with-cpp -DSENSOR_DS1621 -o ..\build\sera_simulasyon.elf %KAYNAK% || goto hata
echo.
echo Hazir: firmware\build\sera.hex ve firmware\build\sera_simulasyon.hex
pause
exit /b 0
:hata
echo.
echo DERLENEMEDI
pause
exit /b 1
