"""ESP32 + MicroPython. Guardar junto a ajustes/control/mqtt_tls/cola_eventos.
Sensores y salidas en hilo principal; Wi-Fi/NTP/TLS solo en hilo de red.
"""
import time
import gc
import os
import machine
import ubinascii
import ujson as json
import _thread
from machine import Pin
import ajustes as C
from control import Control
from cola_eventos import Cola


def configuracion_nvs():
    import esp32
    nvs = esp32.NVS(C.NVS_NAMESPACE)
    if nvs.get_i32("ready") != 1:
        raise ValueError("NVS sin aprovisionar; ejecutar configurar_nvs.py")
    buffer = bytearray(2048)
    n = nvs.get_blob("config", buffer)
    cfg = json.loads(bytes(buffer[:n]))
    for key in ("ssid", "wifi_pass", "broker", "mqtt_user", "mqtt_pass"):
        if not isinstance(cfg.get(key), str) or not cfg[key]:
            raise ValueError("Falta campo NVS: " + key)
    if int(cfg.get("port", 8883)) != 8883:
        raise ValueError("Este proyecto requiere MQTTS en puerto 8883")
    return cfg


def ejecutar():
    pir, ldr = Pin(C.PIN_PIR, Pin.IN), Pin(C.PIN_LDR_DO, Pin.IN)
    off = int(C.RGB_COMMON_ANODE)
    rgb = [Pin(pin, Pin.OUT, value=off) for pin in (C.PIN_R, C.PIN_G, C.PIN_B)]
    buzzer = Pin(C.PIN_BUZZER, Pin.OUT, value=1 - C.BUZZER_ACTIVE_LEVEL) if C.BUZZER_ENABLED else None
    state_lock, message_lock = _thread.allocate_lock(), _thread.allocate_lock()
    running = [True]
    net_finished = [not C.NETWORK_ENABLED]
    commands, responses = [], []
    network_state = {"online": False}
    boot = ubinascii.hexlify(os.urandom(8)).decode()
    seq = [0]
    queue = None
    try:
        queue = Cola(C.EVENT_DIR, C.MAX_QUEUE_BYTES, C.MAX_QUEUE_EVENTS)
    except Exception as exc:
        print("[COLA] No disponible; control local activo, sin persistencia:", repr(exc))

    def emit(kind, detail):
        seq[0] += 1
        event = {"boot": boot, "seq": seq[0], "device": C.DEVICE_ID,
                 "type": kind, "detail": detail, "uptime_ms": time.ticks_diff(time.ticks_ms(), started)}
        print("[EVENTO]", kind, detail)
        if queue:
            try:
                queue.append(event)
            except Exception as exc:
                print("[COLA] Error de escritura:", repr(exc))

    started = time.ticks_ms()
    control = Control(C, emit, time.ticks_diff, started)
    emit("BOOT", "START")

    def snapshot():
        with state_lock:
            doc = control.snapshot()
        doc["heap"] = gc.mem_free()
        doc["events_pending"] = queue.count if queue else 0
        doc["events_dropped"] = queue.dropped if queue else 0
        doc["event_storage_ok"] = queue is not None
        doc["boot"] = boot
        return doc

    def net_worker():
        mqtt = wlan = None
        status_topic = ("lighting/" + C.DEVICE_ID + "/status").encode()
        base = "lighting/" + C.DEVICE_ID
        clock_synced = False
        try:
            import network
            import ntptime
            from mqtt_tls import MQTT

            def incoming(topic, payload, retained):
                if topic != (base + "/cmd").encode():
                    return
                # Ordenes viejas retained no deben volver a encender la luz.
                if retained:
                    print("[CMD] Se ignora comando retained. Publicar sin -r.")
                    return
                try:
                    if len(payload) > 512:
                        raise ValueError("Comando supera 512 bytes")
                    doc = json.loads(payload)
                except (ValueError, UnicodeError):
                    doc = None
                with message_lock:
                    if len(commands) < 16:
                        commands.append(doc)
                    elif len(responses) < 32:
                        responses.append({"req_id": doc.get("req_id", "") if isinstance(doc, dict) else "",
                                          "ok": False, "error": "busy"})

            def wait_retry():
                begin = time.ticks_ms()
                while running[0] and time.ticks_diff(time.ticks_ms(), begin) < C.RETRY_MS:
                    time.sleep_ms(100)

            while running[0]:
                try:
                    cfg = configuracion_nvs()
                    if wlan is None:
                        wlan = network.WLAN(network.STA_IF)
                        wlan.active(True)
                    if not wlan.isconnected():
                        print("[WIFI] Conectando a", repr(cfg["ssid"]))
                        try:
                            wlan.disconnect()
                        except OSError:
                            pass
                        wlan.connect(cfg["ssid"], cfg["wifi_pass"])
                        begin = time.ticks_ms()
                        while running[0] and not wlan.isconnected():
                            if time.ticks_diff(time.ticks_ms(), begin) > 25000:
                                raise OSError("Wi-Fi no conectado en 25 s")
                            time.sleep_ms(100)
                    if not running[0]:
                        break
                    print("[WIFI] IP del ESP32:", wlan.ifconfig()[0])
                    if not clock_synced:
                        for host in ("pool.ntp.org", "time.google.com", "time.nist.gov"):
                            try:
                                ntptime.host = host
                                ntptime.settime()
                                clock_synced = True
                                print("[NTP] UTC:", time.gmtime()[:6])
                                break
                            except OSError as exc:
                                print("[NTP]", host, repr(exc))
                        if not clock_synced:
                            raise OSError("Sin hora NTP: TLS no se inicia")
                    gc.collect()
                    mqtt = MQTT(C.IO_TIMEOUT_MS)
                    mqtt.callback = incoming
                    client_id = C.DEVICE_ID + "-" + ubinascii.hexlify(machine.unique_id()).decode()
                    print("[TLS] Verificacion obligatoria: CA, identidad y vigencia.")
                    mqtt.connect(cfg, client_id, status_topic, C.CA_FILE)
                    mqtt.subscribe(base + "/cmd")
                    mqtt.publish(status_topic, b"online", retain=True)
                    network_state["online"] = True
                    print("[MQTTS] Conectado. Base:", base)
                    mqtt.publish(base + "/telemetry", json.dumps(snapshot()))
                    last_tele = last_ping = last_flush = time.ticks_ms()
                    while running[0] and wlan.isconnected():
                        mqtt.packet()
                        now = time.ticks_ms()
                        if time.ticks_diff(now, mqtt.last_rx) > 45000:
                            raise OSError("Broker sin respuesta durante 45 s")
                        if time.ticks_diff(now, last_ping) >= 10000:
                            mqtt.ping()
                            last_ping = now
                        # No conservar mensajes sin confirmacion al desconectar.
                        with message_lock:
                            response = responses.pop(0) if responses else None
                        if response is not None:
                            mqtt.publish(base + "/resp", json.dumps(response))
                            mqtt.publish(base + "/telemetry", json.dumps(snapshot()))
                        if queue and time.ticks_diff(now, last_flush) >= 1000:
                            event = queue.peek()
                            if event:
                                mqtt.publish(base + "/event", event[1])
                                queue.ack(event[0])
                            last_flush = now
                        if time.ticks_diff(now, last_tele) >= C.TELEMETRY_MS:
                            mqtt.publish(base + "/telemetry", json.dumps(snapshot()))
                            last_tele = now
                        time.sleep_ms(20)
                    if running[0]:
                        raise OSError("Wi-Fi desconectado")
                    mqtt.publish(status_topic, b"offline", retain=True)
                    mqtt.disconnect()
                    mqtt = None
                except Exception as exc:
                    print("[RED]", repr(exc), "| Control local continua.")
                    if mqtt:
                        mqtt.close()  # Cierre abrupto: el broker publica LWT.
                        mqtt = None
                    network_state["online"] = False
                    gc.collect()
                    wait_retry()
        except Exception as exc:
            print("[RED] Hilo finalizado:", repr(exc), "| Control local sigue activo.")
        finally:
            if mqtt:
                mqtt.close()
            network_state["online"] = False
            net_finished[0] = True

    print("[INICIO] MicroPython | RGB 25/26/33; PIR 27; LDR DO 34; buzzer 32.")
    print("[PIR] Estabilizacion:", C.PIR_WARMUP_MS // 1000, "s. AUTO inicialmente apagado.")
    if C.NETWORK_ENABLED:
        try:
            _thread.stack_size(16384)
            _thread.start_new_thread(net_worker, ())
        except Exception as exc:
            net_finished[0] = True
            print("[RED] No se pudo iniciar:", repr(exc))
    else:
        print("[LOCAL] Red deshabilitada en ajustes.py")
    last_sample = time.ticks_add(started, -C.SAMPLE_MS)
    last_print, warming_prev = started, True
    try:
        while True:
            now = time.ticks_ms()
            with message_lock:
                command = commands.pop(0) if commands else "__none__"
            if command != "__none__":
                with state_lock:
                    response = control.command(command, now)
                with message_lock:
                    if len(responses) < 32:
                        responses.append(response)
                print("[CMD]", response)
            if time.ticks_diff(now, last_sample) >= C.SAMPLE_MS:
                last_sample = now
                with state_lock:
                    control.tick(pir.value(), ldr.value(), now)
                if warming_prev and not control.warming:
                    print("[PIR] Estabilizacion completada.")
                warming_prev = control.warming
            red_alarm = control.fault and (time.ticks_diff(now, started) // 500) % 2 == 0
            values = (1, 0, 0) if red_alarm else ((1, 1, 1) if control.light else (0, 0, 0))
            for pin, value in zip(rgb, values):
                pin.value(1 - value if C.RGB_COMMON_ANODE else value)
            if buzzer:
                beep = control.fault and not control.muted and time.ticks_diff(now, started) % 1000 < 200
                buzzer.value(C.BUZZER_ACTIVE_LEVEL if beep else 1 - C.BUZZER_ACTIVE_LEVEL)
            if time.ticks_diff(now, last_print) >= C.TELEMETRY_MS:
                last_print = now
                print("[ESTADO]", json.dumps(snapshot()))
            time.sleep_ms(10)
    except KeyboardInterrupt:
        print("[FIN] Deteniendo; espera el cierre de la red.")
    finally:
        running[0] = False
        for pin in rgb:
            pin.value(off)
        if buzzer:
            buzzer.value(1 - C.BUZZER_ACTIVE_LEVEL)
        begin = time.ticks_ms()
        while not net_finished[0] and time.ticks_diff(time.ticks_ms(), begin) < 7000:
            time.sleep_ms(100)
        if not net_finished[0]:
            print("[FIN] Pulsa RESET antes de volver a ejecutar; red cerrandose.")


if __name__ == "__main__":
    ejecutar()
