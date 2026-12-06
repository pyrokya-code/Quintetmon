"""Spanish support: which language each player uses, and translating the bot's sentences (game names stay English).

How it works (so the rest of the code can stay plain English):
  * Every message the bot sends - plain text, embeds (title, description, fields, footer, author) and component labels -
    goes through `discord.abc.Messageable.send`, `Message.edit`, the interaction response methods and webhook sends. This
    module wraps those once (`install_hooks`) and translates the outgoing text when the reader's language is Spanish.
  * Translation is template based: locales/es.py maps an English sentence with `{0}`, `{1}` ... holes to its Spanish form.
    Anything without a template is sent unchanged, so a missing translation can never break a command.
  * The reader's language lives in a context variable that is set when a command starts (`bot.before_invoke`) or a button is
    pressed (`LocalizedView.interaction_check`).

Which language does someone get?
  1. `!language es|en` (manual, always wins);
  2. otherwise whatever Discord client language they were last seen using: buttons and menus carry the user's locale, so after
     their first click we know it (stored, `manual = 0`);
  3. otherwise the server's preferred locale (Community servers) for text commands;
  4. otherwise English.
Discord does not send the author's language with plain `!commands`, which is why (2) and (3) exist.
"""

from __future__ import annotations

import contextvars
import re
import unicodedata

import discord

from pokebot.config import LOGGER
from pokebot.database import db

LANGS = {"en": "English", "es": "Español"}
_current = contextvars.ContextVar("pokebot_lang", default="en")
_prefs = {}                      # user_id -> (lang, manual)  (memory copy of the user_lang table)


def lang_from_locale(locale):
    """discord.Locale / 'es-ES' / 'es-419' -> 'es'; anything else -> 'en'."""
    return "es" if str(getattr(locale, "value", locale) or "").lower().startswith("es") else "en"


def current_lang():
    return _current.get()


def get_pref(user_id):
    """(lang, manual) as stored, or (None, False) when we never learned anything about this user."""
    if user_id not in _prefs:
        try:
            with db() as conn:
                row = conn.execute("SELECT lang, manual FROM user_lang WHERE user_id = ?", (user_id,)).fetchone()
            _prefs[user_id] = (row["lang"], bool(row["manual"])) if row else (None, False)
        except Exception:                                    # table not created yet (e.g. very early startup)
            return (None, False)
    return _prefs[user_id]


def set_pref(user_id, lang, manual):
    with db() as conn:
        conn.execute("INSERT INTO user_lang (user_id, lang, manual) VALUES (?, ?, ?) "
                     "ON CONFLICT(user_id) DO UPDATE SET lang = excluded.lang, manual = excluded.manual",
                     (user_id, lang, int(manual)))
    _prefs[user_id] = (lang, bool(manual))


def remember_locale(user_id, locale):
    """Called with the locale Discord attaches to every interaction. Never overrides a manual choice."""
    lang, manual = get_pref(user_id)
    if manual:
        return
    detected = lang_from_locale(locale)
    if detected != lang:
        try:
            set_pref(user_id, detected, False)
        except Exception as e:
            LOGGER.warning("Could not store the detected language: %s", e)


def resolve(user_id, guild=None):
    lang, _ = get_pref(user_id)
    if lang in LANGS:
        return lang
    return lang_from_locale(getattr(guild, "preferred_locale", None)) if guild is not None else "en"


def use_user(user_id, guild=None):
    """Makes the current task (command / button press) speak this user's language."""
    lang = resolve(user_id, guild)
    _current.set(lang)
    return lang


def use_ctx(ctx):
    return use_user(ctx.author.id, getattr(ctx, "guild", None))


class LocalizedView(discord.ui.View):
    """Every view of the bot derives from this: a button press tells us the user's Discord language and selects it."""

    async def interaction_check(self, interaction):
        try:
            remember_locale(interaction.user.id, getattr(interaction, "locale", None))
            use_user(interaction.user.id)
        except Exception as e:                              # language handling must never block a button
            LOGGER.warning("Language setup failed: %s", e)
        return True


# ----------------------------------------------------------------------------------------------- templates
def fold(text):
    text = unicodedata.normalize("NFKD", str(text or "").lower())
    return "".join(ch for ch in text if ch.isalnum())


def _compile(parts):
    """Regex for a template split at its holes. A hole stays on one line unless the template itself has line breaks."""
    multiline = any("\n" in p for p in parts)
    hole = "(.+?)" if multiline else "([^\\n]+?)"
    return re.compile("^" + hole.join(re.escape(p) for p in parts) + "$", re.DOTALL if multiline else 0)


class _Catalog:
    def __init__(self):
        self.exact, self.loose, self.patterns, self.names, self.loaded = {}, {}, [], {}, False

    def load(self):
        if self.loaded:
            return
        self.loaded = True
        from pokebot.locales.es import TEMPLATES
        from pokebot.locales.names_es import NAMES
        self.names = dict(NAMES)
        found, found_extra = [], []
        for english, spanish in list(TEMPLATES.items()):
            if not spanish:
                continue
            if english != english.strip() and spanish.strip():          # also match without the edge spaces
                found_extra.append((english.strip(), spanish.strip()))
            holes = re.findall(r"\{(\d+)\}", english)
            if not holes:
                self.exact[english] = spanish
                self.loose.setdefault(english.strip(), spanish.strip())      # same sentence without its edge spaces
                continue
            parts = re.split(r"\{\d+\}", english)
            found.append((sum(len(p) for p in parts), parts[0], [p for p in parts if p], _compile(parts), [int(h) for h in holes], spanish))
        for english, spanish in found_extra:                      # second pass for the stripped variants
            if english in TEMPLATES or english in self.exact:
                continue
            holes = re.findall(r"\{(\d+)\}", english)
            if not holes:
                self.exact.setdefault(english, spanish)
                continue
            parts = re.split(r"\{\d+\}", english)
            found.append((sum(len(p) for p in parts), parts[0], [p for p in parts if p], _compile(parts),
                          [int(h) for h in holes], spanish))
        # Templates that start with fixed text first ("Used 1x **{0}**. {1}" before "{0}'s nature changed..."): when a
        # message starts with a template's own words, that template is the outer one and the rest is translated inside
        # it. Then the most specific (most fixed text) first.
        found.sort(key=lambda t: (not t[1], -t[0]))
        self.patterns = found
        from pokebot.locales.aliases_es import TYPE_NAMES_ES          # !explore's one-type trails: "Fire Trail"
        for english, spanish in TYPE_NAMES_ES.items():
            self.exact.setdefault(f"{english} Trail", f"Sendero {spanish}")
        from pokebot.route_data import EGG_ROUTES, EGG_ROUTE_NAMES_ES, REGION_ROUTES   # the region / egg group routes
        for _k, name, *_ in REGION_ROUTES:
            self.exact.setdefault(f"{name} Region", f"Región de {name}")
        for k, name, _g in EGG_ROUTES:
            self.exact.setdefault(f"{name} Egg Group", f"Grupo Huevo {EGG_ROUTE_NAMES_ES[k]}")


CATALOG = _Catalog()
_memo = {}


def _group(text, depth):
    """Translates a value that was captured inside a template (a name, a list of names, or a whole sentence)."""
    stripped = text.strip()
    if stripped in CATALOG.names:
        return text.replace(stripped, CATALOG.names[stripped])
    if stripped in CATALOG.exact and len(stripped) < 40:        # short fixed texts: "Medicine", "Male", "Keep" ...
        return text.replace(stripped, CATALOG.exact[stripped])
    if ", " in text:
        pieces = text.split(", ")
        if all(p in CATALOG.names for p in pieces):
            return ", ".join(CATALOG.names[p] for p in pieces)
    if depth < 2 and " " in text and len(text) > 6:
        return _translate(text, depth + 1)
    return text


def _translate_whole(text, depth):
    if text in CATALOG.exact:
        return CATALOG.exact[text]
    for _, prefix, literals, regex, holes, spanish in CATALOG.patterns:
        if prefix and not text.startswith(prefix):
            continue
        if any(lit not in text for lit in literals):
            continue
        m = regex.match(text)
        if m:
            values = [_group(g, depth) for g in m.groups()]
            try:
                return spanish.format(*[values[holes.index(i)] if i in holes else "" for i in range(max(holes) + 1)])
            except (IndexError, ValueError, KeyError):
                continue
    return None


def _translate(text, depth=0):
    hit = _translate_whole(text, depth)
    if hit is not None:
        return hit
    if text in CATALOG.names:
        return CATALOG.names[text]
    core = text.strip()
    if core != text and core:                                  # " It's super effective!" -> keep the edge spaces
        lead, tail = text[:len(text) - len(text.lstrip())], text[len(text.rstrip()):]
        inner = CATALOG.loose.get(core) or _translate_whole(core, depth) or CATALOG.names.get(core)
        if inner is not None:
            return lead + inner + tail
    if ", " in text and all(p in CATALOG.names for p in text.split(", ")):      # "Fire, Flying"
        return ", ".join(CATALOG.names[p] for p in text.split(", "))
    if "\n" not in text and len(text) > 6 and text.startswith("```") and text.endswith("```"):   # a one-line log
        inner = _translate(text[3:-3], depth + 1)
        return "```" + inner + "```" if inner != text[3:-3] else text
    if "\n" in text:                                         # battle logs, lists, code blocks: line by line
        lines, changed = text.split("\n"), False
        for i, line in enumerate(lines):
            lead = "```" if line.startswith("```") else ""
            tail = "```" if line.endswith("```") and len(line) > 3 else ""
            core = line[len(lead):len(line) - len(tail)]
            new = _translate(core, depth + 1) if core.strip() else core
            if new != core:
                lines[i], changed = lead + new + tail, True
        return "\n".join(lines) if changed else text
    if depth < 4 and " | " in text:                          # "Lvl 20 | Timid | Static": translate each part
        pieces = text.split(" | ")
        done = [_translate(p, depth + 1) for p in pieces]
        if done != pieces:
            return " | ".join(done)
    if depth < 4 and re.search(r"[.!?](\*\*)? \S", text):   # two sentences glued together
        pieces = re.split(r"(?<=[.!?]) |(?<=[.!?]\*\*) ", text)
        done = [_translate(p, depth + 1) for p in pieces]
        if done != pieces:
            return " ".join(done)
    return text


_COMMAND_WORD = re.compile(r"(?<![\w!/])!([a-z][a-z0-9]*)\b")
_spanish_names = None


def spanish_commands(text):
    """Command hints in Spanish messages use the Spanish names (`!learn` -> `!aprender`), like `!ayuda` does. Only
    commands with Spanish aliases change; both names always work."""
    global _spanish_names
    if "!" not in text:
        return text
    if _spanish_names is None:
        from pokebot.locales.aliases_es import COMMAND_ALIASES
        _spanish_names = {english: aliases[0] for english, aliases in COMMAND_ALIASES.items() if aliases}
    return _COMMAND_WORD.sub(lambda m: "!" + _spanish_names.get(m.group(1), m.group(1)), text)


def tr(text, lang=None):
    """Translates one string to `lang` (default: the current reader's language). Unknown text is returned unchanged."""
    lang = lang or _current.get()
    if lang != "es" or not isinstance(text, str) or not text.strip():
        return text
    CATALOG.load()
    if text in _memo:
        return _memo[text]
    try:
        out = spanish_commands(_translate(text))
    except Exception as e:
        LOGGER.warning("Translation failed for %r: %s", text[:60], e)
        out = text
    if len(_memo) > 6000:
        _memo.clear()
    _memo[text] = out
    return out


def clamp_text(text, limit):
    """Spanish text is longer than English: keep a translated embed part inside Discord's limit, cutting at a line end."""
    if len(text) <= limit:
        return text
    cut = text[:limit - 1]
    if "\n" in cut:
        cut = cut[:cut.rindex("\n")]
    return cut.rstrip() + "…"


def tr_embed(embed, lang=None):
    lang = lang or _current.get()
    if lang != "es" or embed is None:
        return embed
    e = embed.copy()
    if e.title:
        e.title = tr(e.title, lang)
    if e.description:
        e.description = tr(e.description, lang)
    if e.author and e.author.name:
        e.set_author(name=tr(e.author.name, lang), url=getattr(e.author, "url", None), icon_url=getattr(e.author, "icon_url", None))
    if e.footer and e.footer.text:
        e.set_footer(text=tr(e.footer.text, lang), icon_url=getattr(e.footer, "icon_url", None))
    for i, f in enumerate(list(e.fields)):
        e.set_field_at(i, name=clamp_text(tr(f.name, lang), 256), value=clamp_text(tr(f.value, lang), 1024), inline=f.inline)
    if e.description:
        e.description = clamp_text(e.description, 4096)
    return e


def tr_view(view, lang=None):
    """Translates button labels and select menus in place (idempotent: Spanish text matches no English template)."""
    lang = lang or _current.get()
    if lang != "es" or view is None:
        return view
    for item in getattr(view, "children", []):
        if getattr(item, "label", None):
            item.label = tr(item.label, lang)
        if getattr(item, "placeholder", None):
            item.placeholder = tr(item.placeholder, lang)
        for opt in getattr(item, "options", None) or []:
            opt.label = tr(opt.label, lang)
            if getattr(opt, "description", None):
                opt.description = tr(opt.description, lang)
    return view


def tr_kwargs(kwargs, lang=None):
    lang = lang or _current.get()
    if lang != "es":
        return kwargs
    try:
        out = dict(kwargs)
        if isinstance(out.get("content"), str):
            out["content"] = tr(out["content"], lang)
        if out.get("embed") is not None:
            out["embed"] = tr_embed(out["embed"], lang)
        if out.get("embeds"):
            out["embeds"] = [tr_embed(e, lang) for e in out["embeds"]]
        if out.get("view") is not None:
            tr_view(out["view"], lang)
        return out
    except Exception as e:                                   # never lose a message because translating it failed
        LOGGER.warning("Could not translate a message: %s", e)
        return kwargs


# ----------------------------------------------------------------------------------------------- hooks
_installed = False


def _wrap(cls, name):
    original = getattr(cls, name, None)
    if original is None:
        return

    async def wrapper(self, *args, **kwargs):
        if _current.get() == "es":
            if args and isinstance(args[0], str):
                args = (tr(args[0]),) + args[1:]
            kwargs = tr_kwargs(kwargs)
        return await original(self, *args, **kwargs)

    wrapper.__name__, wrapper.__doc__, wrapper.__wrapped__ = name, getattr(original, "__doc__", None), original
    setattr(cls, name, wrapper)


def install_hooks():
    """Wraps every outgoing-message method once. Safe to call repeatedly."""
    global _installed
    if _installed:
        return
    _installed = True
    from discord.ext import commands
    targets = [(discord.abc.Messageable, "send"), (commands.Context, "send"), (discord.Message, "edit"),
               (discord.InteractionResponse, "send_message"), (discord.InteractionResponse, "edit_message"),
               (discord.Webhook, "send"), (discord.WebhookMessage, "edit"), (discord.Interaction, "edit_original_response")]
    for cls, name in targets:
        try:
            _wrap(cls, name)
        except Exception as e:
            LOGGER.warning("Could not hook %s.%s: %s", getattr(cls, "__name__", cls), name, e)
