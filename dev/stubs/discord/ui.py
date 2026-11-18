import itertools
_cid = itertools.count(1)
class Item:
    callback = None
    max_values = 1
class Button(Item):
    def __init__(self, label=None, style=None, row=None, disabled=False, **k):
        if style is None:
            from discord import ButtonStyle
            style = ButtonStyle.secondary
        self.label, self.style, self.row, self.disabled = label, style, row, disabled
        self.url = k.get("url"); self.custom_id = k.get("custom_id") or f"b{next(_cid)}"
class Select(Item):
    def __init__(self, placeholder=None, options=None, **k):
        self.placeholder, self.options = placeholder, options or []
        self.disabled, self.row = k.get("disabled", False), k.get("row")
        self.max_values, self.custom_id = k.get("max_values", 1), k.get("custom_id") or f"s{next(_cid)}"
class View:
    def __init__(self, timeout=180):
        self.timeout = timeout; self.children = []
    def add_item(self, item): self.children.append(item); return self
    def clear_items(self): self.children = []
    def stop(self): pass
    async def interaction_check(self, interaction): return True
def button(**kw):
    def deco(fn): return fn
    return deco
