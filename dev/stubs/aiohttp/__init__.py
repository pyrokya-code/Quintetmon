class ClientError(Exception): pass
class ClientSession:
    closed = True
    def __init__(self, *a, **k): pass
    async def __aenter__(self): return self
    async def __aexit__(self, *a): return False
class ClientTimeout:
    def __init__(self, *a, **k): pass
