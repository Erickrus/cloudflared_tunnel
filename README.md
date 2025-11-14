# Cloudflared Tunnel for Flask & Tornado

Expose your local Flask or Tornado app to the internet in one line.

```python
app.run(tunnel=True)  # Flask
# or
Application([...], tunnel=True, port=8888)  # Tornado
```

---

## Features

| Feature | Status |
|-------|--------|
| **Shared `cloudflared` binary** | Yes |
| `tunnel=True` in `Flask.run()` | Yes |
| `tunnel=True` in `Application(..., tunnel=True, port=…)` | Yes |
| Auto-download & cache `cloudflared` | Yes |
| Works on **Windows / macOS / Linux** | Yes |
| **No root logger pollution** | Yes |
| Safe: Tornado patch skipped if not installed | Yes |
| Public URL printed automatically | Yes |

---

## Installation

1. Save the file as `tunnel_patch.py` in your project:

```bash
your_project/
├── cloudflared_tunnel.py
└── app.py
```

2. Install dependencies:

```bash
pip install flask tornado
```

---

## Usage

### 1. Import the patch (once)

```python
import cloudflared_tunnel  # This enables tunnel=True for both Flask & Tornado
```

### 2. Use `tunnel=True`

#### Flask Example

```python
from flask import Flask
import cloudflared_tunnel

app = Flask(__name__)

@app.route("/")
def home():
    return "<h1>Hello from Flask via Cloudflare Tunnel!</h1>"

if __name__ == "__main__":
    app.run(port=5000, tunnel=True, debug=True)
```

#### Tornado Example

```python
import tornado.web
import tornado.ioloop
import cloudflared_tunnel

class MainHandler(tornado.web.RequestHandler):
    def get(self):
        self.write("<h1>Hello from Tornado via Cloudflare Tunnel!</h1>")

app = tornado.web.Application(
    [(r"/", MainHandler)],
    tunnel=True,    # Enable tunnel
    port=8888       # Required when tunnel=True
)

if __name__ == "__main__":
    app.listen(8888)
    tornado.ioloop.IOLoop.current().start()
```

---

## How It Works

- Downloads `cloudflared` from GitHub on first use.
- Caches binary in `~/.cloudflared/<version>/`.
- Starts `cloudflared tunnel --url http://localhost:<port>`.
- Parses logs to extract `*.trycloudflare.com` URL.
- **Monkey-patches**:
  - `Flask.run()` → checks for `tunnel=True`
  - `tornado.web.Application.__init__` → checks for `tunnel=True` + `port`

---

## Configuration

| Env Var | Default | Description |
|--------|--------|-------------|
| `CLOUDFLARED_VERSION` | `2025.2.1` | Force specific `cloudflared` version |

```bash
CLOUDFLARED_VERSION=2025.2.1 python app.py
```
