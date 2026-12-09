"""usage: combo.py <profile.json> <outdir> <kitchenWindow 0|1> <utilityWindow 0|1>: a year run with the kitchen / utility room
outer window present or not; every 10 min the rooms' physics -> samples.jsonl (kitchen humidity: max over the 10 min)"""
import sys, json, os
sys.path.insert(0, "/home/claude/smarthomesimulator")
from smarthome_sim import house
from smarthome_sim.agent import AgentRunner
prof, out, kw, uw = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3] == "1", sys.argv[4] == "1"
os.makedirs(out, exist_ok=True)
NO = [r for r, keep in (("kitchen", kw), ("utility_room", uw)) if not keep]
for v in house.ROOM_PROFILES.values():
    for r in NO:
        v["rooms"][r].update(window=None, windowSize="none", glassM2=None)
orig_init = house.House.__init__
def init(self, *a, **k):
    orig_init(self, *a, **k)
    for r in NO:
        d = self.by_room[r].pop("window_contact", None)
        if d is not None:
            self.devices.pop(d.id, None)
house.House.__init__ = init
R = AgentRunner(prof, out, log=lambda *x: None)
H = R.sim.house; env = H.env
f = open(os.path.join(out, "samples.jsonl"), "w")
orig = env.step
kmax = [0.0]
def st(k, a):
    d = H.devices.get(k); return d.state.get(a) if d else None
def step(ms, dt):
    orig(ms, dt)
    kmax[0] = max(kmax[0], env.rooms["kitchen"]["humidity"])
    if (ms // 60000) % 10: return
    o = house.outdoor_at(ms)
    rooms = {r: dict(t=round(v["temperature"], 2), h=round(v["humidity"], 1), cool=st(f"{r}.heating_cooling_unit", "thermostatMode.thermostatMode"),
                     heat=st(f"{r}.floor_heating", "thermostatOperatingState.thermostatOperatingState"), win=st(f"{r}.window_contact", "contactSensor.contact"))
             for r, v in env.rooms.items()}
    f.write(json.dumps(dict(ms=ms, ot=o["temperature"], oh=o["humidity"], kmax=round(kmax[0], 1), stove=st("kitchen.stove", "switch.switch"), r=rooms)) + "\n")
    kmax[0] = 0.0
env.step = step
R.run()
f.close()
