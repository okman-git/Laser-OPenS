# Laser OPenS

An open, locally run replacement for match hosting and scorekeeping with
**Nerf Laser Ops Pro** blasters (AlphaPoint / DeltaBurst). The official app's
multiplayer scorekeeping relied on online services that no longer work; this
project talks to the blasters directly over Bluetooth Low Energy, with no
internet connection needed.

> Not affiliated with or endorsed by Hasbro. Nerf and Laser Ops are trademarks
> of Hasbro. This repository contains no Hasbro code, graphics, sounds or app
> files: only our own code and protocol notes written for interoperability.

## What works
- **Base Station app** (`app/`): one phone or PC connects to all blasters, sets
  up and starts the match, and shows a live scoreboard. Hits that happen while a
  blaster is out of range are counted when it reconnects.
- Installs as an offline web app (PWA) on Android via Chrome; no hosting needed.
- **Blaster test tool** (`tools/blaster.py`): scan, connect, decode every
  report and send commands from a PC (Python + bleak).
- **Relay** (`relay/`): small local server for synced matches across phones.

## Requirements
- Chrome or Edge with Web Bluetooth (Android or Windows; not iPhone).
- Blasters must be in app mode: hold the trigger while switching on.
- Python 3 for the PC tools (`pip install bleak`).

## Quick start
```
python tools/serve.py
```
Open http://localhost:8000 in Chrome or Edge. See `docs/app.md` for running it
on a phone over USB or Wi-Fi and installing it offline.

## Docs
- `docs/protocol.md` – the blasters' BLE protocol (service, messages, game setup, stats)
- `docs/app.md` – how to run and install the Base Station app
- `relay/README.md` – the local relay server
- `CLAUDE.md` – development notes, decisions and roadmap

## License
MIT – see `LICENSE`.
