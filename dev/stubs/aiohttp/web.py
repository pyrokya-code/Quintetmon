"""Just enough of aiohttp.web for the tests to build pokebot.web's app and call its handlers."""
import json


class Response:
    def __init__(self, text="", content_type="text/plain", status=200, body=None, headers=None):
        self.text, self.content_type, self.status, self.body, self.headers = text, content_type, status, body, headers or {}


class FileResponse(Response):
    def __init__(self, path, headers=None):
        super().__init__(headers=headers)
        self.path = path


def json_response(data, status=200):
    return Response(json.dumps(data), "application/json", status)


class _Router:
    def __init__(self): self.routes = {}
    def add_get(self, path, handler): self.routes[("GET", path)] = handler
    def add_post(self, path, handler): self.routes[("POST", path)] = handler
    def add_static(self, prefix, path): self.routes[("STATIC", prefix)] = path


class Application:
    def __init__(self, middlewares=()): self.router = _Router(); self.middlewares = list(middlewares)
def middleware(fn): return fn


class AppRunner:
    def __init__(self, app, **k): self.app = app
    async def setup(self): pass
    async def cleanup(self): pass


class TCPSite:
    def __init__(self, runner, host, port): self.runner, self.host, self.port = runner, host, port
    async def start(self): pass


class HTTPFound(Exception):
    """A redirect (aiohttp raises it from a handler)."""
    def __init__(self, location):
        super().__init__(location)
        self.location = location
