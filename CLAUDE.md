# Laser Ops local app – project context

## Goal
Replace the defunct online parts of Hasbro's Nerf Laser Ops Pro app with our own
locally run app for match hosting and scorekeeping. Owner has 5 blasters
(AlphaPoint / DeltaBurst), a Moto g54 (Android) with the old app still installed,
and a Windows PC.

## Decisions so far
- Rebuild our own app rather than patch the original (patching stays an option;
  see "Redirecting the original app" below).
- Build in phases, each usable on its own:
  1. Blaster test tool: connect one blaster, decode every report, send main commands.
  2. Base Station match (Mode A): one host connects all blasters, sets up, starts
     and ends the match, reads per-player stats from each blaster, scoreboard.
  3. Live scoreboard + all modes (FFA, Team Battle, Last Man Standing, Custom,
     Final Frenzy, honorable mentions).
  4. Synced matches (Mode B): one phone per player + small local server
     (Wi-Fi, phone hotspot or Tailscale).
  5. Progression: XP, 15 levels, points, stat upgrades written to blasters.
  6. Extras.
- Develop and test on the PC; host real matches from the phone.
- For protocol testing on the PC, a Python BLE library (e.g. bleak) is convenient
  because it needs no browser click per connection. The player-facing app is a
  web page using Web Bluetooth (Chrome/Edge on Android or Windows; not iPhone).
- Own UI design: do not reuse Hasbro graphics, sounds or music.
- Keep the decompiled material private (personal interoperability use only).

## Key facts (details in docs/protocol.md and decoded/configs.json)
- BLE service 073e1435-85d1-455c-97cd-0b8262f20eac; notify 073e1382-…; write 073e1383-…
- Messages: first byte = code, multi-byte numbers big-endian.
- Hit report 0x30 = [0x30, shooterTeam, shooterPlayerId, damage, newHP];
  same-team hit = heal. 0x3E eliminated, 0x3F respawned.
- 0x54 + playerId → blaster answers hits received from that player and times
  eliminated by them → end-of-match stats even for out-of-range periods (to verify).
- Blasters enforce lives and match time themselves after 0x4A game setup + 0x41 start.
- Original multiplayer designs: Base Station (one host phone; other phones can join
  it over BLE; phoneless blasters read out at the end) and Online (each player's
  phone synced via Photon Cloud – the part that died).
- Default rules: 300 s matches; kill +25 (LMS +10), hit +1, death −5, team heal +1;
  last 30 s Final Frenzy ×2; LMS 5 lives.

- Blasters only advertise over Bluetooth if the trigger is held while switching on
  (app mode). Plain switch-on = standalone, invisible. Confirmed 2026-11-18.
- Phase 1 tool: tools/blaster.py (scan / connect, interactive or --run scripted,
  `game ADDR1 ADDR2…` joint test game). 2026-11-18: two-blaster game confirmed
  hits, elimination, respawn, lives, end game and 0x54 stats (see docs/protocol.md).
- One BLE connection per blaster from a single process works on the PC (2 tested).
- Blasters keep counting while out of range; everything is readable after reconnect
  (confirmed 2026-11-18). 0x54 stats are cumulative since power-on → store a baseline
  at game start and subtract it.

- Phase 2 Base Station app (app/index.html, docs/app.md) works on the Moto g54 in
  Chrome with real blasters, including hits counted while out of range (2026-11-18).
  PC-free use: installed offline on the phone from http://localhost:8000 via USB
  (service worker, no online hosting); update by plugging in and opening it once.
  Installed as app "LO Base" on the Moto g54; offline start confirmed 2026-11-18.
  adb: D:\Download\Chrome\platform-tools-latest-windows\platform-tools\adb.exe
  Cable-free link: tools/phone_link.ps1 (wireless debugging, phone 192.168.0.54, PC
  already paired). Owner's USB port is flaky, so prefer Wi-Fi.
- Volume: 0x5B [0–31] works (confirmed 2026-11-18); app slider sends it on every
  connect. Owner's main reason for the project: quiet blasters indoors.
  Volume isn't stored on the blaster, and app-mode blasters can't shoot outside a
  game, so "Free play" starts an open scoreless game (see docs/app.md).
- Team colours: Red vs Blue; free-for-all is violet (owner's choice 2026-11-18).
- Phase 3 added 2026-11-18: Last Man Standing, Custom, Final Frenzy, ammo on the
  live board, accuracy and honourable mentions (details in docs/app.md). Real blasters:
  Final Frenzy, mentions and live ammo confirmed; LMS and Custom not yet tried live.

- Phase 4 (phone per player) built 2026-11-18: relay/relay.py (Python websockets,
  port 47811), app toggle "Phone per player". Path agreed: A PC → B Raspberry Pi
  192.168.0.48 → C Pi over Tailscale. No third-party endpoints (Cloudflare etc.)
  for now. Real test 2026-11-18 (phone + PC Chrome, relay on PC, phone uses
  ws://192.168.0.99:47811): worked. Old phase-3 app copy: backup/index_phase3_20261118.html.

- Phase 5 (progression + blaster upgrades) built 2026-11-24, demo-tested only: XP/levels/points,
  ★ upgrade screen per blaster, lobby checkbox "Use blaster upgrades" (off by default) sends 0x36 without
  0x57 at each start. Details and real-blaster test list in docs/app.md. Previous app copy:
  backup/index_phase4_20261124.html.

## Open questions (test with real blasters)
- Any start-up sequence needed after subscribing to notifications?
- Exact units of 0x4A values and reactivation time (standard modes can just copy
  what the original app sent).
- Max simultaneous BLE connections on host (expect ~7).
- Range indoors/outdoors; effect of 0x58 base station mode.

## Redirecting the original app (parked)
Online deps: Hasbro routing config (falls back to built-in defaults), Photon Cloud
(AppId in decoded/configs.json → AppConfig), Hasbro leaderboard REST API
(endpoints in decoded/il/LeaderboardServerManager.il.txt), analytics (droppable).
Hidden debug console has `setleaderboarduri`, `photon`, `blastercmd`, etc.
First step if revisited: `adb logcat -s Unity FRIMA` while trying multiplayer.

## Repository layout
- tools/extract.py – rebuilds work/ from base.apk (keep base.apk outside git).
- tools/il.py – IL disassembler: `python tools/il.py d <Class> [Method…]`,
  enum values: `python tools/il.py f <Enum>…`
- tools/ser.py – decodes the app's built-in Unity config tables.
- decoded/ – configs.json (all default tables), strings.txt (every string in the
  game code), il/ (disassembled key classes), java/ (BLE bridge source).
- docs/ – protocol reference and handover notes.
- Feature inventory (claude.ai doc): https://claude.ai/artifact/XKZY1ntcQSKZgizjednaMu

## Working style
- Owner speaks Czech and English; this project has been in English.
- Owner is technical but not a developer: explain commands, keep steps short.
- Ask before anything that writes to a blaster permanently (0x36/0x57/0x56/0x46).
