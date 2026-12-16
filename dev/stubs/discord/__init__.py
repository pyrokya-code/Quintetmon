"""Minimal offline stand-in for discord.py, only for smoke tests (NOT shipped)."""
import enum, copy

class HTTPException(Exception): pass
class NotFound(HTTPException): pass
class Forbidden(HTTPException): pass
class InteractionResponded(Exception): pass
class Locale(str, enum.Enum):
    american_english = "en-US"
    spain_spanish = "es-ES"
    latin_american_spanish = "es-419"
    french = "fr"

class ButtonStyle(enum.Enum):
    primary = 1; secondary = 2; success = 3; danger = 4; link = 5

class Color:
    def __init__(self, value=0): self.value = value
    @staticmethod
    def blue(): return 1
    gold = purple = green = red = teal = orange = dark_red = blue

class Embed:
    def __init__(self, title=None, description=None, color=None, **kw):
        self.title, self.description, self.color = title, description, color
        self.fields = []; self.footer = None; self.author = None; self.thumbnail = None; self.image = None
    def add_field(self, name, value, inline=True):
        self.fields.append(type("F", (), {"name": name, "value": value, "inline": inline})()); return self
    def set_footer(self, text=None, **k): self.footer = type("Ft", (), {"text": text, "icon_url": None})(); return self
    def set_author(self, name=None, **k): self.author = type("A", (), {"name": name, "url": None, "icon_url": None})(); return self
    def set_thumbnail(self, url=None): self.thumbnail = url; return self
    def set_image(self, url=None): self.image = url; return self
    def copy(self): return copy.deepcopy(self)
    def set_field_at(self, i, name, value, inline=True):
        self.fields[i] = type("F", (), {"name": name, "value": value, "inline": inline})(); return self

class SelectOption:
    def __init__(self, label, value=None, description=None, **k):
        self.label, self.value, self.description = label, value, description
        self.default = k.get("default", False)

class File:
    def __init__(self, fp, filename=None): self.fp, self.filename = fp, filename

class Member: pass

class Role:
    def __init__(self, id=0, name=""): self.id, self.name = id, name

class Object:
    def __init__(self, id, type=None): self.id, self.type = id, type
    def __hash__(self): return hash(self.id)
    def __eq__(self, other): return getattr(other, "id", None) == self.id

class MessageType(enum.Enum):
    default = 0
    reply = 19

class Permissions:
    def __init__(self, **kw):
        self.__dict__.update({"administrator": False, "view_channel": False}); self.__dict__.update(kw)
    def __getattr__(self, name): return False

class PermissionOverwrite:
    def __init__(self, **kw): self.__dict__.update(kw)
    def __getattr__(self, name): return None
    def is_empty(self): return not any(v is not None for v in self.__dict__.values())

class AllowedMentions:
    def __init__(self, **kw): self.__dict__.update(kw)
    @classmethod
    def none(cls): return cls(everyone=False, users=False, roles=False)

class utils:
    @staticmethod
    def escape_markdown(text, **kw):
        import re
        return re.sub(r"([*_`~|>\\])", r"\\\1", text)

from . import ui  # noqa

class Intents:
    message_content = False
    @classmethod
    def default(cls): return cls()

class _Sender:
    async def send(self, content=None, **kw): self._sent.append((content, kw)); return self
class _abc:
    class Messageable:
        async def send(self, content=None, **kw):
            self.sent = getattr(self, "sent", []); self.sent.append((content, kw))
abc = _abc
class Message:
    async def edit(self, **kw): self.edited = kw
class InteractionResponse:
    async def send_message(self, content=None, **kw): self.last = ("send_message", content, kw)
    async def edit_message(self, **kw): self.last = ("edit_message", None, kw)
class Webhook:
    async def send(self, content=None, **kw): self.last = ("webhook", content, kw)
class WebhookMessage:
    async def edit(self, **kw): self.last = kw
class Interaction:
    locale = Locale.american_english
    async def edit_original_response(self, **kw): self.last = kw

from discord import app_commands  # noqa: E402
