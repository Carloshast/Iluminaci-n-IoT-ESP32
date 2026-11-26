# Sistema de iluminación — ESP32 con MicroPython y Thonny

Adaptación de IluminacionIoT.ino y su guía v2. No cargar el .ino ni borrar
la flash: se conserva el firmware MicroPython que ya tienes, incluido aesgcm.
La lámpara es el RGB. Esta versión no controla un relé ni una carga de 127 V.

## 1. Qué incluye

- AUTO: movimiento + oscuridad encienden la luz; sin movimiento se apaga
  30 s después de la última lectura alta del PIR. Si el PIR mantiene su salida
  alta, su retardo físico se suma al tiempo del programa.
- Ambiente iluminado durante 1 s: apaga en AUTO aunque haya movimiento.
  Se corrigió esta diferencia entre la guía y el .ino.
- MANUAL ON/OFF desde Node-RED, y regreso a AUTO.
- Calentamiento inicial del PIR durante 60 s: AUTO no enciende en ese periodo.
- Alarma por indicios de fallo: rojo intermitente + buzzer activo; ACK silencia
  solo el sonido. AUTO apaga ante fallo; MANUAL sigue disponible.
- Wi-Fi/MQTTS en un hilo separado del control local; NTP y CA obligatorios.
- Cola persistente de eventos, LWT online/offline y confirmaciones req_id.
- Estimación energética desde el último arranque y dashboard de Node-RED.

No se necesita instalar umqtt.simple ni otros paquetes: mqtt_tls.py está incluido.
No se aplica AES-GCM adicional a los mensajes: el proyecto recibido usa JSON
protegido en tránsito por TLS. Conservar el módulo aesgcm no implica que esta
aplicación lo utilice ni que NVS esté cifrada.

## 2. Cableado: primero con USB desconectado

Estos son los pines de la guía NUEVA; GPIO son números de señal, no posiciones
físicas del conector. Identifica VCC/GND/OUT por la serigrafía de cada módulo.

| Elemento | Conexión |
|---|---|
| PIR HC-SR501 VCC | VIN/5V de placa alimentada por USB, si el módulo admite 5 V |
| PIR GND / OUT | GND / GPIO27 |
| Fotosensor VCC / GND / DO | 3V3 / GND / GPIO34 |
| RGB rojo | GPIO25 con resistencia propia de 220–330 ohm |
| RGB verde | GPIO26 con resistencia propia de 220–330 ohm |
| RGB azul | GPIO33 con resistencia propia de 220–330 ohm |
| Común RGB cátodo común | GND |
| Buzzer activo con driver S / VCC / GND | GPIO32 / alimentación compatible del módulo / GND |

Cambios respecto a tu práctica anterior: mover el azul de GPIO27 a GPIO33,
retirar el potenciómetro de GPIO34 y conectar allí DO del fotosensor.
El botón GPIO18 no se utiliza; puede quedar desconectado. El PIR ocupa GPIO27.
No conectar dos salidas a GPIO34. No conectar una entrada GPIO a 5 V.

Esta versión requiere un fotosensor con salida DIGITAL DO. Un LDR suelto
con divisor resistivo o un módulo solo AO necesita otro tratamiento (ADC);
no produce las lecturas previstas con este código. GPIO34 no tiene pull-up
interno: DO debe estar correctamente conectado y entregar niveles definidos.
Si DO es colector abierto sin pull-up en el módulo, añadir pull-up a 3V3
según su circuito. No usar pull-up a 5 V.

Si el RGB es ánodo común, conectar común a 3V3 y poner
RGB_COMMON_ANODE=True en ajustes.py. Un buzzer pasivo necesita PWM; este
código es para activo. Si aún no tienes buzzer pon BUZZER_ENABLED=False:
la luz funcionará, pero faltará la señal auditiva de la actividad.
Un buzzer suelto que consuma más corriente que la admisible del GPIO requiere
driver/transistor; no conectarlo como si fuera un módulo de señal.

## 3. Respaldo y archivos para Thonny

1. Conectar ESP32 por USB. En Thonny seleccionar MicroPython (ESP32), COM3
   o el puerto detectado, y detener el programa con Ctrl+C.
2. Descargar a la PC una copia de tu main.py anterior. No dejar el programa
   anterior ejecutándose desde boot.py: revisar boot.py y conservar solo la
   inicialización que corresponda. No borrar archivos ni NVS a ciegas.
3. Abrir Ver → Archivos. Subir a la RAÍZ de la ESP32 estos seis archivos:
   main.py, ajustes.py, control.py, mqtt_tls.py, cola_eventos.py y diagnostico.py.
   main.py no funciona por sí solo: requiere los cuatro módulos de apoyo.
4. Conservar /ca.crt de tu broker. No subir ca.key ni servidor.key a la ESP32.
   El certificado auténtico depende de tu instalación y no viene en el ZIP.
5. configurar_nvs.py es una herramienta opcional de mantenimiento. Se puede
   ejecutar desde el editor por USB; no se llama automáticamente al arrancar.
6. node_red_iluminacion.json, panel.html y este LEEME se quedan en la PC.

## 4. Primera prueba local, antes de MQTT

1. Poner NETWORK_ENABLED=False en ajustes.py y subirlo.
2. Ejecutar diagnostico.py desde el editor, con main detenido.
   Tapar y destapar el sensor, y ajustar su potenciómetro de umbral.
   Si ldr_raw es 0 al taparlo, DARK_LEVEL=0; si es 1, DARK_LEVEL=1.
3. Detener diagnóstico con Ctrl+C, guardar ajustes y pulsar RESET de la placa.
4. Esperar 60 s de estabilización del PIR. Debe aparecer:

   [PIR] Estabilizacion completada.

5. En AUTO, tapar fotosensor y mover la mano ante el PIR: el RGB se vuelve
   blanco. Destapar con iluminación suficiente: debe apagar en ~1–1.25 s.
6. Tapar de nuevo, provocar movimiento y salir del campo del PIR. Cuando
   pir_raw vuelva a 0, esperar 30 s; el RGB debe apagarse.

No apuntar el fotosensor al RGB: medir la propia lámpara puede producir un
ciclo de encendido/apagado. Colocarlo orientado a la luz ambiente. Hay una
opción IGNORE_LIGHT_WHILE_ON=True para replicar el .ino original, pero con
ella NO se demuestra apagado por nueva luz ambiental mientras está encendido.

## 5. Reutilizar Wi-Fi, NVS y certificados de la práctica 4

NETWORK_ENABLED=True activa el hilo de red. Se leen namespace iot_cred,
ready=1 y el blob JSON config, usando los campos anteriores ssid, wifi_pass,
broker, port, mqtt_user y mqtt_pass. No se borra aes_hex ni otro namespace.

Si la red y el broker siguen iguales: no volver a aprovisionar.
Si cambió Wi-Fi o la IP: detener main; ejecutar configurar_nvs.py desde Thonny
y contestar. Enter conserva el valor anterior; el SSID conserva sus espacios
exactos. Las entradas pueden verse en consola: no mostrar ni capturar claves.
Al finalizar, pulsar RESET. No ejecutar simultáneamente dos main.

Con tu iPhone: activar Compartir Internet y Maximizar compatibilidad; conectar
PC y ESP32 al mismo hotspot. Verificar nombre exacto (ya tuviste un espacio
final en el SSID). Consultar ipconfig en PowerShell y tomar la IPv4 del
adaptador Wi-Fi de la PC: esa es la dirección del broker, no la IP de la ESP32
ni la puerta de enlace del iPhone. No asumir que siempre será 172.20.10.2.

Si cambia la IP de la PC, actualizar broker en NVS y Node-RED. El certificado
del SERVIDOR debe tener esa IP en subjectAltName (o usar un nombre DNS que
resuelva y coincida con su SAN). Si se mantiene la misma CA, no hace falta
cambiar ca.crt en ESP32. Reemitir el certificado de servidor con esa CA y
reiniciar Mosquitto cuando la identidad anterior ya no coincida. No desactivar
TLS para resolver un IP address mismatch.

## 6. Iniciar tu Mosquitto de Windows

En una terminal PowerShell, con la configuración TLS anterior:

```powershell
$carpetaPractica = Join-Path $env:USERPROFILE 'IoT_Practica4'
$mosquittoDir = 'C:\Program Files\mosquitto'
Set-Location $carpetaPractica
& "$mosquittoDir\mosquitto.exe" -c "$carpetaPractica\mosquitto-tls.conf" --test-config
& "$mosquittoDir\mosquitto.exe" -c "$carpetaPractica\mosquitto-tls.conf" -v
```

Si el broker ya está funcionando en 8883, no iniciar una segunda copia.
Mantener esa terminal abierta. Desde otra terminal:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 8883
```

El firewall de Windows debe permitir TCP8883 entrante para el proceso/broker
en la red del hotspot. Mantener las reglas de la práctica si ya funcionan.

IMPORTANTE: los tópicos ahora son lighting/iluminacion-aula-01/#.
Si tu ACL anterior permite solo iot/equipo1/#, no alcanza. Localizar acl_file:

```powershell
Select-String -Path "$env:USERPROFILE\IoT_Practica4\mosquitto-tls.conf" -Pattern 'acl_file'
```

En el archivo indicado, agregar permisos dentro del bloque user equipo1
(adaptar si usas otro usuario; preservar las reglas anteriores):

```text
user equipo1
topic readwrite lighting/iluminacion-aula-01/#
```

No pegar una segunda sección user del mismo usuario sin revisar el archivo:
editar su bloque existente. Reiniciar tu instancia para recargarlo. Para la
demo se reutiliza ese usuario en ESP32 y Node-RED; para separar roles, usar
usuarios diferentes y permitir publicar /cmd solo al controlador autorizado.
Sin separación de credenciales/ACL, esa autorización sigue abierta.

## 7. Arranque MQTTS de ESP32

Subir ajustes con NETWORK_ENABLED=True y pulsar RESET. Esperado:

```text
[INICIO] MicroPython | RGB 25/26/33; PIR 27; LDR DO 34; buzzer 32.
[WIFI] IP del ESP32: ...
[NTP] UTC: (...)
[TLS] Verificacion obligatoria: CA, identidad y vigencia.
[MQTTS] Conectado. Base: lighting/iluminacion-aula-01
```

Sensores y salidas siguen funcionando si NVS, NTP, Wi-Fi o MQTT fallan.
La red reintenta; la consola muestra el motivo. TLS usa CERT_REQUIRED y
server_hostname. La hora NTP se obtiene después de conectar; no se inventa
ni se sustituye la fecha para hacer pasar certificados.

## 8. Node-RED: importar el panel completo

La guía pide Node-RED: se incluye un flujo para ello. Usa nodos estándar y
una página HTML propia; no requiere Dashboard 1 ni Dashboard 2. No es el
receptor_pot de la práctica anterior: aquí los tópicos y el payload cambiaron.

Si no tienes Node.js, instalar su versión LTS desde https://nodejs.org/.
En PowerShell normal (npm.cmd evita problemas con la política de scripts):

```powershell
node --version
npm.cmd --version
npm.cmd install -g node-red
node-red.cmd
```

Abrir http://localhost:1880 → menú → Import → seleccionar
node_red_iluminacion.json → importar. Antes de Deploy:

1. Abrir el nodo MQTT “Estado, sensores, respuestas y eventos”.
2. Editar el broker “EDITAR: broker MQTTS”: poner IP/nombre real y 8883.
3. En Security ingresar usuario/contraseña MQTT, sin compartirlos.
4. En TLS editar “CA obligatoria - cargar ca.crt”, cargar el CA auténtico
   de la PC y dejar activa la comprobación del certificado del servidor.
   Usar IP/nombre cubierto por el certificado. No dejar el host de ejemplo.
5. Deploy. Comprobar que MQTT muestre conectado.
6. Abrir http://localhost:1880/iluminacion para el panel.

No abrir panel.html con doble clic: sus rutas API las sirve Node-RED.
El panel muestra estado, lecturas DO, alarma, eventos y botones. El POST
HTTP devuelve “encolado”, y el panel espera una respuesta real en /resp
durante 10 s. Si no llega, indica Sin confirmación. Una consulta cada 1 s
actualiza el panel. Más de 20 s sin telemetría se señala como dato no reciente.

El flujo mantiene en RAM los últimos 50 eventos y 100 respuestas; elimina
duplicados entre los últimos 500 identificadores boot+seq. Reiniciar Node-RED
borra ese historial si no configuraste contexto persistente. No es una base
de datos ni un histórico permanente. Si cambias DEVICE_ID, cambiar también
los dos tópicos del flujo (entrada MQTT y función de comandos).

El panel es para uso local en localhost. Proteger el editor con adminAuth y
las rutas del panel con httpNodeAuth antes de permitir acceso a otros equipos;
no exponer el editor ni el panel de control sin autenticación a Internet.

## 9. Demostración ordenada

| Prueba | Acción y resultado esperado |
|---|---|
| Oscuridad y presencia | AUTO, tapar fotosensor + movimiento: RGB blanco |
| Claridad y presencia | Iluminar fotosensor: apaga tras confirmación de 1 s |
| Inactividad | DO oscuro; dejar PIR en 0 durante 30 s: apaga |
| Manual | Botones Manual encender/apagar; comprobar respuesta req_id |
| Volver a sensores | Botón Modo automático |
| Fallo PIR | Para demo, PIR_STUCK_MS=60000; mantener HIGH tras calentamiento: rojo+buzzer |
| ACK | Silenciar alarma: se calla; banner y rojo permanecen |
| Recuperación sensor | Volver PIR a LOW; se elimina alarma y se rehabilita AUTO |
| Broker caído | Detener Mosquitto; mover/tapar: control local sigue activo |
| Reenvío | Generar eventos sin broker; arrancarlo: llegan eventos con boot+seq |
| Reinicio offline | Con eventos pendientes reiniciar ESP32; se reenvían al reconectar |
| Certificado erróneo | Copia temporal de CA incorrecta en ESP32: no conecta; AUTO local funciona |
| Restaurar CA | Volver a copiar ca.crt auténtico y RESET: conecta |
| LWT | Con MQTT conectado, desconectar USB: Node-RED recibe offline tras detección del broker |

El umbral PIR alto indica un POSIBLE fallo: también puede ocurrir por movimiento
continuo normal o por su ajuste físico. No se identifica con certeza un sensor
roto. El DO estático no permite detectar desconexión con certeza. No demostrar
fallo del LDR simplemente quitando un cable y asumir que siempre sonará.
Restaurar PIR_STUCK_MS=600000 después de las pruebas; documentar esta limitación.

## 10. Límites y reporte

- Cola: máximo 16 KiB de contenido JSON y 100 eventos; cuenta adicional de
  archivos/directorio y sobrecarga del sistema de archivos. Al llenarse, se
  descartan NUEVOS eventos y events_dropped lo indica (contador desde arranque).
- Un archivo por evento: se confirma QoS1 y luego se elimina. Si se corta
  energía después del PUBACK y antes de borrar, puede reenviarse duplicado;
  por eso se deduplica con boot+seq. No afirmar exactly once. Un corte durante
  una escritura de flash aún puede perder el evento en curso; probar hardware.
- No se guardan todas las muestras de telemetría: solo cambios importantes.
  La cola no cifra sus archivos; NVS tampoco implica cifrado por sí misma.
- Contraseñas fuera del código principal, TLS y reloj validado; faltan para
  producción OTA firmado, endurecimiento físico y protección contra DoS.
- Ahorro: referencia siempre encendida durante el mismo intervalo desde boot.
  kWh estimados = potencia de referencia W × segundos encendida / 3600000.
  Configurar REFERENCE_LAMP_W según la lámpara que se quiera modelar.
  No incluir el consumo de ESP32 ni llamar a esta cifra consumo medido.
- Botones de al menos 48 px, foco visible, textos además de color y aviso de
  fallo textual. Las razones de contraste se incluyen en VALIDACION.txt;
  comprobar tamaños finales/capturas en el navegador para la entrega WCAG.
- Falta medir costo real, corriente y autonomía, y tomar evidencias de
  funcionamiento/latencia en el montaje. Este ZIP no reemplaza esas mediciones.

## 11. Solución rápida de problemas

| Síntoma | Revisar |
|---|---|
| No enciende al arrancar | Esperar 60 s; revisar PIR=1 y DO de oscuridad; resistencias y común RGB |
| Ambiente al revés | Ajustar DARK_LEVEL y potenciómetro del módulo |
| Apaga/enciende cíclicamente | Alejar fotosensor de la luz del RGB |
| NVS incompleta | Ejecutar configurar_nvs.py; no formatear ESP32 |
| SSID no encontrado | Escanear Wi-Fi, compatibilidad 2.4 GHz, espacios exactos del nombre |
| Connection refused | Mosquitto detenido o IP/puerto incorrectos |
| Not authorised / no mensajes | Usuario, clave, ACL y tópicos nuevos lighting/... |
| TLS certificado inválido | CA, SAN/IP, vigencia y reloj; mantener validación activa |
| OSError(12) | Falta memoria: cerrar scripts extras, RESET físico; no ejecutar dos aplicaciones |
| Wi-Fi Internal State Error | RESET físico, credenciales/2.4 GHz y ejecutar solo este main |
| offline tarda en aparecer | LWT depende del cierre TCP o del keepalive (30 s + tolerancia del broker) |
| Panel no conecta | Node-RED corriendo; host y CA del nodo MQTT configurados; Deploy |

## Fuentes técnicas

- MicroPython, ESP32: https://docs.micropython.org/en/latest/esp32/quickref.html
- MicroPython, TLS: https://docs.micropython.org/en/latest/library/ssl.html
- MicroPython, hilos: https://docs.micropython.org/en/latest/library/_thread.html
- Node-RED en Windows: https://nodered.org/docs/getting-started/windows
- Node-RED, mensajes: https://nodered.org/docs/user-guide/messages

La documentación de _thread lo considera experimental: confirmar estabilidad
con tu firmware y la prueba de caída del broker. La validación en computadora
no sustituye probar el TLS no bloqueante, los sensores y los hilos en ESP32.
