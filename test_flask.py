from flask import Flask
import logging
import threading

# Import the cleaned tunnel helper
import cloudflared_tunnel

# ------------------------------------------------------------------
# 1. Configure logging
# ------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

@app.route("/")
def index():
    return """
    <h1>Hello from Flask + Cloudflared Tunnel!</h1>
    <p>This app is running locally and exposed via trycloudflare.com</p>
    <hr>
    <small>Try refreshing in a few seconds if the tunnel URL hasn't appeared yet.</small>
    """

@app.route("/health")
def health():
    return {"status": "ok"}, 200


# ------------------------------------------------------------------
# 4. Run (only when executed directly)
# ------------------------------------------------------------------
if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True,
        tunnel=True 
    )
