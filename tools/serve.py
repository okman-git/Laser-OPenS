"""Serve app/ on port 8000 for the PC browser and for phones on the same Wi-Fi.

python tools/serve.py
"""
import functools, http.server, os, socket

PORT = 8000
APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app")

s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
try:
    s.connect(("10.255.255.255", 1))
    ip = s.getsockname()[0]
except OSError:
    ip = "?"
finally:
    s.close()

print(f"PC:    http://localhost:{PORT}")
print(f"Phone: http://{ip}:{PORT}  (needs the Chrome flag, see docs/app.md)")
print("Ctrl+C to stop.")
handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=APP)
http.server.ThreadingHTTPServer(("0.0.0.0", PORT), handler).serve_forever()
