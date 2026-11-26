"""Ejecutar desde Thonny, con main detenido. Ctrl+C para terminar."""
import time
from machine import Pin
import ajustes as C

pir, ldr = Pin(C.PIN_PIR, Pin.IN), Pin(C.PIN_LDR_DO, Pin.IN)
print("PIR27 y LDR DO34. Tapa/destapa fotosensor y observa ldr_raw.")
print("DARK_LEVEL actual:", C.DARK_LEVEL, "| Esperar estabilizacion PIR.")
try:
    while True:
        print("pir_raw=", pir.value(), "ldr_raw=", ldr.value(),
              "oscuro=", ldr.value() == C.DARK_LEVEL)
        time.sleep_ms(500)
except KeyboardInterrupt:
    print("Diagnostico finalizado.")
