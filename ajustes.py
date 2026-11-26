"""Ajustes publicos: no colocar contrasenas en este archivo."""
DEVICE_ID = "iluminacion-aula-01"
NETWORK_ENABLED = True  # False: prueba de sensores, sin Wi-Fi ni MQTT.
CA_FILE = "/ca.crt"
NVS_NAMESPACE = "iot_cred"  # Reutiliza la configuracion de la practica 4.

# Mismo cableado que la guia nueva (NO el de la practica del potenciometro).
PIN_PIR = 27
PIN_LDR_DO = 34
PIN_R = 25
PIN_G = 26
PIN_B = 33
PIN_BUZZER = 32
BUZZER_ENABLED = True  # Buzzer ACTIVO con driver, señal compatible 3.3 V.
BUZZER_ACTIVE_LEVEL = 1
RGB_COMMON_ANODE = False
DARK_LEVEL = 0  # Si DO=1 al tapar el sensor, cambiar a 1.

SAMPLE_MS = 250
LIGHT_STABLE_MS = 1000  # Confirmar claridad/oscuridad durante 1 segundo.
NO_MOTION_HOLD_MS = 30000
PIR_WARMUP_MS = 60000  # Estabilizacion inicial del HC-SR501.
PIR_STUCK_MS = 600000  # Indicio de fallo; movimiento real puede activarlo.
LDR_WINDOW_MS = 5000
LDR_MAX_CHANGES = 8
# False cumple: suficiente luz ambiental -> apagar incluso con presencia.
# Ubicar el fotosensor lejos del RGB para que no mida su propia luz.
IGNORE_LIGHT_WHILE_ON = False

TELEMETRY_MS = 5000
RETRY_MS = 10000
IO_TIMEOUT_MS = 5000
MAX_QUEUE_BYTES = 16384
MAX_QUEUE_EVENTS = 100
EVENT_DIR = "/iluminacion_eventos"
# Solo referencia hipotetica de una lampara real; NO potencia medida del RGB.
REFERENCE_LAMP_W = 40.0
