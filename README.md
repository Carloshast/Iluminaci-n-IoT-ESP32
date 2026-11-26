# Sistema inteligente de iluminación IoT — ESP32

Prototipo académico de iluminación automática basado en ESP32 y MicroPython. Integra detección de presencia y luz ambiental, control AUTO/MANUAL, telemetría y comandos mediante MQTT sobre TLS, y una interfaz web local construida con Node-RED.

> **Alcance del prototipo:** la salida luminosa del prototipo es un LED RGB de baja tensión. No controla directamente una luminaria ni una carga de 127 V. La implementación de una instalación real requeriría componentes certificados, aislamiento y diseño eléctrico apropiado.

## Funciones
- Control automático basado en presencia (PIR) y luz ambiental (salida digital del fotosensor).
- Modo manual y retorno a automático desde el panel.
- LED RGB y buzzer para estado y alertas.
- MQTT con TLS, validación de comandos y estado online/offline.
- Cola local de eventos para reenvío tras recuperar conectividad.
- Panel web de control y visualización con Node-RED.

## Hardware del prototipo
- ESP32 DevKit con MicroPython
- PIR HC-SR501
- Módulo fotosensor con salida DO
- LED RGB de cátodo común y resistencias de 220–330 Ω
- Buzzer activo con driver compatible

## Pinout
| Componente | GPIO ESP32 |
|---|---:|
| PIR OUT | 27 |
| Fotosensor DO | 34 |
| RGB rojo | 25 |
| RGB verde | 26 |
| RGB azul | 33 |
| Buzzer | 32 |

Ver [`docs/guia_tecnica.md`](docs/guia_tecnica.md) para detalles del montaje, lógica y configuración.

## Archivos
- `main.py`: inicialización, sensores, actuadores y conexión de red.
- `control.py`: lógica de automatización y manejo de comandos.
- `mqtt_tls.py`: cliente MQTT con TLS.
- `cola_eventos.py`: almacenamiento y reenvío de eventos.
- `ajustes.py`: parámetros públicos del sistema.
- `diagnostico.py`: herramienta de diagnóstico.
- `configurar_nvs.py`: configuración de credenciales en NVS.
- `node_red_iluminacion.json`: flujo importable de Node-RED.
- `panel.html`: interfaz web.


## Configuración y seguridad
1. Instala MicroPython compatible en el ESP32 y utiliza Thonny para transferir los módulos del firmware.
2. Ajusta los parámetros públicos en `ajustes.py` según el cableado.
3. Configura las credenciales Wi-Fi/MQTT en la NVS con la herramienta de configuración incluida; no guardes contraseñas en el repositorio.
4. Instala y configura Mosquitto con TLS, certificado de CA correcto y ACL para los tópicos del dispositivo.
5. Importa `node_red_iluminacion.json` en Node-RED y configura el broker, certificado y credenciales localmente antes de desplegar.
6. Consulta la guía técnica y las limitaciones de validación antes de usar el prototipo.


## Tópicos MQTT
Prefijo del dispositivo: `lighting/iluminacion-aula-01/`. Los tópicos usados para telemetría, eventos, estado, comandos y respuestas se describen en la guía técnica.


## Validación y limitaciones
El repositorio documenta la arquitectura y el comportamiento esperado. No se deben interpretar los escenarios de prueba como resultados medidos si no se cuenta con registros o evidencia. Consulta [`docs/validacion_y_limitaciones.txt`](docs/validacion_y_limitaciones.txt).

## Equipo
- Loza González Joseph Jared
- Ramírez Yáñez Jose Fernando
- González Garibay Diego
- Calderón Carretero Victor Allan
- Ascencio Tapia Carlos Humberto


## Materia
Internet de las Cosas — Proyecto final académico.

## Seguridad
Antes de publicar, revisa el repositorio para asegurarte de no incluir contraseñas, tokens, archivos de claves privadas, exportaciones con credenciales ni datos de red privados. Los certificados públicos de CA pueden ser necesarios para la conexión TLS, pero nunca subas claves privadas.
