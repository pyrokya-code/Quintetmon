import asyncio, json, os, sys
sys.argv=['x']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_commands.py"), encoding="utf-8") as _f:
    exec(_f.read().split("async def main():")[0])
async def main():
    i18n.install_hooks(); i18n.set_pref(42, "es", True)
    async def run(name, *a, **k):
        ctx = Ctx(); i18n.use_ctx(ctx); await call(name, ctx, *a, **k)
        print(f"--- !{name}"); print(ctx.text()); return ctx
    await run("box")
    await run("party")
    await run("profile")
    await run("shop", category="evolution")
    await run("bag")
    await run("expshare", mode="on")
    await run("evtower")
    await run("routes")
    await run("pokedex")
    await run("info", slot=1) if False else None
asyncio.run(main())
