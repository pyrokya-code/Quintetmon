"""Just enough of aiohttp.web for the tests to build pokebot.web's app and call its handlers."""
import json


class Response:
    def __init__(self, text="", content_type="text/plain", status=200):
        self.text, self.content_type, self.status = text, content_type, status


def json_response(data, status=200):
    return Response(json.dumps(data), "application/json", status)


class _Router:
    def __init__(self): self.routes = {}
    def add_get(self, path, handler): self.routes[("GET", path)] = handler


class Application:
    def __init__(self): self.router = _Router()


class AppRunner:
    def __init__(self, app, **k): self.app = app
    async def setup(self): pass
    async def cleanup(self): pass


class TCPSite:
    def __init__(self, runner, host, port): self.runner, self.host, self.port = runner, host, port
    async def start(self): pass
