"""Cliente MQTT 3.1.1 minimo para este proyecto. TLS obligatorio.

QoS 0/1, suscripcion, PING y LWT. E/S no bloqueante con plazo por
operacion; nunca llama settimeout() sobre SSLSocket. Sin paquetes externos.
"""
import socket
import ssl
import time
import struct
import gc


class MQTT:
    def __init__(self, timeout_ms=5000):
        self.timeout = timeout_ms
        self.raw = self.sock = None
        self.pid = 0
        self.callback = None
        self.last_rx = time.ticks_ms()

    def close(self):
        for stream in (self.sock, self.raw):
            if stream is not None:
                try:
                    stream.close()
                except OSError:
                    pass
        self.sock = self.raw = None
        gc.collect()

    def deadline(self):
        return time.ticks_add(time.ticks_ms(), self.timeout)

    def pause(self, deadline):
        if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
            raise OSError("Tiempo agotado MQTT/TLS")
        time.sleep_ms(10)

    def io(self, operation, value):
        try:
            return operation(value)
        except OSError as exc:
            if exc.args and exc.args[0] in (11, 35, 115, -26880, -26752):
                return None  # EAGAIN / WANT_READ / WANT_WRITE
            raise

    def read(self, size, deadline):
        out = bytearray()
        while len(out) < size:
            part = self.io(self.sock.read, size - len(out))
            if part is None:
                self.pause(deadline)
            elif part == b"":
                raise OSError("Broker cerro la conexion")
            else:
                out.extend(part)
        return out

    def write(self, data, deadline):
        view, offset = memoryview(data), 0
        while offset < len(view):
            n = self.io(self.sock.write, view[offset:])
            if n is None or n == 0:
                self.pause(deadline)
            else:
                offset += n

    @staticmethod
    def string(value):
        if isinstance(value, str):
            value = value.encode()
        return struct.pack("!H", len(value)) + value

    def send(self, op, body, deadline=None):
        size, header = len(body), bytearray((op,))
        while True:
            digit, size = size % 128, size // 128
            header.append(digit | (128 if size else 0))
            if not size:
                break
        deadline = self.deadline() if deadline is None else deadline
        self.write(header, deadline)
        self.write(body, deadline)

    def next_id(self):
        self.pid = self.pid % 65535 + 1
        return self.pid

    def packet(self, deadline=None):
        first = self.io(self.sock.read, 1)
        if first is None:
            return None
        if first == b"":
            raise OSError("Broker desconectado")
        deadline = self.deadline() if deadline is None else deadline
        size = 0
        for shift in (0, 7, 14, 21):
            b = self.read(1, deadline)[0]
            size |= (b & 127) << shift
            if not b & 128:
                break
        else:
            raise ValueError("Longitud MQTT invalida")
        if size > 4096:
            raise ValueError("Paquete MQTT supera 4096 bytes")
        body = self.read(size, deadline)
        self.last_rx = time.ticks_ms()
        op = first[0]
        if op >> 4 == 3:
            if len(body) < 2:
                raise ValueError("PUBLISH invalido")
            n = (body[0] << 8) | body[1]
            pos, qos = 2 + n, (op >> 1) & 3
            if pos > len(body) or qos > 1 or (qos and pos + 2 > len(body)):
                raise ValueError("PUBLISH no soportado")
            mid = body[pos:pos + 2] if qos else None
            if self.callback:
                self.callback(bytes(body[2:2 + n]), bytes(body[pos + (2 if qos else 0):]), bool(op & 1))
            if qos:
                self.send(0x40, mid, deadline)
        elif op >> 4 == 14:
            raise OSError("DISCONNECT recibido")
        return op >> 4, body

    def wait(self, kind, mid=None, deadline=None):
        deadline = self.deadline() if deadline is None else deadline
        while True:
            packet = self.packet(deadline)
            if packet and packet[0] == kind:
                body = packet[1]
                if mid is None or (len(body) >= 2 and (body[0] << 8 | body[1]) == mid):
                    return body
            self.pause(deadline)

    def connect(self, cfg, client_id, status_topic, ca_file):
        gc.collect()
        self.raw = socket.socket()
        self.raw.settimeout(self.timeout / 1000)  # Solo socket TCP, antes de TLS.
        addr = socket.getaddrinfo(cfg["broker"], int(cfg.get("port", 8883)), socket.AF_INET, socket.SOCK_STREAM)[0][-1]
        self.raw.connect(addr)
        self.raw.setblocking(False)
        with open(ca_file, "rb") as f:
            ca = f.read()
        self.sock = ssl.wrap_socket(self.raw, cert_reqs=ssl.CERT_REQUIRED,
                                   cadata=ca, server_hostname=cfg["broker"],
                                   do_handshake=False)
        del ca
        # CONNECT: clean session, usuario+clave y Last Will retained QoS 1.
        body = self.string(b"MQTT") + bytes((4, 0xEE, 0, 30))
        body += self.string(client_id) + self.string(status_topic) + self.string(b"offline")
        body += self.string(cfg["mqtt_user"]) + self.string(cfg["mqtt_pass"])
        deadline = self.deadline()
        self.send(0x10, body, deadline)
        reply = self.wait(2, deadline=deadline)
        if len(reply) != 2 or reply[1] != 0:
            raise OSError("MQTT CONNACK rechazado: " + str(list(reply)))

    def subscribe(self, topic):
        mid, deadline = self.next_id(), self.deadline()
        self.send(0x82, struct.pack("!H", mid) + self.string(topic) + b"\x01", deadline)
        reply = self.wait(9, mid, deadline)
        if len(reply) != 3 or reply[2] not in (0, 1):
            raise OSError("Suscripcion rechazada: revisar ACL")

    def publish(self, topic, payload, retain=False):
        if isinstance(payload, str):
            payload = payload.encode()
        mid, deadline = self.next_id(), self.deadline()
        self.send(0x32 | int(retain), self.string(topic) + struct.pack("!H", mid) + payload, deadline)
        self.wait(4, mid, deadline)  # Quitar eventos de flash solo tras PUBACK.

    def ping(self):
        self.send(0xC0, b"")

    def disconnect(self):
        try:
            self.send(0xE0, b"")
        finally:
            self.close()
