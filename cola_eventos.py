"""Un archivo por evento: evita reescribir la cola completa al reenviar.
Entrega al menos una vez: deduplicar por (boot, seq) en el receptor.
"""
import os
import ujson as json
import _thread


class Cola:
    def __init__(self, directory, max_bytes, max_events):
        self.dir, self.max_bytes, self.max_events = directory, max_bytes, max_events
        self.lock = _thread.allocate_lock()
        self.dropped = 0
        try:
            os.mkdir(directory)
        except OSError:
            os.stat(directory)
        # Recuperar escrituras temporales completas tras un reinicio.
        for name in os.listdir(directory):
            if name.endswith(".tmp"):
                path = directory + "/" + name
                try:
                    with open(path) as f:
                        json.load(f)
                    os.rename(path, path[:-4] + ".json")
                except (OSError, ValueError):
                    try:
                        os.remove(path)
                    except OSError:
                        pass
        names = self.names()
        self.next = max([int(n[:-5]) for n in names] + [0]) + 1
        self.used = sum(os.stat(directory + "/" + n)[6] for n in names)
        self.count = len(names)

    def names(self):
        return sorted(n for n in os.listdir(self.dir) if n.endswith(".json") and n[:-5].isdigit())

    def append(self, event):
        line = json.dumps(event)
        size = len(line.encode())
        with self.lock:
            if self.used + size > self.max_bytes or self.count >= self.max_events:
                self.dropped += 1
                print("[COLA] Llena; evento nuevo descartado:", self.dropped)
                return False
            base = self.dir + "/%010d" % self.next
            with open(base + ".tmp", "w") as f:
                f.write(line)
            os.rename(base + ".tmp", base + ".json")
            self.next += 1
            self.used += size
            self.count += 1
        return True

    def peek(self):
        with self.lock:
            names = self.names()
            if not names:
                return None
            path = self.dir + "/" + names[0]
            with open(path) as f:
                return path, f.read()

    def ack(self, path):
        with self.lock:
            size = os.stat(path)[6]
            os.remove(path)
            self.used -= size
            self.count -= 1
