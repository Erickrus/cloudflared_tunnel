import atexit
import logging
import os
import platform as _platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import urllib.request
from concurrent.futures import Future, TimeoutError
from pathlib import Path

# Optional: import tornado if available (for Tornado patch)
try:
    import tornado.web
    from tornado.web import Application
    TORNADO_AVAILABLE = True
except ImportError:  # pragma: no cover
    TORNADO_AVAILABLE = False

# Flask is required for Flask patch
from flask import Flask

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


# ------------------------------------------------------------------
# 1. Cloudflared version & cache
# ------------------------------------------------------------------
CLOUDFLARED_VERSION = os.environ.get("CLOUDFLARED_VERSION", "2025.2.1")
CACHE_DIR = Path.home() / ".cloudflared" / CLOUDFLARED_VERSION


# ------------------------------------------------------------------
# 2. Platform / architecture detection
# ------------------------------------------------------------------
def get_platform_arch():
    plat = sys.platform
    if plat.startswith("darwin"):
        plat = "darwin"
    elif plat.startswith("linux"):
        plat = "linux"
    elif plat.startswith("win"):
        plat = "windows"
    else:
        raise RuntimeError(f"Unsupported platform: {sys.platform}")

    arch = _platform.machine().lower()
    if arch in ("x86_64", "amd64"):
        arch = "amd64"
    elif arch in ("arm64", "aarch64"):
        arch = "arm64"
    elif arch in ("i386", "i686", "x86"):
        arch = "386"
    else:
        raise RuntimeError(f"Unsupported architecture: {_platform.machine()}")
    return plat, arch


# ------------------------------------------------------------------
# 3. Download / cache cloudflared binary
# ------------------------------------------------------------------
def ensure_cloudflared() -> Path:
    plat, arch = get_platform_arch()

    if plat == "windows":
        file_name = f"cloudflared-windows-{arch}.exe"
        is_archive = False
    elif plat == "darwin":
        file_name = f"cloudflared-darwin-{arch}.tgz"
        is_archive = True
    else:  # linux
        file_name = f"cloudflared-linux-{arch}"
        is_archive = False

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    binary_name = "cloudflared" if is_archive else file_name
    target_bin = CACHE_DIR / binary_name

    if not target_bin.exists():
        url = f"https://github.com/cloudflare/cloudflared/releases/download/{CLOUDFLARED_VERSION}/{file_name}"
        logger.info(f"Downloading cloudflared from {url}")

        try:
            with urllib.request.urlopen(url) as resp:
                data = resp.read()
        except Exception as e:
            raise RuntimeError(f"Failed to download cloudflared: {e}")

        with tempfile.TemporaryDirectory() as tmpd:
            tmpd = Path(tmpd)
            path = tmpd / file_name
            path.write_bytes(data)

            if is_archive:
                with tarfile.open(path) as tf:
                    tf.extractall(tmpd)
                src = tmpd / "cloudflared"
            else:
                src = path

            shutil.move(str(src), str(target_bin))

        os.chmod(str(target_bin), 0o755)

    logger.debug(f"Using cloudflared: {target_bin}")
    return target_bin


# ------------------------------------------------------------------
# 4. Tunnel class
# ------------------------------------------------------------------
class CloudflareTunnel:
    def __init__(self, process: subprocess.Popen, url_future: Future[str]):
        self.process = process
        self.url = url_future


# ------------------------------------------------------------------
# 5. Core tunnel starter (shared)
# ------------------------------------------------------------------
def start_tunnel(port: int) -> CloudflareTunnel:
    bin_path = ensure_cloudflared()
    cmd = [str(bin_path), "tunnel", "--url", f"http://localhost:{port}"]
    logger.info(f"Launching: {' '.join(cmd)}")

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
        universal_newlines=True,
    )
    atexit.register(proc.kill)

    url_future: Future[str] = Future()

    def _reader(stream, name):
        logger.debug(f"[{name}] reader started")
        for line in stream:
            line = line.strip()
            if line:
                logger.info(f"[cloudflared {name}] {line}")
                if not url_future.done():
                    m = re.search(r"https?://([A-Za-z0-9.-]+\.trycloudflare\.com)", line)
                    if m:
                        url = m.group(0)
                        logger.info(f"Detected tunnel URL: {url}")
                        url_future.set_result(url)

    threading.Thread(target=_reader, args=(proc.stdout, "stdout"), daemon=True).start()
    threading.Thread(target=_reader, args=(proc.stderr, "stderr"), daemon=True).start()

    return CloudflareTunnel(proc, url_future)


# ------------------------------------------------------------------
# 6. Flask: Monkey-patch Flask.run
# ------------------------------------------------------------------
_original_flask_run = Flask.run

def _flask_run_with_tunnel(self, *args, **kwargs):
    use_tunnel = kwargs.pop("tunnel", False)
    port = kwargs.get("port", 5000)

    if use_tunnel:
        logger.info(f"Starting Cloudflare tunnel for Flask on port {port}")
        tunnel = start_tunnel(port)

        def log_url():
            try:
                url = tunnel.url.result(timeout=15)
                logger.info(f"Flask Public URL: {url}")
            except TimeoutError:
                logger.error("Flask tunnel: Timeout waiting for URL")
            except Exception as e:
                logger.error(f"Flask tunnel error: {e}")

        threading.Thread(target=log_url, daemon=True).start()

    return _original_flask_run(self, *args, **kwargs)

Flask.run = _flask_run_with_tunnel


# ------------------------------------------------------------------
# 7. Tornado: Monkey-patch Application.__init__ (only if available)
# ------------------------------------------------------------------
if TORNADO_AVAILABLE:
    _original_tornado_init = Application.__init__

    def _tornado_init_with_tunnel(self, handlers=None, default_host=None, **settings):
        # Call original __init__
        _original_tornado_init(self, handlers, default_host, **settings)

        use_tunnel = settings.pop("tunnel", False)
        if not use_tunnel:
            return

        port = settings.get("port")
        if port is None:
            raise ValueError("tunnel=True requires 'port' in Tornado Application settings")

        logger.info(f"Starting Cloudflare tunnel for Tornado on port {port}")
        tunnel = start_tunnel(port)

        def log_url():
            try:
                url = tunnel.url.result(timeout=15)
                logger.info(f"Tornado Public URL: {url}")
            except TimeoutError:
                logger.error("Tornado tunnel: Timeout waiting for URL")
            except Exception as e:
                logger.error(f"Tornado tunnel error: {e}")

        threading.Thread(target=log_url, daemon=True).start()

    Application.__init__ = _tornado_init_with_tunnel

# ------------------------------------------------------------------
# Done! Just import this file once.
# ------------------------------------------------------------------
logger.info("cloudflared_tunnel.py loaded: Flask.run(tunnel=True) and Tornado Application(tunnel=True) enabled")
