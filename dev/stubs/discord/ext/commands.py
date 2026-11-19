class CheckFailure(Exception): pass
class CommandNotFound(Exception): pass
class MissingPermissions(Exception): pass
class NoPrivateMessage(Exception): pass
class MissingRequiredArgument(Exception): pass
class UserInputError(Exception): pass
class BadArgument(Exception): pass
class HybridCommandError(Exception):
    def __init__(self, original=None): self.original = original
class TextChannelConverter: pass
class Context:
    interaction = None
    async def send(self, content=None, **kw):
        self.sent = getattr(self, "sent", []); self.sent.append((content, kw))
class HelpCommand:
    def __init__(self, command_attrs=None): self.command_attrs = command_attrs
class Command:
    def __init__(self, fn, name=None, aliases=(), **kw):
        self.callback, self.name, self.aliases = fn, name or fn.__name__, list(aliases)
        self.help = fn.__doc__; self.hidden = kw.get("hidden", False); self.checks = getattr(fn, "__checks__", [])
class Bot:
    def __init__(self, *a, **k): self.commands = set(); self.all_commands = {}; self._before = None
    def command(self, name=None, aliases=(), **kw):
        def deco(fn):
            c = Command(fn, name, aliases, **kw); self.commands.add(c); self.all_commands[c.name] = c
            for a in c.aliases: self.all_commands[a] = c
            return c
        return deco
    def event(self, fn): return fn
    def before_invoke(self, fn): self._before = fn; return fn
    def add_listener(self, fn, name=None): pass
    def listen(self, name=None):
        def deco(fn):
            self.__dict__.setdefault("listeners", {}).setdefault(name or fn.__name__, []).append(fn); return fn
        return deco
    def get_command(self, n): return self.all_commands.get(n)
    hybrid_command = command
def check(pred):
    def deco(fn):
        fn.__checks__ = getattr(fn, "__checks__", []) + [pred]; return fn
    return deco
def guild_only():
    def deco(fn): return fn
    return deco
def has_permissions(**k):
    def deco(fn): return fn
    return deco

def when_mentioned_or(*prefixes):
    return lambda bot, msg: list(prefixes)

AutoShardedBot = Bot
