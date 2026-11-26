"""Ejecutar UNA VEZ desde el editor de Thonny, NO guardar como main.py.
Actualiza solo la red/MQTT; conserva aes_hex y cualquier campo anterior.
Las entradas de input pueden verse en Thonny: no fotografiar contrasenas.
"""
import esp32
import ujson as json


def configurar():
    nvs = esp32.NVS("iot_cred")
    cfg = {}
    try:
        buffer = bytearray(2048)
        n = nvs.get_blob("config", buffer)
        cfg = json.loads(bytes(buffer[:n]))
    except OSError:
        pass
    print("Configuracion por USB. Enter conserva el dato anterior.")
    print("El SSID distingue espacios y mayusculas; no se recorta.")
    for key, label in (("ssid", "SSID Wi-Fi"), ("wifi_pass", "Clave Wi-Fi"),
                       ("broker", "IP o nombre del broker"), ("mqtt_user", "Usuario MQTT"),
                       ("mqtt_pass", "Clave MQTT")):
        current = cfg.get(key, "")
        shown = "guardada" if "pass" in key and current else current
        value = input(label + (" [" + shown + "]" if shown else "") + ": ")
        if value:
            cfg[key] = value
        elif not current:
            raise ValueError("Campo obligatorio: " + key)
    cfg["port"] = 8883
    encoded = json.dumps(cfg).encode()
    if len(encoded) > 2048:
        raise ValueError("Configuracion supera buffer de 2048 bytes")
    nvs.set_blob("config", encoded)
    nvs.set_i32("ready", 1)
    nvs.commit()
    print("[NVS] Actualizada. Se conservaron los otros campos. Pulsa RESET.")


if __name__ == "__main__":
    configurar()
