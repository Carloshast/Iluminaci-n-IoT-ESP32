"""Logica independiente del hardware y de la red."""
class Control:
    def __init__(self, cfg, emit, ticks_diff, now=0):
        self.c, self.emit, self.diff = cfg, emit, ticks_diff
        self.mode = "AUTO"
        self.light = self.motion = self.dark = False
        self.pir_fault = self.ldr_fault = self.muted = False
        self.pir_raw = self.ldr_raw = 0
        self.last = self.start = self.window = now
        self.uptime_ms = self.on_ms = self.changes = 0
        self.last_motion = self.pir_since = None
        self.ldr_candidate = None
        self.ldr_since = now
        self.last_ldr = None
        self.warming = True

    @property
    def fault(self):
        return self.pir_fault or self.ldr_fault

    def set_light(self, value, reason):
        value = bool(value)
        if value != self.light:
            self.light = value
            self.emit("LIGHT_CHANGE", reason + ("_ON" if value else "_OFF"))

    def automatic(self, now):
        if self.mode == "AUTO":
            recent = self.last_motion is not None and self.diff(now, self.last_motion) < self.c.NO_MOTION_HOLD_MS
            dark_ok = self.dark or (self.c.IGNORE_LIGHT_WHILE_ON and self.light)
            self.set_light(not self.warming and not self.fault and (self.motion or recent) and dark_ok, "AUTO")

    def tick(self, pir, ldr, now):
        elapsed = max(0, self.diff(now, self.last))
        self.last = now
        self.uptime_ms += elapsed
        if self.light:
            self.on_ms += elapsed
        self.pir_raw, self.ldr_raw = int(pir), int(ldr)
        self.warming = self.uptime_ms < self.c.PIR_WARMUP_MS
        self.motion = bool(pir) and not self.warming
        if self.motion:
            self.last_motion = now
        if self.motion:
            if self.pir_since is None:
                self.pir_since = now
        else:
            self.pir_since = None
        previous = (self.pir_fault, self.ldr_fault)
        self.pir_fault = self.pir_since is not None and self.diff(now, self.pir_since) >= self.c.PIR_STUCK_MS
        if self.last_ldr is not None and ldr != self.last_ldr:
            self.changes += 1
        self.last_ldr = ldr
        if self.diff(now, self.window) >= self.c.LDR_WINDOW_MS:
            self.ldr_fault = self.changes > self.c.LDR_MAX_CHANGES
            self.changes, self.window = 0, now
        candidate = ldr == self.c.DARK_LEVEL
        if candidate != self.ldr_candidate:
            self.ldr_candidate, self.ldr_since = candidate, now
        if self.diff(now, self.ldr_since) >= self.c.LIGHT_STABLE_MS:
            self.dark = candidate
        if previous != (self.pir_fault, self.ldr_fault):
            self.muted = False
            self.emit("SENSOR_FAULT" if self.fault else "SENSOR_OK",
                      "PIR+LDR" if self.pir_fault and self.ldr_fault else
                      "PIR" if self.pir_fault else "LDR" if self.ldr_fault else "NONE")
        self.automatic(now)

    def command(self, doc, now):
        if not isinstance(doc, dict):
            return {"req_id": "", "ok": False, "error": "invalid_json_object"}
        rid = doc.get("req_id", "")
        error = None
        if not isinstance(rid, str) or len(rid) > 64:
            rid, error = "", "invalid_req_id"
        elif any(k not in ("mode", "state", "ack", "req_id") for k in doc):
            error = "unknown_field"
        elif "mode" in doc and doc["mode"] not in ("AUTO", "MANUAL"):
            error = "invalid_mode"
        elif "state" in doc and doc["state"] not in ("ON", "OFF"):
            error = "invalid_state"
        elif "ack" in doc and type(doc["ack"]) is not bool:
            error = "invalid_ack"
        elif "state" in doc and doc.get("mode", self.mode) != "MANUAL":
            error = "state_requires_manual"
        if not error:
            if "mode" in doc and self.mode != doc["mode"]:
                self.mode = doc["mode"]
                self.emit("MODE_CHANGE", self.mode)
            if doc.get("ack") and self.fault:
                self.muted = True
                self.emit("FAULT_ACK", "MUTED")
            if "state" in doc:
                self.set_light(doc["state"] == "ON", "MANUAL")
            self.automatic(now)
        response = {"req_id": rid, "ok": error is None, "mode": self.mode,
                    "light": "ON" if self.light else "OFF", "fault": self.fault}
        if error:
            response["error"] = error
        return response

    def snapshot(self):
        baseline = self.c.REFERENCE_LAMP_W * self.uptime_ms / 3600000000
        used = self.c.REFERENCE_LAMP_W * self.on_ms / 3600000000
        return {"device": self.c.DEVICE_ID, "mode": self.mode,
                "light": "ON" if self.light else "OFF", "motion": self.motion,
                "dark": self.dark, "fault": self.fault,
                "fault_pir": self.pir_fault, "fault_ldr": self.ldr_fault,
                "pir_raw": self.pir_raw, "ldr_raw": self.ldr_raw,
                "warming_up": self.warming, "buzzer_muted": self.muted,
                "uptime_ms": self.uptime_ms, "light_on_s": round(self.on_ms / 1000, 1),
                "reference_lamp_w": self.c.REFERENCE_LAMP_W,
                "energy_est_kwh": round(used, 6),
                "saved_est_kwh": round(baseline - used, 6),
                "saving_est_pct": round(100 * (1 - self.on_ms / self.uptime_ms), 1) if self.uptime_ms else 0}
