import time

class RulesEngine:
    def __init__(self):
        self.active = {}

    def update(self, tid, person, phone):
        now = time.time()
        if tid not in self.active:
            self.active[tid] = {
                "person": person,
                "enter": now,
                "last": now,
                "phone": None
            }
            return {"event":"entered","person":person}

        self.active[tid]["last"] = now
        if phone and not self.active[tid]["phone"]:
            self.active[tid]["phone"] = now
            return {"event":"phone_start","person":person}

        if not phone:
            self.active[tid]["phone"] = None
        return None

    def cleanup(self):
        now = time.time()
        out=[]
        for t in list(self.active.keys()):
            if now - self.active[t]["last"] > 8:
                out.append({
                    "event":"exited",
                    "person":self.active[t]["person"],
                    "duration":now-self.active[t]["enter"]
                })
                del self.active[t]
        return out
