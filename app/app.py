#!/usr/bin/env python3
"""
netman - a tiny Wake-on-LAN / device dashboard.

Pure Python standard library only (no pip deps), so the container starts
instantly from a stock python image with no build step.

Config comes from environment variables (set them in your Portainer stack):
    PORT            HTTP port to listen on            (default 8099)
    WOL_BROADCAST   broadcast address for magic pkts  (default 255.255.255.255)
    WOL_PORT        UDP port for the magic packet     (default 9)
    DEVICES         ';'-separated  name|MAC|IP  entries
    DEVICE_1..N     alternative single-entry form (name|MAC|IP)

Endpoints:
    GET  /                 HTML dashboard (auto-refreshing)
    GET  /api/status       JSON reachability per device
    POST /api/wake/<id>    send a WOL magic packet to that device
"""
import html
import json
import os
import re
import socket
import struct
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# --------------------------------------------------------------------------
# Config
# --------------------------------------------------------------------------

def _env(name, default):
    v = os.environ.get(name)
    return v if v not in (None, "") else default

PORT = int(_env("PORT", "8099"))
WOL_BROADCAST = _env("WOL_BROADCAST", "255.255.255.255")
WOL_PORT = int(_env("WOL_PORT", "9"))

_MAC_RE = re.compile(r"^[0-9a-fA-F]{2}([:\-]?[0-9a-fA-F]{2}){5}$")


def _slug(name, taken):
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "device"
    slug = base
    i = 2
    while slug in taken:
        slug = f"{base}-{i}"
        i += 1
    taken.add(slug)
    return slug


def _norm_mac(mac):
    hexonly = mac.replace(":", "").replace("-", "").strip()
    if len(hexonly) != 12 or not re.match(r"^[0-9a-fA-F]{12}$", hexonly):
        return None
    return ":".join(hexonly[i:i + 2] for i in range(0, 12, 2)).upper()


def load_devices():
    raw = []
    blob = os.environ.get("DEVICES", "")
    for chunk in re.split(r"[;\n]+", blob):
        chunk = chunk.strip()
        if chunk:
            raw.append(chunk)
    for key in sorted(k for k in os.environ if re.match(r"^DEVICE_\d+$", k)):
        val = os.environ[key].strip()
        if val:
            raw.append(val)

    devices = []
    taken = set()
    for entry in raw:
        parts = [p.strip() for p in entry.split("|")]
        if len(parts) < 2:
            continue
        name = parts[0]
        mac = _norm_mac(parts[1])
        ip = parts[2] if len(parts) > 2 else ""
        if not name or not mac:
            continue
        devices.append({"id": _slug(name, taken), "name": name, "mac": mac, "ip": ip})
    return devices


DEVICES = load_devices()
DEVICES_BY_ID = {d["id"]: d for d in DEVICES}

# --------------------------------------------------------------------------
# Wake-on-LAN
# --------------------------------------------------------------------------

def send_magic_packet(mac):
    mac_bytes = bytes.fromhex(mac.replace(":", ""))
    packet = b"\xff" * 6 + mac_bytes * 16
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.sendto(packet, (WOL_BROADCAST, WOL_PORT))
    finally:
        s.close()

# --------------------------------------------------------------------------
# Reachability: raw ICMP echo, with a TCP-connect fallback. Best-effort.
# --------------------------------------------------------------------------

_TCP_PORTS = (445, 3389, 139, 22, 80, 443, 135, 8099)


def _checksum(data):
    if len(data) % 2:
        data += b"\x00"
    total = 0
    for i in range(0, len(data), 2):
        total += (data[i] << 8) + data[i + 1]
    total = (total >> 16) + (total & 0xFFFF)
    total += total >> 16
    return ~total & 0xFFFF


def icmp_ping(ip, timeout=0.6):
    """Return True/False, or None if raw sockets aren't permitted."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP)
    except (PermissionError, OSError):
        return None
    try:
        sock.settimeout(timeout)
        ident = os.getpid() & 0xFFFF
        header = struct.pack("!BBHHH", 8, 0, 0, ident, 1)
        payload = b"netman-ping"
        chksum = _checksum(header + payload)
        packet = struct.pack("!BBHHH", 8, 0, chksum, ident, 1) + payload
        try:
            sock.sendto(packet, (ip, 0))
        except OSError:
            return None
        end = time.time() + timeout
        while time.time() < end:
            try:
                data, _ = sock.recvfrom(1024)
            except socket.timeout:
                return False
            except OSError:
                return None
            # ICMP payload starts after the 20-byte IPv4 header
            if len(data) >= 28 and data[20] == 0:  # type 0 = echo reply
                rid = struct.unpack("!H", data[24:26])[0]
                if rid == ident:
                    return True
        return False
    finally:
        sock.close()


def tcp_reachable(ip, timeout=0.4):
    for port in _TCP_PORTS:
        try:
            with socket.create_connection((ip, port), timeout=timeout):
                return True
        except ConnectionRefusedError:
            return True  # host answered (port closed) => up
        except OSError:
            continue
    return False


def is_reachable(ip):
    if not ip:
        return False
    r = icmp_ping(ip)
    if r is not None:
        return r
    return tcp_reachable(ip)


def status_snapshot():
    if not DEVICES:
        return {}
    out = {}
    with ThreadPoolExecutor(max_workers=max(1, len(DEVICES))) as ex:
        futures = {ex.submit(is_reachable, d["ip"]): d["id"] for d in DEVICES}
        for fut, dev_id in list(futures.items()):
            try:
                out[dev_id] = bool(fut.result(timeout=2.5))
            except Exception:
                out[dev_id] = False
    return out

# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------

PAGE = """<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>netman</title>
<style>
  :root {{ color-scheme: dark; }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
         background:#0e1116; color:#e6edf3; }}
  header {{ padding:20px 24px; border-bottom:1px solid #222a35; display:flex; align-items:center; gap:12px; }}
  header h1 {{ font-size:18px; margin:0; font-weight:600; letter-spacing:.3px; }}
  header .sub {{ color:#7d8794; font-size:13px; }}
  main {{ max-width:860px; margin:0 auto; padding:24px; }}
  .card {{ display:flex; align-items:center; gap:16px; padding:16px 18px; margin:10px 0;
          background:#161b22; border:1px solid #222a35; border-radius:12px; }}
  .dot {{ width:12px; height:12px; border-radius:50%; background:#6b7280; flex:0 0 auto;
         box-shadow:0 0 0 0 rgba(0,0,0,0); transition:background .3s; }}
  .dot.up {{ background:#2ea043; box-shadow:0 0 10px #2ea04366; }}
  .dot.down {{ background:#f85149; }}
  .meta {{ flex:1 1 auto; min-width:0; }}
  .meta .name {{ font-weight:600; font-size:15px; }}
  .meta .addr {{ color:#7d8794; font-size:12.5px; margin-top:3px; font-variant-numeric:tabular-nums; }}
  button {{ font:inherit; font-weight:600; font-size:13px; color:#e6edf3; background:#21262d;
           border:1px solid #30363d; padding:9px 16px; border-radius:8px; cursor:pointer; }}
  button:hover {{ background:#2a313a; }}
  button:active {{ transform:translateY(1px); }}
  button:disabled {{ opacity:.5; cursor:default; }}
  .empty {{ color:#7d8794; padding:40px; text-align:center; }}
  #toast {{ position:fixed; left:50%; bottom:28px; transform:translateX(-50%) translateY(20px);
           background:#1f6feb; color:#fff; padding:11px 18px; border-radius:8px; font-size:13.5px;
           opacity:0; transition:all .25s; pointer-events:none; }}
  #toast.show {{ opacity:1; transform:translateX(-50%) translateY(0); }}
  #toast.err {{ background:#f85149; }}
</style></head>
<body>
<header>
  <span class="dot up" style="box-shadow:none"></span>
  <h1>netman</h1><span class="sub">network &amp; wake dashboard</span>
</header>
<main id="list">{cards}</main>
<div id="toast"></div>
<script>
const toast = (msg, err) => {{
  const t = document.getElementById('toast');
  t.textContent = msg; t.className = 'show' + (err ? ' err' : '');
  clearTimeout(t._h); t._h = setTimeout(() => t.className = '', 2600);
}};
async function wake(id, btn) {{
  btn.disabled = true; const old = btn.textContent; btn.textContent = 'Waking…';
  try {{
    const r = await fetch('/api/wake/' + encodeURIComponent(id), {{method:'POST'}});
    const j = await r.json();
    toast(j.ok ? ('Magic packet sent to ' + j.name) : ('Failed: ' + (j.error||'error')), !j.ok);
  }} catch (e) {{ toast('Request failed', true); }}
  finally {{ btn.textContent = old; btn.disabled = false; }}
}}
async function refresh() {{
  try {{
    const r = await fetch('/api/status'); const j = await r.json();
    for (const [id, up] of Object.entries(j)) {{
      const d = document.querySelector('.dot[data-id="'+CSS.escape(id)+'"]');
      if (d) d.className = 'dot ' + (up ? 'up' : 'down');
    }}
  }} catch (e) {{}}
}}
document.querySelectorAll('button[data-wake]').forEach(b =>
  b.addEventListener('click', () => wake(b.getAttribute('data-wake'), b)));
refresh(); setInterval(refresh, 5000);
</script>
</body></html>"""

CARD = """<div class="card">
  <span class="dot" data-id="{id}"></span>
  <div class="meta"><div class="name">{name}</div><div class="addr">{ip}{sep}{mac}</div></div>
  <button data-wake="{id}">Wake</button>
</div>"""


def render_page():
    if not DEVICES:
        cards = '<div class="empty">No devices configured. Set the <code>DEVICES</code> env var.</div>'
    else:
        cards = "".join(
            CARD.format(
                id=html.escape(d["id"], quote=True),
                name=html.escape(d["name"]),
                ip=html.escape(d["ip"]) if d["ip"] else "no IP",
                sep="  ·  ",
                mac=html.escape(d["mac"]),
            )
            for d in DEVICES
        )
    return PAGE.format(cards=cards)


class Handler(BaseHTTPRequestHandler):
    server_version = "netman/1.0"

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        pass  # keep stdout quiet

    def do_GET(self):
        if self.path == "/" or self.path.startswith("/?"):
            self._send(200, render_page(), "text/html; charset=utf-8")
        elif self.path == "/api/status":
            self._send(200, json.dumps(status_snapshot()))
        elif self.path == "/healthz":
            self._send(200, json.dumps({"ok": True, "devices": len(DEVICES)}))
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def do_POST(self):
        m = re.match(r"^/api/wake/(.+)$", self.path)
        if not m:
            self._send(404, json.dumps({"error": "not found"}))
            return
        dev_id = m.group(1)
        dev = DEVICES_BY_ID.get(dev_id)
        if not dev:
            self._send(404, json.dumps({"error": "unknown device"}))
            return
        try:
            send_magic_packet(dev["mac"])
            self._send(200, json.dumps({"ok": True, "name": dev["name"], "mac": dev["mac"]}))
        except Exception as e:  # noqa: BLE001
            self._send(500, json.dumps({"ok": False, "error": str(e)}))


def main():
    print(f"netman listening on :{PORT}  |  {len(DEVICES)} device(s)  |  "
          f"broadcast {WOL_BROADCAST}:{WOL_PORT}", flush=True)
    for d in DEVICES:
        print(f"  - {d['id']}: {d['name']} {d['mac']} {d['ip']}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
