# Laser Ops relay (phase 4: phone per player)

`relay.py` keeps the players' phones in step. It has no other services and needs
only Python 3 + the `websockets` package. Default port **47811** (`--port` to change).

## A. On the PC (home Wi-Fi, testing)
```
python relay/relay.py
```
Phones: relay address `ws://<PC Wi-Fi IP>:47811` (allow Python through the Windows
firewall, private networks), or over USB: `adb reverse tcp:47811 tcp:47811` and
`ws://localhost:47811`.

## B. On the Raspberry Pi (192.168.0.48)
1. Copy the file: `scp relay/relay.py <user>@192.168.0.48:~/laserops-relay.py`
2. On the Pi:
   ```
   sudo apt install python3-websockets
   ss -tln | grep 47811          # empty = port free
   python3 ~/laserops-relay.py
   ```
3. Phones on the home Wi-Fi: `ws://192.168.0.48:47811`

Run it permanently (starts with the Pi): create `/etc/systemd/system/laserops-relay.service`
```
[Unit]
Description=Laser Ops relay
After=network-online.target

[Service]
User=<user>
ExecStart=/usr/bin/python3 /home/<user>/laserops-relay.py
Restart=always

[Install]
WantedBy=multi-user.target
```
then `sudo systemctl enable --now laserops-relay` (logs: `journalctl -u laserops-relay -f`).

## C. Over Tailscale (outdoors, mobile data)
1. Pi: `curl -fsSL https://tailscale.com/install.sh | sh` then `sudo tailscale up`.
   `tailscale ip -4` shows its 100.x.y.z address.
2. Each player's phone: install the Tailscale app, log in to the same tailnet
   (or share the Pi with them from the Tailscale admin page).
3. Relay address in the app: `ws://100.x.y.z:47811` (or the Pi's MagicDNS name).
Traffic stays inside the tailnet (encrypted WireGuard), so plain ws:// is fine.
