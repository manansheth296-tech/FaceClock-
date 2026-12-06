"""Built-in local HTTPS phone camera receiver (browser-based DroidCam alternative)."""

from __future__ import annotations

import ipaddress
import socket
import ssl
import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2
import numpy as np
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

_MOBILE_CAM_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <title>FaceClock Phone Cam</title>
  <style>
    body { margin: 0; font-family: system-ui, -apple-system, sans-serif; background: #0B0F17; color: #F1F5F9;
           display: flex; flex-direction: column; align-items: center; justify-content: center; min-height: 100vh; padding: 16px; box-sizing: border-box; }
    .card { width: 100%; max-width: 420px; background: #131A29; border: 1px solid #26324A; border-radius: 16px; padding: 16px; }
    h1 { font-size: 18px; margin: 0 0 6px; }
    p { font-size: 13px; color: #94A3B8; margin: 0 0 12px; }
    video { width: 100%; border-radius: 12px; background: #000; display: block; }
    .row { display: flex; gap: 8px; margin-top: 12px; }
    button { flex: 1; padding: 12px; border-radius: 10px; border: 1px solid #334155; background: #1E293B; color: #F8FAFC; font-weight: 700; font-size: 14px; }
    button.primary { background: #3B82F6; border-color: #3B82F6; }
    .status { margin-top: 10px; font-size: 12px; color: #38BDF8; font-family: monospace; }
  </style>
</head>
<body>
  <div class="card">
    <h1>FaceClock Phone Camera</h1>
    <p>Stays on your local Wi-Fi only. Point your phone at your desk or face and tap Start.</p>
    <video id="vid" autoplay playsinline muted></video>
    <div class="row">
      <button id="startBtn" class="primary">Start Camera</button>
      <button id="flipBtn">Flip Cam</button>
    </div>
    <div class="status" id="status">Ready</div>
  </div>
  <canvas id="cvs" width="640" height="480" style="display:none;"></canvas>
  <script>
    const vid = document.getElementById('vid');
    const cvs = document.getElementById('cvs');
    const ctx = cvs.getContext('2d');
    const statusEl = document.getElementById('status');
    let facing = 'environment';
    let stream = null;
    let timer = null;
    let sending = false;

    async function startCam() {
      if (stream) { stream.getTracks().forEach(t => t.stop()); }
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: facing, width: { ideal: 640 }, height: { ideal: 480 } },
          audio: false
        });
        vid.srcObject = stream;
        statusEl.textContent = 'Streaming to FaceClock...';
        if (timer) clearInterval(timer);
        timer = setInterval(pushFrame, 55);
      } catch (e) {
        statusEl.textContent = 'Camera error: ' + e.message;
      }
    }

    function pushFrame() {
      if (sending || !vid.videoWidth) return;
      sending = true;
      cvs.width = 640;
      cvs.height = Math.round((vid.videoHeight / vid.videoWidth) * 640) || 480;
      ctx.drawImage(vid, 0, 0, cvs.width, cvs.height);
      cvs.toBlob(async (blob) => {
        try {
          if (blob) {
            await fetch('/frame', { method: 'POST', body: blob });
          }
        } catch (err) {
          statusEl.textContent = 'Reconnecting...';
        } finally {
          sending = false;
        }
      }, 'image/jpeg', 0.65);
    }

    document.getElementById('startBtn').onclick = startCam;
    document.getElementById('flipBtn').onclick = () => {
      facing = facing === 'environment' ? 'user' : 'environment';
      startCam();
    };
  </script>
</body>
</html>
"""


def get_local_lan_ip() -> str:
    """Return the active local Wi-Fi / LAN IPv4 address without sending network traffic."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        return str(ip) if ip else "127.0.0.1"
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def ensure_self_signed_cert(cert_dir: Path, lan_ip: str) -> tuple[Path, Path]:
    """Create or reuse a local self-signed TLS cert so mobile browsers allow getUserMedia."""
    cert_dir.mkdir(parents=True, exist_ok=True)
    cert_path = cert_dir / "phonecam.crt"
    key_path = cert_dir / "phonecam.key"

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "FaceClock Local Cam")])
    san_ips: list[x509.GeneralName] = [x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
    try:
        san_ips.append(x509.IPAddress(ipaddress.ip_address(lan_ip)))
    except ValueError:
        pass

    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=365))
        .add_extension(x509.SubjectAlternativeName(san_ips), critical=False)
        .sign(key, hashes.SHA256())
    )
    key_path.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return cert_path, key_path


class PhoneCamServer:
    """Embedded local HTTPS receiver turning any phone browser into a FaceClock camera."""

    def __init__(self, port: int = 8765, cert_dir: Path | None = None) -> None:
        self.port = port
        self.cert_dir = cert_dir or (Path.home() / ".faceclock" / "certs")
        self.lan_ip = get_local_lan_ip()
        self._lock = threading.Lock()
        self._latest_frame: np.ndarray | None = None
        self._last_frame_at: float = 0.0
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def url(self) -> str:
        return f"https://{self.lan_ip}:{self.port}"

    @property
    def is_running(self) -> bool:
        return self._server is not None

    def is_connected(self, max_age_seconds: float = 3.0) -> bool:
        with self._lock:
            return (
                self._latest_frame is not None
                and (time.monotonic() - self._last_frame_at) <= max_age_seconds
            )

    def get_latest_frame(self, max_age_seconds: float = 3.0) -> np.ndarray | None:
        with self._lock:
            if self._latest_frame is None:
                return None
            if (time.monotonic() - self._last_frame_at) > max_age_seconds:
                return None
            return self._latest_frame.copy()

    def _update_frame(self, frame_bgr: np.ndarray) -> None:
        with self._lock:
            self._latest_frame = frame_bgr
            self._last_frame_at = time.monotonic()

    def start(self) -> str:
        if self._server is not None:
            return self.url

        self.lan_ip = get_local_lan_ip()
        cert_path, key_path = ensure_self_signed_cert(self.cert_dir, self.lan_ip)
        owner = self

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                return

            def do_GET(self) -> None:
                if self.path == "/health":
                    body = b'{"ok":true}'
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return

                body = _MOBILE_CAM_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self) -> None:
                if self.path != "/frame":
                    self.send_response(404)
                    self.end_headers()
                    return
                length = int(self.headers.get("Content-Length", "0") or "0")
                if length <= 0 or length > 4_000_000:
                    self.send_response(400)
                    self.end_headers()
                    return
                raw = self.rfile.read(length)
                arr = np.frombuffer(raw, dtype=np.uint8)
                frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
                if frame is not None:
                    owner._update_frame(frame)
                self.send_response(200)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"OK")

        server = ThreadingHTTPServer(("0.0.0.0", self.port), _Handler)
        self.port = int(server.server_address[1])
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(certfile=str(cert_path), keyfile=str(key_path))
        server.socket = ctx.wrap_socket(server.socket, server_side=True)
        self._server = server
        self._thread = threading.Thread(target=server.serve_forever, daemon=True)
        self._thread.start()
        return self.url

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
            self._thread = None
