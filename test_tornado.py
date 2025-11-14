import tornado.web
import tornado.ioloop
import cloudflared_tunnel

class MainHandler(tornado.web.RequestHandler):
    def get(self):
        self.write("<h1>Hello from Tornado + Cloudflared Tunnel!</h1>")

def make_app():
    return tornado.web.Application(
        [(r"/", MainHandler)],
        tunnel=True,      # This enables the tunnel
        port=8888         # Required when tunnel=True
    )

if __name__ == "__main__":
    app = make_app()
    app.listen(8888)  # Optional: you can omit if port is in settings
    tornado.ioloop.IOLoop.current().start()
