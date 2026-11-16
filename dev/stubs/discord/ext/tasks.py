class _Loop:
    def __init__(self, fn): self.fn = fn
    def start(self): self.running = True
    def is_running(self): return getattr(self, 'running', False)
    def cancel(self): pass
    def before_loop(self, f): return f
    def error(self, f): return f
def loop(**k):
    return lambda fn: _Loop(fn)
