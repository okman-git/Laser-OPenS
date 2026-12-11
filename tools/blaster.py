"""Laser Ops blaster test tool (phase 1).

Usage:
  python tools/blaster.py scan [seconds] [--all]   list nearby devices (Laser Ops ones marked)
  python tools/blaster.py connect [ADDRESS]        connect (no address = first Laser Ops blaster found)
      [--run "attr,battery,fw" --listen 20]        scripted: send commands, listen, disconnect
  python tools/blaster.py game ADDR1 ADDR2 ... [--secs 120 --lives 3 --play 60]
                                                   joint test game: players 1..n, alternating teams
      [--drop B2 --drop-at 20 --drop-for 30 --regather 120]   deliberate disconnect test; auto-reconnect

Once connected, type `help` for commands. Everything is logged to logs/.
"""
import asyncio, datetime, os, sys

from bleak import BleakClient, BleakScanner

SERVICE = "073e1435-85d1-455c-97cd-0b8262f20eac"
NOTIFY = "073e1382-85d1-455c-97cd-0b8262f20eac"
WRITE = "073e1383-85d1-455c-97cd-0b8262f20eac"

PERMANENT = {0x36: "SetRawBlasterAttributes", 0x46: "SetBlasterType",
             0x56: "ClearBlasterAttribute", 0x57: "SaveBlasterAttribute"}
TEAMS = {0: "team 1", 1: "team 2", 2: "free-for-all"}
TYPES = {0: "AlphaPoint (pistol)", 1: "DeltaBurst (rifle)", 2: "sidearm", 3: "sniper", 4: "uzi"}
RELOAD_MS = [0, 250, 500, 750, 1000, 1500, 2000, 2500, 3000, 4000, 5000]
FIRE_MS = [1000, 500, 333, 250, 200]

LOGDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "logs")
os.makedirs(LOGDIR, exist_ok=True)
LOGFILE = os.path.join(LOGDIR, datetime.datetime.now().strftime("session_%Y%m%d_%H%M%S") + f"_{os.getpid()}.txt")


def log(msg):
    line = f"{datetime.datetime.now():%H:%M:%S.%f}"[:-3] + "  " + msg
    print(line, flush=True)
    with open(LOGFILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def be16(b, i):
    return (b[i] << 8) | b[i + 1] if len(b) > i + 1 else None


def pick(table, i):
    return table[i] if i is not None and 0 <= i < len(table) else f"?({i})"


state = {"team": None, "id": None}


def decode(d: bytes, state=state) -> str:
    """Turn one notification into plain words."""
    if not d:
        return "empty message"
    c, n = d[0], len(d)
    g = lambda i: d[i] if n > i else None
    if c == 0x30:
        team, pid, dmg, hp = g(1), g(2), g(3), g(4)
        heal = state["team"] is not None and state["team"] != 2 and team == state["team"]
        verb = "HEALED by" if heal else "HIT by"
        return f"{verb} player {pid} ({TEAMS.get(team, f'team {team}')}), {'amount' if heal else 'damage'} {dmg}, HP now {hp}"
    if c == 0x31: return f"ammo changed: {g(1)}"
    if c == 0x32: return f"shot fired (byte1={g(1)}), ammo left {g(2)}"
    if c == 0x33:
        state["team"] = g(1)
        return f"team is {TEAMS.get(g(1), g(1))}"
    if c == 0x34: return f"blaster type: {TYPES.get(g(1), g(1))}"
    if c == 0x35:
        if n < 13:
            return f"attributes (short, {n} bytes)"
        return ("attributes: sound pack {}, max ammo {}, damage {}, reload {} ms, fire interval {} ms, "
                "type {}, max HP {}, level {}, name ids {}/{}, byte11 {}, disabled cooldown {}").format(
            d[1], d[2], d[3], pick(RELOAD_MS, d[4]), pick(FIRE_MS, d[5]), TYPES.get(d[6], d[6]),
            d[7], d[8], d[9], d[10], d[11], d[12])
    if c == 0x38: return f"HP: {g(1)}"
    if c == 0x3A: return f"ammo: {g(1)}"
    if c == 0x3E: return "ELIMINATED (disabled)"
    if c == 0x3F: return "RESPAWNED (reactivated, HP and ammo full)"
    if c == 0x40: return f"game update: deaths {g(1)}, ammo {g(2)}, HP {g(3)}"
    if c == 0x47: return f"game status: shots fired {be16(d, 1)}"
    if c == 0x48:
        state["id"] = g(1)
        return f"player id: {g(1)}"
    if c == 0x49: return "trigger pulled"
    if c == 0x4B: return f"firmware version: {d[1:].hex(' ')}"
    if c == 0x4D: return f"damage modifier: {g(1)}, {g(2)}"
    if c == 0x51: return f"battery raw: {be16(d, 1)} (AlphaPoint ~550-829, DeltaBurst ~566-843)"
    if c == 0x52: return "reloaded"
    if c == 0x54: return f"stats on player {g(4)}: hits received {be16(d, 1)}, eliminated by them {g(3)} times"
    if c == 0x20: return f"MAC/id: {d[1:].hex(':')}"
    return f"UNKNOWN code 0x{c:02X}"


def u16(v):
    v = int(v)
    return [(v >> 8) & 0xFF, v & 0xFF]


def build(cmd, args):
    """Return (bytes, description) for a typed command, or raise ValueError."""
    a = [int(x, 0) for x in args]
    simple = {"mac": 0x20, "team?": 0x33, "type?": 0x34, "attr": 0x35, "hp?": 0x38, "ammo?": 0x3A,
              "update": 0x40, "end": 0x42, "status": 0x47, "id?": 0x48, "fw": 0x4B, "battery": 0x51,
              "dmgmod?": 0x55, "basestation": 0x58, "powershot": 0x37, "healon": 0x53, "healoff": 0x5C}
    if cmd in simple:
        return bytes([simple[cmd]]), cmd
    if cmd == "team": return bytes([0x3D, a[0]]), f"set team {TEAMS.get(a[0], a[0])}"
    if cmd == "id": return bytes([0x44, a[0]]), f"set player id {a[0]}"
    if cmd == "pt": return bytes([0x49, a[0], a[1]]), f"set player {a[0]} team {TEAMS.get(a[1], a[1])}"
    if cmd == "hp": return bytes([0x39, a[0]]), f"set HP {a[0]}"
    if cmd == "ammo": return bytes([0x3B, a[0]]), f"set ammo {a[0]}"
    if cmd == "stats": return bytes([0x54, a[0]]), f"request stats on player {a[0]}"
    if cmd == "volume": return bytes([0x5B, a[0]]), f"set volume {a[0]}"
    if cmd == "start":
        delay = a[0] if a else 0
        return bytes([0x41] + u16(delay * 1000)), f"start game, delay {delay} s"
    if cmd == "setup":
        secs = a[0] if len(a) > 0 else 300
        lives = a[1] if len(a) > 1 else 255
        cd_max = a[2] if len(a) > 2 else 10
        delay = a[3] if len(a) > 3 else 0
        b = [0x4A, 0, cd_max, lives] + u16(secs) + u16(0) + [0, 0] + u16(delay * 1000)
        return bytes(b), f"game setup: {secs} s, lives {lives}, cooldown max {cd_max}, pre-delay {delay} s"
    if cmd == "raw":
        return bytes(a), "raw"
    raise ValueError("unknown command")


HELP = """Commands (numbers can be decimal or 0x..):
  attr            request attributes        battery   battery level
  team? id? type? hp? ammo? fw mac status update dmgmod?   other requests
  team N          set team (0 = team 1, 1 = team 2, 2 = FFA)
  id N            set player id             pt ID TEAM   set player and team
  setup [secs] [lives] [cooldownMax] [delay]   game setup 0x4A (default 300 s, 255 lives, 10, 0)
  start [delay]   start game (delay in s)   end        end game
  stats N         stats on player N         hp N / ammo N / volume N
  basestation     engage base station mode  powershot / healon / healoff
  raw AA BB ...   send raw bytes (permanent-write codes ask for confirmation)
  quit"""


async def scan(seconds=8, show_all=False):
    log(f"Scanning {seconds} s ...")
    found = await BleakScanner.discover(timeout=seconds, return_adv=True)
    hits = []
    for addr, (dev, adv) in sorted(found.items(), key=lambda kv: -kv[1][1].rssi):
        ours = SERVICE in [u.lower() for u in adv.service_uuids]
        if ours:
            hits.append(addr)
        if ours or show_all or adv.local_name:
            mfr = " ".join(f"{k:04X}:{v.hex()}" for k, v in adv.manufacturer_data.items())
            log(f"{'** LASER OPS ** ' if ours else '                '}{addr}  rssi {adv.rssi:4d}  "
                f"name {adv.local_name!r}  services {adv.service_uuids}  mfr {mfr}")
    if not hits:
        log("No device advertising the Laser Ops service. Try `scan 15 --all` and compare with the blaster off.")
    return hits


async def session(address, script=None, listen=10):
    if not address:
        hits = await scan()
        if not hits:
            return
        address = hits[0]
    log(f"Connecting to {address} ...")
    done = asyncio.Event()

    def on_disconnect(_):
        log("!! DISCONNECTED")
        done.set()

    def on_notify(_, data: bytearray):
        d = bytes(data)
        log(f"<- {d.hex(' '):<20} {decode(d)}")

    async with BleakClient(address, disconnected_callback=on_disconnect, timeout=20) as client:
        log("Connected. Services:")
        for s in client.services:
            log(f"   service {s.uuid}")
            for ch in s.characteristics:
                log(f"      char {ch.uuid}  {','.join(ch.properties)}")
        wch = client.services.get_characteristic(WRITE)
        with_response = wch is not None and "write" in wch.properties
        await client.start_notify(NOTIFY, on_notify)
        loop = asyncio.get_running_loop()
        if script is not None:
            log(f"Subscribed. Scripted run: {script}, then listen {listen} s.")
            for line in [s.strip() for s in script.split(",") if s.strip()]:
                parts = line.split()
                if parts[0].lower() == "wait":
                    log(f"   waiting {parts[1]} s")
                    await asyncio.sleep(float(parts[1]))
                    continue
                data, desc = build(parts[0].lower(), parts[1:])
                if data and data[0] in PERMANENT:
                    log(f"refused in scripted mode: {line}")
                    continue
                log(f"-> {data.hex(' '):<20} {desc}")
                await client.write_gatt_char(WRITE, data, response=with_response)
                await asyncio.sleep(0.7)
            try:
                await asyncio.wait_for(done.wait(), listen)
            except asyncio.TimeoutError:
                pass
        else:
            log("Subscribed to notifications. Type `help`.")
        while script is None and not done.is_set():
            line = (await loop.run_in_executor(None, sys.stdin.readline)).strip()
            if not line:
                continue
            parts = line.split()
            cmd, args = parts[0].lower(), parts[1:]
            if cmd in ("quit", "exit", "q"):
                break
            if cmd == "help":
                print(HELP)
                continue
            try:
                data, desc = build(cmd, args)
            except (ValueError, IndexError):
                print("?? bad command or arguments; type help")
                continue
            if data and data[0] in PERMANENT:
                ok = (await loop.run_in_executor(
                    None, input, f"0x{data[0]:02X} {PERMANENT[data[0]]} WRITES PERMANENTLY. Type YES: ")).strip()
                if ok != "YES":
                    print("cancelled")
                    continue
            if done.is_set():
                break
            log(f"-> {data.hex(' '):<20} {desc}")
            await client.write_gatt_char(WRITE, data, response=with_response)
        if client.is_connected:
            await client.stop_notify(NOTIFY)
    log(f"Session log: {os.path.abspath(LOGFILE)}")


async def game(addresses, secs=120, lives=3, play=60, drop=None, drop_at=20, drop_for=30, regather=120):
    """Put several blasters in one game: player i+1, alternating teams.
    Reconnects automatically when a blaster drops. drop = 'B2' disconnects that
    blaster on purpose at drop_at s for drop_for s."""
    loop = asyncio.get_running_loop()
    running = True
    bl = [{"tag": f"B{i + 1}", "addr": a, "pid": i + 1, "team": i % 2, "up": False, "hold": False,
           "c": None, "resp": False, "st": {"team": i % 2, "id": i + 1}} for i, a in enumerate(addresses)]

    async def send(b, cmd, args):
        data, desc = build(cmd, [str(a) for a in args])
        if not b["up"]:
            log(f"{b['tag']} (offline, skipped) {desc}")
            return
        log(f"{b['tag']} -> {data.hex(' '):<20} {desc}")
        try:
            await b["c"].write_gatt_char(WRITE, data, response=b["resp"])
        except Exception as e:
            log(f"{b['tag']} write failed: {e}")

    def on_disc(b):
        if not b["up"]:
            return
        b["up"] = False
        log(f"{b['tag']} !! DISCONNECTED")
        if running and not b["hold"]:
            loop.call_soon_threadsafe(lambda: asyncio.ensure_future(reconnect(b)))

    async def connect_one(b):
        def on_notify(_, data):
            d = bytes(data)
            log(f"{b['tag']} <- {d.hex(' '):<20} {decode(d, b['st'])}")
        c = BleakClient(b["addr"], disconnected_callback=lambda _: on_disc(b), timeout=20)
        await c.connect()
        wch = c.services.get_characteristic(WRITE)
        b["resp"] = wch is not None and "write" in wch.properties
        await c.start_notify(NOTIFY, on_notify)
        b["c"], b["up"] = c, True

    async def reconnect(b):
        while running and not b["up"] and not b["hold"]:
            try:
                log(f"{b['tag']} reconnecting ...")
                await connect_one(b)
                log(f"{b['tag']} RECONNECTED")
                await send(b, "update", [])
                await asyncio.sleep(0.3)
                await send(b, "status", [])
            except Exception as e:
                log(f"{b['tag']} reconnect failed ({type(e).__name__}), retrying")
                await asyncio.sleep(2)

    async def all_(cmd, *args):
        for b in bl:
            await send(b, cmd, args)
        await asyncio.sleep(0.5)

    for b in bl:
        log(f"{b['tag']} connecting to {b['addr']} ...")
        await connect_one(b)
        log(f"{b['tag']} connected: player {b['pid']}, {TEAMS[b['team']]}")
    for b in bl:
        await send(b, "pt", [b["pid"], b["team"]])
    await all_("setup", secs, lives, 10, 0)
    await all_("start", 0)
    t0 = loop.time()
    log(f"=== GAME RUNNING ({play} s of play) ===")
    if drop:
        b = next(x for x in bl if x["tag"] == drop)
        await asyncio.sleep(drop_at)
        log(f"=== DROP TEST: disconnecting {drop} on purpose for {drop_for} s ===")
        b["hold"] = True
        await b["c"].disconnect()
        b["up"] = False
        await asyncio.sleep(drop_for)
        b["hold"] = False
        log(f"=== DROP TEST over, reconnecting {drop} ===")
        await reconnect(b)
    await asyncio.sleep(max(0, play - (loop.time() - t0)))
    log(f"=== PLAY OVER: waiting up to {regather} s for all blasters to be connected ===")
    t1 = loop.time()
    while not all(b["up"] for b in bl) and loop.time() - t1 < regather:
        await asyncio.sleep(1)
    await all_("update")
    await all_("status")
    await all_("end")
    log("=== GAME ENDED ===")
    await asyncio.sleep(3)
    for b in bl:
        for o in bl:
            if o is not b:
                await send(b, "stats", [o["pid"]])
                await asyncio.sleep(0.3)
    await asyncio.sleep(3)
    running = False
    for b in bl:
        if b["up"]:
            await b["c"].disconnect()
    log(f"Session log: {os.path.abspath(LOGFILE)}")


def main():
    argv = sys.argv[1:]
    if argv and argv[0] == "game":
        def opt(name, default):
            return int(argv[argv.index(name) + 1]) if name in argv else default
        addrs = [x for i, x in enumerate(argv[1:], 1) if ":" in x]
        drop = argv[argv.index("--drop") + 1] if "--drop" in argv else None
        asyncio.run(game(addrs, opt("--secs", 120), opt("--lives", 3), opt("--play", 60), drop,
                         opt("--drop-at", 20), opt("--drop-for", 30), opt("--regather", 120)))
        return
    if not argv or argv[0] not in ("scan", "connect"):
        print(__doc__)
        return
    if argv[0] == "scan":
        nums = [int(x) for x in argv[1:] if x.isdigit()]
        asyncio.run(scan(nums[0] if nums else 8, "--all" in argv))
    else:
        def opt(name, default=None):
            return argv[argv.index(name) + 1] if name in argv else default
        pos = [x for i, x in enumerate(argv[1:], 1)
               if not x.startswith("--") and argv[i - 1] not in ("--run", "--listen")]
        asyncio.run(session(pos[0] if pos else None, opt("--run"), int(opt("--listen", 10))))


if __name__ == "__main__":
    main()
