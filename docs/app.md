# Base Station app (phase 2)

Single page: `app/index.html` (Web Bluetooth; Chrome/Edge on Android or Windows).

## Run on the PC
1. `python tools/serve.py`
2. Open http://localhost:8000 in Chrome or Edge (Web Bluetooth only works on
   localhost or https).

## Run on the phone over USB (simplest, no flag)
1. `python tools/serve.py` on the PC, phone plugged in with USB debugging on.
2. `D:\Download\Chrome\platform-tools-latest-windows\platform-tools\adb.exe reverse tcp:8000 tcp:8000`
   (repeat after every re-plug).
3. On the phone, Chrome → http://localhost:8000

## Offline install on the phone (no PC needed afterwards) – chosen 2026-11-18
No online hosting: app/sw.js caches the app for the http://localhost:8000 origin.
- Install: do the USB steps above once, open the page, then Chrome ⋮ →
  "Add to Home screen" / "Install app". Unplug; it opens from the home-screen icon.
- Update: plug in, run serve.py + adb reverse, open the app once (network-first,
  falls back to the cache within 2.5 s when the PC is not there).
- Update without the cable (2026-11-18, USB port is unreliable): phone Developer options →
  Wireless debugging on (PC already paired), then
  `powershell -ExecutionPolicy Bypass -File tools\phone_link.ps1` (finds the phone over
  USB or Wi-Fi via mDNS and links ports 8000 + 47811), open the app once. Wireless
  debugging turns off after a reboot / Wi-Fi change. If an update doesn't show, the
  port link has dropped: run the script again (`adb reverse --list` shows it).
- Bump CACHE in sw.js when the list of files changes.
- Check from the PC: `adb forward tcp:9222 localabstract:chrome_devtools_remote`,
  then Runtime.evaluate on the localhost:8000 page (filter targets to that URL only).
- A downloaded HTML file or a claude.ai artifact can't use Web Bluetooth
  (not a secure context / sandboxed iframe), so those are not options.

## Run on the phone over Wi-Fi (same network as the PC)
1. Start `python tools/serve.py` on the PC; note the "Phone:" address.
   Allow Python through the Windows firewall if asked (private networks).
2. In Chrome on the phone open `chrome://flags`, search
   "Insecure origins treated as secure", enter the Phone address
   (e.g. http://192.168.1.20:8000), set Enabled, Relaunch.
3. Open that address. Turn phone Bluetooth and Location on.
Later: host it on https so it works outdoors without the PC (decision pending).

## How a match runs
- Add blasters (each started with the trigger held). Names and teams are remembered.
- Start: 0x49 [pid, team] → read 0x54 baseline about every other player → 0x4A →
  app countdown → 0x41 00 00 to all.
- Live: scoreboard from 0x30/0x3E/0x3F; auto-reconnect; 0x40 sync after reconnect.
- End (timer or button): 0x42 → wait for out-of-range blasters (or Skip) →
  read 0x54 again, subtract baseline → final score
  (kill +25, hit +1, death −5, team heal +1).
- Demo blasters simulate the protocol, including cumulative 0x54 counters.

## Modes (phase 3, 2026-11-18; defaults from decoded/configs.json)
| Mode | Teams | Lives | Kill | Hit | Death | Heal |
| --- | --- | --- | --- | --- | --- | --- |
| Free-for-all | no | unlimited (255) | +25 | +1 | −5 | – |
| Team battle | Orange/Blue | unlimited | +25 | +1 | −5 | +1 |
| Last Man Standing | no | 5 | +10 | +1 | −5 | – |
| Custom | choose | choose | choose | choose | choose | choose |
- Final Frenzy: last 30 s (custom: any, 0 = off) count double. At frenzy start the app
  snapshots 0x54 from every connected blaster, so offline frenzy hits are doubled
  correctly; for a blaster offline at that moment it uses the live-seen frenzy events.
- Limited lives: the match ends 2.5 s after only one player (or one team) has lives left.
- Respawn countdown = 0x4A byte 2 (custom setting; default 10).
- Live board shows HP, ammo, K, D, lives (if limited), score.
- Results: K, D, hits, heals (teams), accuracy (hits ÷ 0x47 shots), score.
  Honourable mentions: Star of the match (top score), Sharpshooter (best accuracy,
  ≥5 shots), Hardest to take down (fewest deaths), Medic (most heals, team modes).
- Tested with demo blasters (FFA + frenzy, LMS, custom teams): final = live exactly.
  Real blasters 2026-11-18: Final Frenzy, honourable mentions and live ammo confirmed.
  Last Man Standing and Custom not yet tried live.

## Phone per player (phase 4, 2026-11-18)
Toggle at the top of the lobby: "One phone hosts" / "Phone per player".
- Each phone connects one blaster and joins a relay room (relay/relay.py, port 47811;
  setup for PC, Pi and Tailscale in relay/README.md). First phone in the room is host
  (★) and alone sees match settings and Start / End.
- Flow: host Start → relay assigns player ids/teams → every phone sets up its own
  blaster and sends its 0x54 baseline → relay sends "go" after the countdown (min 5 s),
  "frenzy" and "end" on its own clock → each phone reads its blaster's final 0x54/0x47
  and sends them → relay sends all results → every phone computes the same score.
- Blaster reports become events (hit, elim, respawn, state, link, deaths) sent to the
  relay; the relay numbers them and sends them to all phones, which apply them in that
  order, so every scoreboard is identical. Events made while a phone is off the relay
  are queued and sent when it reconnects; a rejoining phone replays the room's event log.
- Host can "Finish without them" if a phone never sends its final numbers.
- Testing in one browser: open ?as=1 and ?as=2 tabs (separate identities).
- Demo-tested 2026-11-18: team + FFA, Final Frenzy, 15 s relay outage on one phone →
  both phones identical, final = live.
- Real test 2026-11-18: Moto g54 + PC Chrome, one blaster each, relay on the PC,
  60 s FFA → worked. Phone reached the relay directly at ws://192.168.0.99:47811
  (PC Ethernet IP; the adb Wi-Fi link is only needed for app updates).
- Player names are remembered per blaster per browser (Web Bluetooth gives each
  browser its own device id, never the MAC), so name each blaster once per device.

## Blaster volume (2026-11-18)
Slider under the blaster list (0–31, stored per phone, default 31 = loudest). Sent as
0x5B [level] on every connect/reconnect and when the slider is moved, like the
original app. Real blaster: levels 8 / 0 / 20 audibly changed the sound (0 = silent).

## Free play (2026-11-18)
Button under the volume slider: sends 0x5B volume, 0x49 [i+1, team], 0x4A (lives 255,
respawn from settings, time = chosen hours, max 65535 s) and 0x41 to every connected
blaster, no scoring. Teams follow the selected mode (Team battle → each blaster's
red/blue; otherwise violet/2). The blasters run it alone, so the app can be closed.
"End free play" sends 0x42. While it runs (one-phone mode), each blaster card has a
Red/Blue/Violet picker (sends 0x3D SetTeam mid-game; confirmed on real blasters 2026-11-18) and ↻
(restart that blaster's game with the time left). "Ad hoc style" checkbox = 1 life:
on 0x3E with 0 lives left the card shows "out" + Rejoin. A second volume slider is on
the live board (both modes; each phone sets its own blasters). Reason: in app mode a disconnected blaster outside a game
can't shoot, and volume can't be saved to the blaster. Real blasters: volume in free
play confirmed 2026-11-18.

## Progression and blaster upgrades (phase 5, built 2026-11-24, demo-tested only)
Tables copied from the original (configs.json → ProgressionData, BlasterStatConfig, GameConfigMP_*).
- Progress is per blaster, stored on the phone (localStorage "prog:<MAC>"; MAC from 0x20, so it
  survives the browser forgetting the device). First time a blaster is seen, it starts at the level
  it reports in 0x35 (the old app's level) and its 0x35 record is kept as its factory stats.
- XP after each match with 2+ players, counted once per match (also after a relay rejoin):
  free-for-all / LMS by place 250 / 150 / 100 / 50 (5th and lower 50); team win 175, draw 125,
  loss 75, plus 75 / 25 for 1st / 2nd in the team; star of the match +50. Results show XP and level-ups.
  Phone per player: each phone counts XP only for its own blaster.
- 15 levels (125 … 26125 XP). Each level gives 1–3 upgrade points; a star costs 1, 2, 3 points;
  max stars per stat: 1 from level 2, 2 from level 7, 3 from level 13. Extra sound packs at 6/9/12/15.
- ★ button on each blaster card opens the upgrade screen: Damage, Health, Ammo (original values per type,
  0 stars = factory), Reactivation (own rule: −2 s respawn countdown per star, min 1 s), sound pack.
  "Refund points" removes all stars. "Factory stats" sends the stored factory record back.
- Reload and firing rate are not changed: in the original tables reload never improves for AlphaPoint
  and gets slower for DeltaBurst, and the original forced firing rate index 3 (250 ms) on every type.
- Lobby checkbox "Use blaster upgrades" (off by default). When on, every match / free play start sends
  0x36 (stats) before 0x49, and 0x4A byte 2 gets that blaster's shortened respawn time. When switched off
  after use, the factory record is sent back at the next start. No 0x57 (save) is ever sent.
- Demo blasters apply 0x36 (max HP, ammo, damage), so upgrades can be tried without hardware.

## To test with real blasters (phase 5)
1. Tick "Use blaster upgrades", buy Health or Ammo stars, start a match: does the board / 0x40 show the
   new max HP / ammo? Do hits take the new damage (0x30 byte 3)?
2. Switch the blaster off and on: does 0x35 show factory values again (0x36 not persistent)?
3. Reactivation: does the respawn countdown get shorter?
4. Sound pack 2+: does the blaster sound different?

## Not done yet
Power-ups (phone-triggered in the original), extras (phase 6).
