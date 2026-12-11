"""Laser Ops sync relay (phase 4): one phone per player, this program keeps them in step.

Run:  python relay.py [--port 47811]
Needs: pip install websockets   (Raspberry Pi OS: sudo apt install python3-websockets)

The relay only passes messages on and keeps each room's state, so a phone that
drops out can rejoin and rebuild the match. Scoring runs in the app.
"""
import asyncio, json, sys, time

import websockets

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 47811
rooms = {}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


class Room:
    def __init__(self, name):
        self.name = name
        self.socks = {}      # client id -> websocket
        self.players = {}    # client id -> profile dict
        self.order = []
        self.host = None
        self.tasks = []
        self.reset()

    def reset(self):
        for t in getattr(self, "tasks", []):
            t.cancel()
        self.tasks = []
        self.phase = "lobby"   # lobby | countdown | live | ending | result
        self.cfg = None
        self.assign = {}
        self.events = []
        self.data = {}
        self.go_at = None

    def roster(self):
        return [dict(self.players[i], id=i, online=i in self.socks) for i in self.order]

    def submitted(self):
        return {k: list(v.keys()) for k, v in self.data.items()}

    def state(self):
        return {"type": "sync", "phase": self.phase, "cfg": self.cfg, "assign": self.assign,
                "events": self.events, "now": time.time(), "go_at": self.go_at,
                "players": self.roster(), "host": self.host, "submitted": self.submitted(),
                "data": self.data if self.phase == "result" else None}

    async def bcast(self, msg):
        txt = json.dumps(msg)
        for ws in list(self.socks.values()):
            try:
                await ws.send(txt)
            except Exception:
                pass

    async def send_roster(self):
        await self.bcast({"type": "roster", "players": self.roster(), "host": self.host,
                          "phase": self.phase, "submitted": self.submitted()})

    async def add_event(self, ev):
        ev["seq"] = len(self.events)
        self.events.append(ev)
        await self.bcast({"type": "ev", "ev": ev})

    async def start(self, cfg):
        ready = [i for i in self.order if self.players[i].get("ready")]
        if not ready:
            return
        self.reset()
        self.cfg = cfg
        self.phase = "countdown"
        teams = cfg["rules"].get("teams")
        self.assign = {i: {"pid": n + 1, "team": self.players[i].get("team", 0) if teams else 2,
                           "name": self.players[i].get("name", "Player"),
                           "maxHP": (self.players[i].get("blaster") or {}).get("maxHP")}
                       for n, i in enumerate(ready)}
        log(f"[{self.name}] start: {len(ready)} players, {cfg['rules'].get('mode')}, {cfg['rules'].get('secs')} s")
        await self.bcast({"type": "countdown", "cfg": cfg, "assign": self.assign})
        await self.send_roster()
        self.tasks = [asyncio.create_task(self.timeline())]

    async def timeline(self):
        rules = self.cfg["rules"]
        await asyncio.sleep(self.cfg.get("cd", 10))
        self.phase = "live"
        self.go_at = time.time()
        await self.add_event({"t": "go"})
        await self.send_roster()
        secs, fr = rules["secs"], rules.get("frenzy") or 0
        if 0 < fr < secs:
            await asyncio.sleep(secs - fr)
            await self.add_event({"t": "frenzy"})
            await asyncio.sleep(fr)
        else:
            await asyncio.sleep(secs)
        await self.end()

    async def end(self):
        if self.phase not in ("countdown", "live"):
            return
        for t in self.tasks:
            if t is not asyncio.current_task():
                t.cancel()
        self.phase = "ending"
        log(f"[{self.name}] end")
        await self.add_event({"t": "end"})
        await self.send_roster()
        await self.check_done()

    async def check_done(self, force=False):
        if self.phase != "ending":
            return
        missing = [i for i in self.assign if "final" not in self.data.get(i, {})]
        if missing and not force:
            return
        self.phase = "result"
        log(f"[{self.name}] result ({len(missing)} missing)")
        await self.bcast({"type": "result", "data": self.data})
        await self.send_roster()


async def handler(ws):
    room, cid = None, None
    try:
        async for raw in ws:
            try:
                m = json.loads(raw)
            except ValueError:
                continue
            t = m.get("type")
            if t == "hello":
                room = rooms.setdefault(str(m.get("room", "game"))[:40], Room(str(m.get("room", "game"))[:40]))
                cid = str(m["id"])[:40]
                old = room.socks.get(cid)
                room.socks[cid] = ws
                if cid not in room.players:
                    room.players[cid] = {"name": str(m.get("name", "Player"))[:20]}
                    room.order.append(cid)
                if room.host not in room.players:
                    room.host = cid
                log(f"[{room.name}] hello {room.players[cid]['name']} ({len(room.socks)} online)")
                await ws.send(json.dumps(room.state()))
                await room.send_roster()
                if old is not None and old is not ws:
                    await old.close()
                continue
            if room is None:
                continue
            if t == "profile":
                for k in ("name", "team", "ready", "blaster"):
                    if k in m:
                        room.players[cid][k] = m[k]
                await room.send_roster()
            elif t == "start" and cid == room.host and room.phase in ("lobby", "result"):
                await room.start(m["cfg"])
            elif t == "ev" and room.phase in ("live", "ending"):
                await room.add_event(m["ev"])
            elif t == "data" and cid in room.assign:
                room.data.setdefault(cid, {})[m["kind"]] = m["value"]
                await room.send_roster()
                await room.check_done()
            elif t == "end":
                await room.end()
            elif t == "skip" and cid == room.host:
                await room.check_done(force=True)
            elif t == "reset" and cid == room.host:
                room.reset()
                await room.bcast(room.state())
    except websockets.ConnectionClosed:
        pass
    finally:
        if room is not None and room.socks.get(cid) is ws:
            del room.socks[cid]
            if room.phase == "lobby":   # in the lobby a closed phone leaves; in a match it can rejoin
                room.players.pop(cid, None)
                room.order = [i for i in room.order if i != cid]
                if room.host == cid:
                    room.host = next(iter(room.socks), None)
            log(f"[{room.name}] bye ({len(room.socks)} online)")
            await room.send_roster()


async def main():
    async with websockets.serve(handler, "0.0.0.0", PORT, ping_interval=10, ping_timeout=20):
        log(f"Laser Ops relay on port {PORT}")
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
