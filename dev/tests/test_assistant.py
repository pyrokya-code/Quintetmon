"""The assistant: its read-only tools, the daily limit, the conversation, and both providers (a fake Ollama server and
a fake Anthropic client - no model is called)."""
import asyncio, json, os
from types import SimpleNamespace as NS
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
import custom_fixture  # noqa: F401  (test-only custom content: the game ships none)
from pokebot import assistant as AS
from pokebot.i18n import tr

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)

with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (601, 'Ivo', 1234), (602, 'Eva', 99)")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves) VALUES (601, 1, 25, 'Pikachu', 17, 1, '{}', '{}', '[]')")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves, nickname) VALUES (602, 1, 6, 'Charizard', 70, 1, '{}', '{}', '[]', 'Secret')")

# ---- the tools: real data, custom content, only the asker's own status ----
m = AS.lookup_move("Population Bomb")
assert m["power"] == 20 and m["hits"] == [10, 10] and "10 times" in m["effect"]
assert AS.lookup_move("Twin Magnum")["custom"] and "twice" in AS.lookup_move("twin magnum")["effect"]
assert "error" in AS.lookup_move("Kamehameha")
assert AS.lookup_ability("Zuperbia Blessing")["custom"] and "Intimidate" in AS.lookup_ability("intimidate")["name"]
assert AS.lookup_item("Wide Lens")["rarity_tier"] == "rare" and "accuracy" in AS.lookup_item("wide lens")["effect"]
assert "error" in AS.lookup_item("Potion of Gold")
st = AS.get_my_status(601)
assert st["coins"] == 1234 and st["party"] == ["Pikachu (Lv 17)"] and "battle_pass" in st and "vote" in st
assert "Secret" not in json.dumps(st) and "Eva" not in json.dumps(st)        # nothing about other players
assert json.loads(run(AS.run_tool(601, "get_my_status", {})))["coins"] == 1234
assert "error" in json.loads(run(AS.run_tool(601, "delete_everything", {})))
assert set(t["name"] for t in AS.TOOLS) == {"lookup_move", "lookup_ability", "lookup_item", "lookup_pokemon", "get_my_status"}
print("tools ok")

# ---- off by default ----
AS.PROVIDER = ""
try:
    run(AS.ask(601, "hola")); raise SystemExit("should be off")
except AS.AssistantError as e:
    assert str(e) == "The assistant isn't available right now."
assert tr("The assistant isn't available right now.", "es") == "El asistente no está disponible por ahora."

# ---- Ollama: a fake server that first calls a tool, then answers ----
seen = []
async def fake_chat(body):
    seen.append(json.loads(json.dumps(body)))
    msgs = body["messages"]
    if msgs[-1]["role"] == "user":
        return {"message": {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "get_my_status", "arguments": {}}}]}}
    status = json.loads(msgs[-1]["content"])
    return {"message": {"role": "assistant", "content": f"Tenés {status['coins']} monedas."}}
real_chat = AS.ollama_chat
AS.ollama_chat = fake_chat
AS.PROVIDER = "ollama"
left = AS.questions_left(601)
assert left == AS.DAILY_QUESTIONS
answer = run(AS.ask(601, "¿Cuántas monedas tengo?", "es"))
assert answer == "Tenés 1234 monedas." and AS.questions_left(601) == left - 1
first = seen[0]
assert first["model"] == AS.OLLAMA_MODEL and first["messages"][0]["role"] == "system" and "Spanish" in first["messages"][0]["content"]
assert "THE GUIDE" in first["messages"][0]["content"] and "Battle pass" in first["messages"][0]["content"]
assert seen[1]["messages"][-1]["role"] == "tool" and seen[1]["messages"][-1]["tool_name"] == "get_my_status"
assert [t["role"] for t in AS.history(601)] == ["user", "assistant"]
run(AS.ask(601, "¿Y ahora?", "es"))                               # the follow-up carries the conversation
assert [x["role"] for x in seen[2]["messages"][1:4]] == ["user", "assistant", "user"]
AS.reset(601); assert AS.history(601) == []
# the whole guide fits (Ollama's default context cut it), and the help page is in it
assert first["options"]["num_ctx"] >= 16384 and "PLAYERS' HELP PAGE" in first["messages"][0]["content"]
assert "Breeding" in AS.GUIDE or "breed" in AS.GUIDE
# what the question names goes in with it, from the game's data: Toxic Orb is an item, of the rare tier
assert AS.names_in("which tier is toxic orb?") == [("item", "Toxic Orb")]
assert ("move", "Earthquake") in AS.names_in("Garchomp with Rough Skin and Earthquake?")
assert AS.names_in("I want to rest and charm") == []                     # everyday words aren't names
seen.clear()
async def plain(body):
    seen.append(body); return {"message": {"role": "assistant", "content": "Rare."}}
AS.ollama_chat = plain
run(AS.ask(601, "which tier is toxic orb?", "en"))
sys_text = seen[0]["messages"][0]["content"]
facts = sys_text[sys_text.index("FACTS FOR THIS QUESTION"):]
assert "ITEM Toxic Orb" in facts and '"rarity_tier": "rare"' in facts and "wild Pokemon drops (2.3%" in facts, facts
assert "never a move" in sys_text
AS.reset(601); AS.ollama_chat = fake_chat
try:
    run(AS.ask(601, "   ")); raise SystemExit("empty question")
except AS.AssistantError as e:
    assert str(e) == "Write a question first."
# the daily limit
with db() as c:
    c.execute("UPDATE user_settings SET value = ? WHERE user_id = 601 AND key = 'assistant_day'", (f"{AS._today()}|{AS.DAILY_QUESTIONS}",))
try:
    run(AS.ask(601, "una más")); raise SystemExit("limit")
except AS.AssistantError as e:
    assert str(e).startswith("You've used all of today's questions")
with db() as c:                                                    # a new day: the questions are back
    c.execute("UPDATE user_settings SET value = ? WHERE user_id = 601 AND key = 'assistant_day'", ("2000-01-01|20",))
assert AS.questions_left(601) == AS.DAILY_QUESTIONS
# the model not running
async def down(body): raise ConnectionError("Ollama isn't running")
AS.ollama_chat = down
try:
    run(AS.ask(602, "hola")); raise SystemExit("down")
except AS.AssistantError as e:
    assert str(e).startswith("The assistant couldn't answer")
assert AS.questions_left(602) == AS.DAILY_QUESTIONS               # a failed answer doesn't spend a question
print("ollama ok")

# ---- Anthropic (Claude Haiku 5.5): a fake client with the SDK's shapes ----
calls = []
class FakeMessages:
    async def create(self, **kw):
        calls.append(kw)
        usage = NS(input_tokens=100, output_tokens=50, cache_creation_input_tokens=0, cache_read_input_tokens=4000)
        if len(calls) == 1:
            return NS(stop_reason="tool_use", usage=usage, content=[NS(type="tool_use", id="tu_1", name="lookup_item", input={"name": "Wide Lens"})])
        return NS(stop_reason="end_turn", usage=usage, content=[NS(type="text", text="Wide Lens sube la precisión.")])
AS._CLIENT = NS(messages=FakeMessages())
AS.PROVIDER = "anthropic"
os.environ["ANTHROPIC_API_KEY"] = "test"
assert AS.enabled()
assert run(AS.ask(602, "¿Qué hace Wide Lens?", "es")) == "Wide Lens sube la precisión."
kw = calls[0]
assert kw["model"] == "claude-haiku-5-5" and kw["system"][0]["cache_control"] == {"type": "ephemeral"}
assert kw["output_config"] == {"effort": "low"} and [t["name"] for t in kw["tools"]] == [t["name"] for t in AS.TOOLS]
result = calls[1]["messages"][-1]["content"][0]
assert result["type"] == "tool_result" and result["tool_use_id"] == "tu_1" and json.loads(result["content"])["rarity_tier"] == "rare"
assert AS._spent_today() > 0
AS.SPEND["usd"] = AS.DAILY_BUDGET_USD                               # the day's budget spent: it rests
try:
    run(AS.ask(602, "otra")); raise SystemExit("budget")
except AS.AssistantError as e:
    assert str(e).startswith("The assistant is resting")
print("ASSISTANT TESTS PASSED")
