class Item:
    callback = None
class Button(Item):
    def __init__(self, label=None, style=None, row=None, disabled=False, **k):
        self.label, self.style, self.row, self.disabled = label, style, row, disabled
        self.url = k.get("url")
class Select(Item):
    def __init__(self, placeholder=None, options=None, **k):
        self.placeholder, self.options = placeholder, options or []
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
