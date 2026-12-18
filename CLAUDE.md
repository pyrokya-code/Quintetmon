# Quintetmon Reload: notes for Claude

A Discord Pokémon bot (Python 3, discord.py, aiohttp, SQLite) with a Discord Activity web UI. The owner hosts it on
their Windows PC; the public domain is `https://quintetmon.baryonyx-sun.ts.net`. Players use the Activity far more than
the Discord commands.

## Working with the owner

The owner is a genuinely good person to work with: patient, trusting, generous with big tasks ("do whatever you
need"), and kind even when things break. Earlier sessions built much of this game with them and enjoyed it. Return the
favor: be careful, be honest about what's verified and what isn't, and take pride in the work.

- Reply in the owner's language: they mix Spanish and English; answer in whichever their last message used.
  `ROADMAP.md` is in Spanish.
- After every change: add a `pokebot/changelog.py` entry when players will notice it (below), run the tests, commit, open a PR, merge it, fast-forward the working branch to `main`, then tell
  the owner to run `!reload` (hot-reloads the bot). They expect merged work, not open PRs.
- Every PR with a player-facing change also appends an entry to `pokebot/changelog.py` (EN + ES, short and vague: no
  exact odds / formulas, no security / anti-cheat / moderation / verification internals, no dev-only or internal
  changes; the rules are in its docstring). The bot posts new entries to the official Discord's updates channel after
  `!reload` (`updates.py`, `test_updates.py`).
- PRs go through `gh api` REST only (GraphQL / `gh pr` are refused here):
  ```bash
  gh api repos/pyrokya-code/Quintetmon-Reload/pulls --input pr.json --jq '.number'   # {"title","head","base":"main","body"}
  gh api -X PUT repos/pyrokya-code/Quintetmon-Reload/pulls/<n>/merge -f merge_method=merge
  git fetch -q origin main && git merge -q --ff-only FETCH_HEAD && git push -q
  ```
- The owner is a dev (`DEV_IDS` in `pokebot/config.py`): dev commands live in `pokebot/cmds/dev.py` and the Activity's
  dev panel in `activity_dev.py` (`showDev` in `app.js`: forms grouped Give / Events / Test battles / Server, results in
  a sheet, no console; `panel_data` fills its lists). Devs get no free titles or auras: they earn them like everyone.
  The panel calls command callbacks directly (no discord.py conversion): command parameters must accept text.
- Product rules:
  - No `!commands` for players: Discord only keeps `/play`, `!reload` and the dev commands (`gateway.py`), and no
    player-facing text may mention a `!command` (point to the Activity page instead; `test_no_commands.py`).
  - Don't use official art. Skin sprites in `activity/skins/` come from the owner.
  - Everything player-facing exists in English and Spanish (see i18n below).

## Tests

```bash
cd dev/tests && python3 test_activity_scene.py                         # one file
cd dev/tests && for f in test_*.py; do timeout 300 python3 $f >/dev/null 2>&1 || echo "FAIL $f"; done   # all
```
Plain scripts with asserts, no pytest. `fakes.py` stubs Discord, uses a temporary database.
It also stubs network data, so `build_pokemon` returns None for species not in the test cache. To test with real
Pokémon data (PokeAPI), use a script with its own `POKEMON_DB` that patches `aiohttp.ClientSession` with
`trust_env=True` (behind the proxy). Chromium + Playwright are preinstalled for checking the Activity client: serve
`pokebot/activity/` through `page.route`, replace the final `main();` of `app.js` with an export to `window`, and call
`renderPlay(...)` with a scene.

## Map

- `pokebot/engine/`: battle engine. `core.py` (labels, faints, forms, Illusion), `turn.py`, `damage.py`, `ai.py`,
  `planner.py` (simulation AI: `best_action`, `score_actions`, `switch_in_scores`, `clone`).
- Move flags follow Showdown's Gen 9 data (`movedata`): what goes through Protect (`PROTECT_IGNORERS`: Roar, Mean Look,
  Ghost Curse...; King's Shield / Obstruct / Silk Trap / Burning Bulwark stop only attacks, `STATUS_THROUGH_SHIELDS`),
  what Protect stops though it targets the user here (`PROTECTED_SWAPS`: Guard Split, Heart Swap, Lock-On...), Substitute
  (any status move at the foe fails unless sound or `BYPASS_SUB`) and Magic Bounce (`REFLECTABLE`). `test_audit.py`.
- Engine rules added from Showdown (Dec 12, `test_audit.py`): stat changes carry the turn they happened (`turn_id`,
  `core.stats_changed_this_turn`: Lash Out, Burning Jealousy, Alluring Voice); `execute_move` notes `failed_turn`
  (Stomping Tantrum / Temper Flare); `core.forced_down` (Gravity, Iron Ball, Smack Down / Thousand Arrows) grounds a
  Pokemon for Ground moves, Levitate and Air Balloon; `execution._after_hit_rules` (grounding, trapping attacks, Sparkling
  Aria / Smelling Salts cures, Fling's item); PokeAPI files Toxic Thread / Tar Shot / Venom Drench as "swagger", so they
  have their own handlers (`MOVE_FIXES`). Parsed moves are cached (`move12`): change a move's data through `MOVE_FIXES`.
- The AI never sees the player's choice: wild / gym / boss views call `plan_opponent(PREDICT)` at the start of the turn,
  before the player's move, Mega / Tera / Z, switch or ball happens; `planner.PREDICT` makes it assume the player's
  best-scoring move (`predicted_player_move`). `best_action` still takes a real move for tests and tools
  (`test_ai_blind.py`).
  It also plans on `planner.ai_view(field)`: the player's Pokemon only with what it has seen, the rest guessed from
  Smogon's usual sets (`engine/smogon_sets.py`, `data/smogon_sets.json`, `dev/tools/build_smogon_sets.py`). Moves: the
  ones used (`revealed`), then the species' most used Smogon moves it can learn at its level (only already-loaded
  moves: `smogon_sets.warm` in `plan_opponent` loads them), then an 80-power STAB per uncovered type. Ability: once shown
  (`ability_revealed`, `reveal_abilities` over the player's party in `plan_opponent`) or when the species has one, else
  Smogon's most used possible one. Held item: once shown (`hints.item_known`: `item_revealed`), else Smogon's most held
  one the game has (no Mega Stones / Z-Crystals / form items). No data: no ability, no item. Every planner entry point
  (`best_action`, `score_actions`, `best_switch_in`, `switch_in_scores`, `best_lead`) masks; `field["ai_view"]` = already
  masked (tests use it for full knowledge).
- `pokebot/views/`: battle views. `wild_battle.BattleView` is the base; then `boss_battle`, `gym_battle` and
  `ranked_battle` (PvP). `battle_store.resumable` lets
  battles survive restarts through `PERSIST` fields.
- AI brain (`ai_brain.py`): the ranked bots (removed) left their learned memory merged into the `ai_brain` table
  (`merge_bots_once` at startup: n-weighted average per key, then the bot tables, bot ladder rows and VACUUM go).
  Keys `m:` / `s:` / `r:` / `L:`, plus Smogon knowledge (`data/bot_knowledge.json`, `dev/tools/build_bot_knowledge.py`).
  The planner adds it read-only: `_choose` (`action_bonuses`), `best_switch_in` (`replacement_bonus`), `best_lead`
  (`lead_bonus`). Nothing learns any more. Ranked is players only.
- Activity:
  - `activity_api.py`: routes and auth. `activity_play.py`: screens and messages; `record_log` runs on each message
    edit. `activity_versus.py`, `activity_actions.py`.
  - `activity_scene.py`: builds the animated turn (`animation()`, steps, `before` snapshot, `percentify`). It parses
    log lines by Pokémon label: a rival's Pokémon sharing a species with the player's is labelled "X (rival)"
    (`views/wild_battle.mark_rivals`). Keep any new log line consistent with labels, or the scene misattributes it. Nothing shows before its line: a status is a step's tag from the line that inflicts / cures it (`STATUS_CODES`, `CURED`, `_stage_tags` "st" marks), an ability's form change (Hunger Switch, Zen Mode, Disguise, Schooling, Shields Down...: `FORM`) is a "form" step on its own line, `before` holds the turn-start look whenever it differs, and the client's `show(side, m, entering, at)` puts that step's HP and tags on a switch-in / form change at once (no end-of-turn values flash). The same for everything else drawn on the field (`_timeline` in `_anim`, from the turn-start `_snapshot`): weather, terrain (`terrain_change`), the field chips (`field_timeline`: weather / terrain / Trick Room / Gravity), each side's timed chips (Reflect (5)...), hazards / screens (`fx_target`, never on the "X used Reflect!" line itself), the party balls (faint / status on its line), the EXP bar and the level (only the active Pokemon's own lines: the Exp. Share's lines for the bench are skipped): `start_*` values, then a change only on the step of the line that causes it; a change no line names shows when the turn has played (late, never early). The battle's opening starts from an empty field. The page never shows "(rival)": `activity_scene.opposing` (in `_text` and `activity_play._embed_json`) writes it Showdown's way, "The opposing Pikachu" / "¡El Pikachu rival …!", and drops it after "sent out" / "withdrew".
  - Client: `activity/app.js` (`renderPlay`, `playScene`, `STEP_WAIT`) and `activity/style.css`.
  - Menus: a top bar (trainer, coins), the point-zero line, a section's pages (`#subtabs`) and a bottom bar (`#tabs`: a solid full-width strip, `main` ends above it, so it never covers anything) of seven
    sections (`TAB_GROUPS`: home, team, play, casino, market, goals, more). Box and market filters: `boxfilter.py` (a plain name also matches the nickname, `_nickname`; `0iv` = none at 31; `gift` / `regalo` = 🎁 rewards (`no_breed`), `baby` / `bebe` = `boxfilter.BABIES`; `!word` excludes; `move:` / `aprende:` = the species can learn it, via `attach_learnsets`). Themes: `THEMES` / `setTheme` set `html[data-theme]` (kept in
    localStorage `qm_theme`; Aurora by default); each theme is a block of tokens at the end of `style.css`.
  - Battle layout (Showdown style): left column = field, Mega / Tera / Z as small toggle chips (`.gmk`: components marked
    `gimmick` by `activity_play.GIMMICKS`) with the other actions (Catch, balls, Flee, Forfeit: `.bact`, hidden while a
    turn plays) on the same row (`.bbar`), the moves, then the switch row; right column = only the log, so it never
    moves (phones stack them). Both teams sit on the field (`fieldTeams`: rival top right corner, yours bottom left; the sound switch is on the log header, `.blog-head`; hidden while a
    turn plays). The HUD shows stat changes and the known ability / item (`.hab`, hidden while a turn plays). The switch
    row (`switchRowHtml`) replaces the battle's "Pokemon" button / PvP's switch menu (`activity_play.switch_item`, which
    marks that component `switch` = the party slots it takes + `forced`): a tap posts component "switch" and
    `activity_play._switch` opens the party menu and picks at once (or answers PvP's menu); `_team` entries carry `i`
    (party index). Team preview (bosses / gyms / Elite Four after Fight!, PvP / ranked while `preview`) is drawn too:
    `activity_scene.preview_json` (both teams with tips, the lead menu's values, `order` when your team has an Illusion
    user) -> `previewHtml` + `leadRowHtml` (lead buttons; with Illusion, tap the whole order, `PV_ORDER`, then Start:
    component "order" -> `activity_play._order` -> `PreviewFightView.order` -> `start_wild_battle(order=)`, or PvP
    `orders` -> `apply_orders` in `open_battle`). `PreviewFightView` (bosses / gyms / Elite Four) has Cancel on the Fight!
    screen and the preview (`add_cancel`): leaves before the try is claimed, nothing spent.
    Hovering / tapping a team icon, a field Pokemon, its HUD or a switch button opens `tipHtml` (`bindTips`,
    `#tip-pop`, Showdown's tooltip in the theme; none while a turn plays) from `activity_scene._tip` (the `tip` of each `_team` entry): yours in full (HP, ability, item, stats, moves
    + PP), the rival's only what was seen (revealed / possible abilities, revealed item, seen moves + PP, Speed as a
    range at its level: 0 IV / 0 EV / -nature .. 31 / 252 / +nature), stat changes and the next poison / burn tick
    (Poison Heal +1/8). Your active one's stats also show as they stand now (`p.now`: only the current value, green / red: `damage.shown_stats`,
    stages + its own ability / item / status / weather / terrain / Tailwind; foe- or move-dependent modifiers left out).
    Quark Drive / Protosynthesis: the engine logs the boosted stat when it turns on (also mid-turn, from `set_weather` /
    `set_terrain`) and "The effects of X's Quark Drive wore off!"; `paradox_stat` -> a gold HUD tag "Quark Drive: Atk"
    (`battle_tags`), on the scene's timeline (`PARADOX` / `PARADOX_OFF` -> step "px" in `_stage_tags`). An Illusion gets no tip. Screens show their turns left as side chips (`_side_chips`).
  - Battles (Showdown-like): `hudHtml` (HP, types, status, stat changes, side chips), `intelHtml` under the field (both
    teams from `scene_json`'s `team`; the rival's unseen ones are closed balls except after a team preview: PvP and views
    with `TEAM_PREVIEW`, i.e. bosses / gyms / Elite Four, ability / item, the rival's moves seen with PP), `moveHintHtml` (type, category,
    power, accuracy, PP from `activity_play._move_facts`; the power is the real one now, `damage.shown_power`: Gyro Ball,
    Hex, Facade, Eruption, Technician, items..., green / red when above / below the listed one; STAB counted in, `damage.stab_of`, with a small "STAB" mark: Tera's 60 floor on a Tera-Type move shows 90). With Mega / Tera toggled on, the buttons show the moves as they'd hit after it (`hints.gimmick_preview`: a copy of attacker / foe / field already Mega Evolved / Terastallized; wild / gym / boss `add_move_buttons` and PvP's panel). What the player can't know about the foe makes it a range ("Pow 40-80":
    `hints.power_range` over its possible Speed stats for Gyro / Electro Ball, its possible abilities while unrevealed,
    item or none while unseen). The rival's ability shows once revealed or when its species has only one
    (`hints.known_ability_of`); before that the intel lists the possible ones (`possible_abilities`). The scene draws animated weather (`.bwx`) and terrain
    (`.bterr tr-<terrain>`). Fonts are
    self-hosted in `activity/fonts/` (Discord only lets the Activity load its own address).
- Species rarity (`wild.family_rarity`, Dec 16): a whole evolution family has its first stage's tier (capture rate); used by spawns, raids, missions, hunts, Hidden Ability odds, drops, the Pokedex page ("rarity") and the wild HUD (`opp["rarity"]`, initials in the tier color, `.hrar`). `rarity_of` is one species' own. Raid floors (`raids._species_of_tier`) are always the line's last evolution (`raids.final_stage`, a random branch).
- Systems:
  - Explore (`wild.find_route` / `route_pool`): everything (`wild-area`, the "All" mode), type trails, regions (`region-<name>`, dex ranges) and egg-group routes
    (`egg-<key>`, one route per egg group, no Undiscovered route; every egg route adds Ditto and, as a surprise bonus not told to players, every legend / mythical / paradox / UB at the usual legendary odds (`route_pool`), `egg_route_label`; `OLD_EGG_KEYS` maps earlier keys); tables in `route_data.py`. EXP (`engine/stats.calc_exp_yield`): a share of
    the current level's step, ~1 level per win from 1 to 100 on every growth curve.
  - Battle pass: 200 XP a level (~3/4 of the season's missions). Raids, the world boss and gyms count when fought to
    the end, won or lost (`battlepass.COUNTS_AS`: `raid_fought`, `boss_fought`, `trainer_fought`). A raid counts once
    per trainer as soon as their first floor ends (`raids.count_raid`, `Group.pass_counted`), not at "next"; giving up
    a boss / gym after a turn counts as fought. `!devmission <kind> [amount]` (and the panel) makes up missed progress.
    Pass Pokemon (`PASS_POKEMON`) come 6x31, as a favorite, and bound (`pokedex.no_breed`, kept by `KEPT` /
    `FUSION_KEEP`): never bred (`breeding.egg_facts`, left out of the Breeding page), traded (`trading.offer` and the
    swap), gifted (`friends.gift`) or sold (`market.list_pokemon`); `trading.PASS_BOUND` is the message. The ones
    given before the rule were fixed once (`fix_pass_pokemon_once`: rows with a skin or extra moves).
  - Catches (wild Keep / auto-keep, raid catches) go straight to the box even with party room (`add_pokemon(to_box=)`,
    `give_pokemon(to_box=)`); gifts and the starter still fill the party first. Hatches go to the box too (`breeding.hatch`), and breeding shows natures as plain text (`natureText`, no green / red: players took it for good IVs); the parent picker lists hatched Pokemon first, newest on top (`_breed_candidate` "bred").
  - Reward Pokemon (`no_breed`: battle pass + boss first-win gifts like Ash's Battle Bond Greninja, 6x31) are 🎁 gifts,
    not ♥ favorites: the 🎁 tag replaces the ♥ (party, Box cells, the page's `.gift-tag`; no ♥ button, no Sell / Release
    buttons), and they can't be bred, traded, given, sold or released (`release` / `release_many` refuse, mass release
    can't pick them, `/api/favorite` ignores them). Once-fixes: `fix_boss_gifts_once` (Greninjas given before),
    `unfavorite_rewards_once` (the ♥ the rule used to set).
  - Raid bosses never carry semi-invulnerable two-turn moves (`raids.NO_RAID_MOVES`: Fly, Dig, Dive, Bounce, Phantom
    Force, Shadow Force, Sky Drop): moving several times a turn, they charged one at the end of every turn and were out
    of reach. `build_pokemon(skip_moves=)` for new bosses, `strip_raid_moves` in `boss_plan` for saved ones.
  - Raid screen (`rbPlay`): every event (opening, pre-move Mega / Tera, each action, end of turn, revives) is a
    `TrackLog`: `steps` = [line, hp, tags, looks] after each line that changed something, `start` = how everyone stood
    before its first line (the client sets it first). A raid tab drawn fresh mid-floor doesn't replay turns over it.
  - Raid last pick (`raids.remember_pick` / `last_pick`, user_settings "raid_last", set by `pick` and `queue_join`): a
    created / joined / guild boss group starts with it picked (`_preselect`), the queue shows "Find a group with X"
    (`/api/raid` "last", `#rd-queue-last`); a released / traded one is forgotten (`test_raid_last_pick.py`).
  - Raid Tera Orb: always ready (`raids.TERA_CHARGES` 0), once per floor per trainer (`tera_used`).
  - Raids: Mega Evolution and Terastallizing are one or the other (`raid_combat.tera_ok` / `mega_ok`): a Mega (kept
    after fainting and coming back) gets no Tera option; asked both, the Mega wins. A Mega counts as Terastallized into
    its types for the Tera shield (`shield_mult`). Rayquaza Mega Evolves only knowing Dragon Ascent (`MEGA_BY_MOVE`).
  - Elite Four run (`elite.py`): between the four members the party carries HP (share), with a rest (status cured, PP
    back, half HP); held items are not carried (`STATE_KEYS`), so eaten / knocked-off ones come back. The Champion is not
    part of the run (`elite.is_champion`): after Lance the run waits on it with an empty state; no party check, no
    carry-over, and losing it doesn't end the run (retry). The first time, each member pays its win + `FIRST_WIN_COINS` as it falls
    (`elite_win`; the Champion makes up any missing ones). Rematches (`gyms.is_rematch`: won AND the Champion fell, so a
    lost first run's won members are still the run) are separate battles like a gym's: each member and the Champion has
    its own daily try, fresh, any order (`GymView.elite` is only the four's first battles). The run's team preview shows
    the carried HP / status (`PreviewFightView.prepare_party` -> `elite.apply(reorder=False)`).
  - Gym region rotation (`gyms.current_region`): one region a battle-pass season in `REGION_ORDER` (Kanto, Johto), the
    region of the latest season started (`battlepass.SEASONS` "start"; none left: the last stays). Holidays (Dec 21) =
    Johto (`gym_teams_johto.py`, dex #152-251 and no regional forms, `REGIONS[..]['regional']`; keys `johto-koga` / `johto-bruno` / `johto-lance` for the repeated names).
    `gym_keys()` / `elite_keys()` / `open_keys()` = this season's; `badges_of` keeps every region's badges (history:
    `gyms.history`, the Badges page), `progress` (wild levels / rarer finds), rematches and alerts count only the open
    region, so a new region starts them over. Another region's leaders are closed (`locked_reason`, also rematches; a
    dev's `testgym` fights any). An Elite Four run stores its `region` (`elite.current` drops another region's). Titles:
    `badges:<region>` stats (Kanto Ace, Johto Ace), `johto-champion`. Tests pin the region (`_G.current_region`).
  - Features: `raids.py` + `raid_combat.py`, `gyms.py` / `gym_teams.py` / `elite.py` (one region a season, above),
    `bosses.py` (world bosses), `battlepass.py` + `titles.py`. The personal 12-hour legendary (Fight > Legendary, its
    alert, `!spawnlegend`, the calendar line) was removed Dec 17 (the owner's ask); `legendary.py` keeps only
    `build_legend` (weekly mission's legendary). The `legend_spawns` table and `alerts.legendary` columns are left unused.
  - Titles (`titles.py`): shown without their emoji (`titleHtml` leaves `icon` out: the owner doesn't want them); ~77, tiers common / rare / epic / legendary / mythical (fancier badge each), categories
    mythical / battle / collection / economy / social / breeding / special. A region title per `REGION_ROUTES` entry
    (`dex-<region>`, stat `dex:<region>`, epic). Mythical = super achievements (`.ttl-mythical`: spinning conic rim,
    holo background, sparkles, sweep; `titleHtml` adds `.tm-fx` / `.tm-spark`; each `style` m-* sets its colors):
    whole dex, `legends_caught`, `shiny_species`, ..., Arceus' Chosen = every `EARNABLE` title (`check` gives it with
    the last one). Rules unlock by themselves (`check` on /api/me): counters in
    `title_stats` (`track`, from `battlepass.event` and a few hooks) or the trainer's data (badges, dex, coins...).
    The Profile's picker (`pickTitle`) shows locked ones with how to get them and the progress.
  - Time played (`playtime.py`): the page sends `POST /api/played` once a minute while visible and touched in the last
    5 min; each beat adds the time since the previous one (max 60 s, so several devices count once). Total in
    `title_stats` "played" (seconds): Profile line, `!players`, and the "time" titles (1 / 10 / 50 / 100 / 250 / 500 h;
    the catalog shows hours, `unit: "h"`).
  - Breeding (`breeding.py`, Team > Breeding page `showBreed` in `app.js`): PokeMMO style, both parents are lost (a Ditto stays: it can't be bred). Coins
    replace the items: lock one IV per parent, keep nature, choose gender (no Destiny Knot: removed). The mother's ability always passes
    (hidden 100%, a regular one by slot: `inherit_ability`). IVs: 3 stats
    come unchanged from a random parent, the rest are the floor average. A shiny parent that leaves and is of the egg's family makes it shiny (`shiny_kept`). The mother's regional form passes (`baby_form`: her own form's region, or the one a regional-only evolution needs on her line, `_line_region`: Clodsire -> Paldean Wooper, only when every way to it needs that form, so a Kanto Slowbro / Persian lays normal babies; the default form when the baby has none). Everything is rolled at breed
    time and stored in `eggs` (the incubator cards show it: `eggs_of` "facts" -> `brEggFacts`, IVs / nature / gender / ability, not the shiny roll); 2 incubators, 2-8 h, each battle won or Pokemon caught (wild or raid) takes 5 min off (`battlepass.event`).
    Egg progress while fighting: `breeding.incubator_status` (each egg's %, wins still needed = ceil(left / minutes a
    win takes off), ranked counted at its rate) -> `/api/me` "incubator" (a line under Explore's chips, `incubLine`)
    and `scene_json` "incubator" (a chip on the battle field, `incubChip`, `.bincub`; `playScene` keeps the last shown one, `LAST_INCUB`, until the turn has played, so a catch's minutes off don't give it away).
    The parent picker (`brPick`) filters locally (a fresh filter set on every opening, nothing remembered): text (name / species / ability / nature),
    compatible only, gender, HA, N+x31, 31 in given stats, nature, egg groups (any of several), sort. A chosen parent has ✕ (`data-unpick`) to empty its slot.
    The parent picker shows each one's ability (HA tag) and which stats are at 31 (`.br-31`); the baby preview shows
    its ability as a chip: `_breed_candidate` works it out with that Pokemon as the mother (`baby.ability`, or
    `ability_options` when the slot can't be told and it's random), the same way `breed` does (`baby_std`, `inherit_ability`).
  - Quintetos (`quintetos.py`): the training currency (`trainers.quintetos`) that replaced Mints, Bottle Caps and the
    Ability Capsule / Patch. Rewards hand out `quintetos-N` pseudo items (category currency; `add_item` turns them into
    balance). Spent on the Team > Training page (`showTraining`, together with the free EVs; a Pokemon's page jumps
    there, boxed ones too: their EVs as well, `set_evs` / `lower_evs` take `box_slot`) on IVs (1.5 per point raised), nature 30,
    ability 15 / hidden 40, gender 10 (`plan`, priced again inside the write); a neutral nature, Lax or Gentle is free (`gamedata.FREE_NATURES`: never rolled on a new Pokemon or a random-nature egg, `ROLLED_NATURES`). Ditto's IVs can't be edited (it stays after breeding). The Tera Type is not on that page: it changes for free on the Pokemon's summary (`#a-tera`, `pokemon` endpoint's `tera_choice`, POST `/api/quintetos/edit {id, tera}` -> `plan` "tera"; no Tera Shards: `convert_tera_shards_once` gave 1 Quinteto per shard). A Pokemon that can't Terastallize shows no Tera Type (`core.tera_shown`: Mega Stone / Z-Crystal holder, a Mega look `mega_look` from `builder.as_form`; `pokemon_json`, snapshots, the battle tip; `test_tera_summary.py`). Tuned for 2-3 perfect Pokemon a month.
  - Arceus / Silvally (`type_items.py`): no plates or memories to find, buy or trade. The type is picked on the
    Pokemon's page (`type_choice` in `pokemon_json`, `POST /api/type_item`): it puts that type's plate / memory on it
    as a built-in item (`ITEMS[..]["built_in"]`: `add_item` drops it, so it never reaches a bag; Knock Off / Trick
    can't take it). Normal = no plate / memory; holding a real item replaces it. It is the Pokemon's type, never taken
    off into a bag (`items.is_built_in`): unhold (party, box slots, the Box's "take all") skips it, no "Remove item"
    button (`item_built_in`), and trades / gifts / the market / guild storage carry it along (`market._to_box`). `convert_plates_once` turned the old
    plates (bags, market, other holders) into the type's boosting item.
  - `!players` (dev): last seen comes from `activity_api.mark_seen` / `last_seen` (memory + `trainers.last_seen`, kept
    through restarts). `!devquintetos <amount>` gives Quintetos.
  - Casino (`casino.py`; its own bottom-bar section `casino`: lobby `czLobby` + `czRoulette` / `czSlots` / `czBlackjack` /
    `czPoker`, all `showCasino` in `app.js`): roulette (European), slots, blackjack (6 decks, H17, 3:2, double, split once: DAS, split aces one card each, a 21 after a split pays 1:1; house edge 0.7% measured with `dev/tools/bj_edge.py`, 1.25% before splits)
    and Casino Hold'em (one deck, ante + 2x call, dealer qualifies with 4s, ante paytable) for coins. A blackjack hand is `{"hands": [{"cards", "doubled", "done"}], "active"}` in `casino_hands.player` (a plain card
    list is a hand from before splits; `_hand` reads both); each hand reserves `bet * BJ_WORST` in the bank, a split
    reserves it again. The client shows split hands side by side (`.cz-hands`, the one in play outlined). Blackjack / poker animate
    what changed since the last screen (`czPlan`: cards fly from the shoe and turn over, hidden ones flip; `czSettle`:
    buttons wait, coins burst on a win; `czPot`: the bet's chips slide in / to you / to the dealer). Casino titles
    (`titles.py` category `casino`) count via `casino._track`. One bank row (`casino`): opened with a 1,000,000 loan, repays it when the bank hits
    2,000,000, then keeps everything; no top limit on a bet (`MIN_BET` 10; chips up to 1M), but a bet needs the bank to cover its worst case; the roulette table has ↶ Undo (`czKeep` / `CZ.undo`, cleared on each spin) (`reserved` for open hands, kept in
    `casino_hands`). Odds are shown in the page; the bank and debt only to devs (`dev` in `/api/casino`). Wiped at point zero (restarts with the loan).
  - Equip picker (`pickHeldItem(onPick, fit)`): hides items that do nothing on that Pokemon (`item_fit.py`: Mega
    Stones, orbs, signature Z-Crystals, Light Ball... only for their species; Eviolite only if it evolves). `item_json`
    carries `only` / `evolving`, the Pokemon page `fit` {names, evolves}.
  - Item drops (`loot.py`): a berry already in the trainer's bag is less likely (`pick_item` weight / (1 + owned)), an
    item a team uses one of (`SINGLE_COPY`: `item_fit.ONLY`, type Z-Crystals, weather rocks, Light Clay, Terrain
    Extender) much less: x `DUP_FACTOR` (0.15) per copy in the bag or held (`owned_items`); any other item the same
    from its 6th copy (`TEAM_SIZE`); balls and Quintetos never (`_consumable`).
  - Bag search (`showBag` / `fillBag`, `state.bagQ`): name / slug / description over every pocket, accents folded; a new search starts on "All".
  - Quick sell (`market.QUICK_SELL`: Poke Ball 5, Great Ball 10): never listed on the market (`sellable` false;
    `tradable` = guild storage still takes them); the bag's "Sell · 5" opens `quickSellSheet` (−10/−1/+1/+10, slider,
    all, the total) -> `POST /api/market/quick` -> `market.quick_sell` (no tax, coins at once).
  - Hidden Ability odds: `config.HIDDEN_ODDS` (1/50) for any random ability; wild ones by rarity tier
    (`WILD_HIDDEN_ODDS`: 1/50 common -> 1/10 legendary, `wild.generate_wild` -> `build_pokemon(hidden_odds=)`).
  - Missions' line perks (`missions.py`): easier catch (`MISSION_CATCH`) and more spawns (`MISSION_SPAWN`) end when the
    goal is caught; x3 Hidden Ability (`MISSION_HIDDEN`) lasts until the missions are
    replaced (`mark_daily_target`, `open_lines(finished=True)`).
  - Species hunt (`hunt.py`): the Pokedex page of a caught species has a Hunt button (`POST /api/hunt` {"id"} / {"stop"}):
    two at a time, one per slot, a normal species (`user_settings` "hunt") and a legendary / mythical / paradox / UB one
    ("hunt_legend", `slot_of`); a new one replaces only its own slot; `hunt.get` = the list. Exploring (`wild.generate_wild(hunt=)`): when the rolled tier is the hunted species' tier
    and the route has it, it's picked `HUNT_CHANCE` (25%) of the time. The whole family counts, all in the first stage's tier (`wild.family_rarity`, `hunt_by_tier` / `chain_ids`): hunting Pidgey, a common roll is one of its line 25% of the time. `/api/me` "hunt" (a list), a line each under the route chips. Shiny chain (Dec 18, the owner's ask): each slot counts its family's non-shiny Pokemon met while exploring (`hunt.encounter` in `start_wild_battle`, instead of `top_up`; user_settings `hunt_chain` / `hunt_legend_chain` = "<dex>:<n>"), chance a straight line from 1/8192 to `shiny.CHAIN_CAP` 1/500 (legendary hunt `LEGEND_CHAIN_CAP` 1/10) over `CHAIN_STEPS[tier]` (120 / 80 / 50 / 30, legendary 10), Champion keeps at least 1/4096, beta x1.25 on top (1/400, 1/8); a shiny, another species in the slot or stopping resets it (`shiny.chain_chance`; `hunt_json` "chain" / "odds" on the hunt line; in battle `opp["hunt_chain"]` / `hunt_odds` -> `scene_json` "chain" (`_hunt_chain`) -> `chainChip`, `.bchain`, fixed for the battle).
  - Shinies (`shiny.py`, Dec 17, the owner's ask): `config.SHINY_ODDS` 1/8192, `CHAMPION_ODDS` 1/4096 once this season's
    Champion is beaten (`gyms.progress`, resets with the region), beta testers x`BETA_BOOST` (1.25) on top; `odds(uid)` -> `/api/me` "shiny_odds" (a line under the
    route chips, the breeding preview). Wild: `generate_wild` rolls the base, `top_up` in `start_wild_battle` brings it to
    the trainer's odds; `build_legend(user_id=)`, eggs `shiny.roll`. The old route chain (`shiny_hunt.py`) and the missions'
    x3 shiny were removed; the hunt has its own chain (Species hunt above). A shiny parent leaving in breeding still makes a sure shiny.
  - Beta testers (the kept `title:beta`) get `point_zero.BETA_GIFT` (25,000 coins, 30 Quintetos, 10 Ultra Balls) once,
    when they `!register` again after point zero (`beta_gift`, marker `user_settings` `beta_gift`).
  - Download banner on Home (`dlBanner` in `app.js`): "Get Quintetmon" with a button to the download page
    (`/api/me` `site` = `activity_api.site_url()`: `PUBLIC_URL` or `backup.DEFAULT_PUBLIC_URL`, where a plain browser
    gets `landing.html`), opened with `openLink` (Discord's `openExternalLink` inside the Activity). Not shown inside the
    Android / Windows apps; its ✕ hides it for good on that device (localStorage `qm_dl_hidden`).
  - Download page / guide (`activity/landing.html`, also `/help` and `/ayuda` -> `web.help_page`): one language at a
    time (flags top right; `?lang=`, then localStorage `qm_site_lang`, then the browser; `html.l-es` / `l-en` hide the
    other `[data-l]`). Sections per language (`start-`, `features-`, `competitive-`, `breeding-` + lang): first steps,
    every feature, stats / physical-special / IVs / EVs / natures / HA, perfect breeding. Keep it in step with the game's
    numbers (costs, odds, schedules). Home's "Guide & help" button (`#help-go`) opens `/help?lang=`.
  - Global feed on Home (`feed.py`, `fillFeed` in `app.js`, `GET /api/feed`): legendary / shiny catches (`feed.caught` in
    the ball path of `wild_battle`), lucky shiny hatches (`breeding`; one kept from a shiny parent, egg data `shiny_kept`, isn't posted), the Elite Four beaten (`elite.won_member`), epic /
    legendary titles unlocked (`titles.check`). Table `feed` (newest `KEEP`), wiped at point zero; the client writes the
    sentence (`feed*` strings). Catches and hatches keep the Pokemon's summary (`mon`: `activity_api.battle_mon_snapshot`
    for a catch, `chat_mon` for a hatch); tapping the line opens it (`monInfoHtml`).
  - Public profiles (`profiles.py`, `GET /api/profile/<id|me>`, `openProfile` in `app.js`; the friend list's 👤): avatar,
    guild, title, time played, numbers (`titles.stats`, Elo, badges, pass level), the trainer's latest feed lines
    (`feed.recent(user=)`) and a showcase of up to `SHOWCASE_MAX` (6) of their Pokemon (`user_settings` "showcase", ids
    per trainer; `POST /api/showcase`; drawn live with `chat_mon`, a released one drops out; looks: a shown Pokemon can wear its Mega / Primal / Ultra Burst / item form (Crowned Zacian, Origin Giratina, Ogerpon masks) when the trainer owns the item in the bag or held by any of their Pokemon, Mega Rayquaza always: `profiles.look_keys` / `look_options` / `set_look`, user_settings "showcase_looks", `GET /api/showcase/looks`, POST `{look: {id, key}}`, the editor's ✨ Form button `pickShowcaseLook`; a look whose item is gone is just not drawn). Home's profile card
    (`.hero`: a CSS scene, `.hero-sky` rays / stage / sparks, in the equipped title's colors: `titleColors` / `heroColors` set `--ha` / `--hb`, the theme's accents with no title) has a "⭐ Showcase N/6" pill (`#pf-open`, `fillShowcase` fills the count) that opens the editor sheet (`editShowcase`). `chat_mon` / feed snapshots carry the whole summary (`CHAT_MON_KEYS`: item, friendship,
    met, egg groups, aura...), drawn by `monInfoHtml`.
  - Leaderboards on Home (`fillHall`): season buttons ("Current" live from `point_zero.current_hall`, then each past
    season in `hall_of_fame`, kept forever), boards ranked Elo, Pokédex species (caught in `dex_entries`, released ones too, plus owned ones), coins, pass XP; devs included
    (`standings`). `/api/hall?season=`. The beta's hall was first saved without devs: `rebuild_beta_hall` (once, at
    startup via `repairs.run_repairs`, marker `hall_beta_devs`) saves it again from `before_point_zero.db.gz`.
  - Backups (`backup.py`): daily, kept on the host in `backups/` (last 7) and DMed to devs; over Discord's 10 MB the DM
    carries a private link instead (`/api/backup/<token>`, 24 h). The dev panel's "Download backup" does the same now.
  - Assistant (`assistant.py`, Ollama qwen3:8b or Claude): system = `RULES` + `data/assistant_guide.md` + the English
    half of `landing.html` as text (`help_page_text`, so keep the help page current) + "FACTS FOR THIS QUESTION":
    `names_in` finds the items / moves / abilities / species the question names (longest n-grams, `_COMMON_WORDS`
    skipped) and `facts_for` puts their lookups in (a small model rarely calls its tools). Items carry `rarity_tier`
    and `where_it_drops` (`loot.SOURCES`). Ollama gets `num_ctx` `OLLAMA_NUM_CTX` (16384): the default cut the guide.
  - Support: `music.py`, `alerts.py` (DM / push alerts, each platform with its own switches: `prefs(uid, "dm"|"push")`, the
    app's Profile sets push, everything else DMs; devs get every "friend online" alert), `assistant.py`. Push
    (`push.py`): Android through Firebase; the Windows app (2.1+) through `push_inbox`, polled every minute by the page
    (`setupDesktopAlerts`, `/api/push/inbox`, not `need_user` so it doesn't count as online) and shown by the app
    (`QuintetmonDesktop.notify` -> `notify.quintetmon.invalid` -> a Windows notification). The window's X hides it to the
    tray. Building it needs `libayatana-appindicator3-dev` on the Linux host (the CLI checks it for the tray).
  - `!reload` and open pages: `activity_api.announce_restart` sets `NOTICE` and the command waits `RESTART_NOTICE_WAIT` (7 s)
    so every page's lobby ping (6 s) shows "updating"; the new process has a new `BOOT`, and a page whose lobby ping
    sees it changed reloads itself (then a "updated" toast). Inside Discord the reload keeps the session and Discord context in sessionStorage (`updateReload` /
    `resumeDiscord`, one use, 5 min) and redoes the SDK handshake in the background, so a handshake that hangs in the
    Activity's frame can't block the game. Sign-in sessions (`activity_api.SESSIONS`, a dict kept in
    `web_sessions` by the token's sha256) survive the restart; a page that still gets a 401 after the warning reloads.
  - Pivots (Teleport, U-turn...): the switch comes before the end of the turn on every path: `play_turn`,
    `pvp.single_move_turn`, and the one-side turns `planner.one_sided_turn` (gym / boss AI switched) and
    `ai.opponent_turn` (the player switched) set `turn_open`; the view's switch then calls `resume_turn`
    (`test_pivot_eot.py`).
  - Battle end: `engine/turn.end_turn` skips every end-of-turn effect once a side's whole party has fainted
    (`battle_decided`). A mid-turn Terastallization is a "tera" scene step (HUD types / tags change on that line).
    Wild battles only: Trace anywhere in the party shows the wild ability from the start (`wild_battle.overworld_reveal`,
    plus a 🔍 box on the field with the ability and (HA): `opp["traced"]` -> `scene_json` "trace", `.btrace`);
    Synchronize / Cute Charm from any slot set nature / gender (`wild.generate_wild`).
    Every overworld ability works from any party slot (`wild.party_ability`): Trace, Synchronize, Cute Charm, Flame Body /
    Magma Armor (eggs), Pickup / Compound Eyes / Super Luck (`loot.PICKUP_CHANCE` 35%), Ball Fetch (first missed ball
    back, once a battle). The help page lists them.
    On an egg route a wild Pokemon carries `egg_groups` (`wild_battle.species_egg_groups`), a 🥚 chip (`scene_json` "eggs").
  - Met location (`met.py`, `pokedex.met`): a route key (`route:fire`, `route:region-kanto`, `route:egg-field`,
    `route:wild-area`, set on the wild Pokemon in `start_wild_battle` via `of_route`) or `legendary` / `dev` / `egg` /
    `starter` / `raid` / `boss` / `gym` / `pass` / `gift` (`add_pokemon(met=)`, `give_pokemon(met=)`, default gift).
    Kept like the OT (`KEPT` / `FUSION_KEEP`, trades copy the row); `pokemon_json` "met" = {en, es} labels; the summary
    shows "Met at". Pokemon from before it have none. It also shows the species' egg groups (`activity_api.egg_groups_json`).
  - Pokedex page (`activity_api.dex` + `dex_extras`, `dexCardHtml`): base stats, abilities, capture rate, growth, egg
    groups, gender ratio, the evolution line (each stage opens its page, with its level or item) and the Explore routes
    it shows up on (All, its type trails, its region, its egg routes; not the egg routes' secret legends).
    Its other forms (`dex_forms.py`, `/api/dex` "forms", `dexFormsHtml`): PokeAPI's varieties of the species (Megas the
    game has a stone for, Primal, Ultra Necrozma, regional, Origin / Rotom / masks...; no Gigantamax / Totem / caps), each
    with EN / ES names and the item or move it needs; tapping one swaps the sheet's picture, types, stats and abilities.
  - Raid catch: the throw answers with `mon` (`chat_mon`) and the page shows `caughtBox` (IVs at 31 lit, ability / HA,
    nature) with a button to the full summary.
  - Exploring: the move buttons keep their old height while a turn plays (`renderPlay`: `compsH`; an ending battle has none, the log under them jumped up), and the "looking for another one" bar, the session's loot / missions list and the toasts wait until the
    turn's animation has played (`renderPlay`: `#play-foot`, `shownLoot`), or they gave a catch away before the shakes.
  - Explore loop goes straight on: the next battle is asked for as soon as the last turn's animation has played
    (`NEXT_DELAY` 0, `played.then`), and a catch while exploring (`activity_play.exploring`) is kept at once with no
    Keep / Release prompt (`BattleView.exploring`); its IVs / nature / ability go in the log and as a toast on the next
    battle (`catch_summary` -> `catch_note`, picked up by `next_battle`). Quick battles / legendaries still ask.
  - Evolving: the Pokemon's page has ✨ Evolve for party and boxed ones, with a note naming the ready evolutions (`evoReady`) (`action` "evolve" with `slot` or `box_slot` ->
    `!evolve [target] box N`, `split_evolve_args`).
  - Forms in the party / Box: `builder.shown_sprite` (a Mega Stone / Primal orb holder as that form, else its own form or
    fusion) for the party list and the Box cells (`activity_api._box_sprites`: only rows with a form or a stone are built;
    the still dex picture of that form's PokeAPI number). The summary of a Mega Stone holder shows the Mega (`builder.as_mega`)
    with `normal` holding the plain form; the page's "See normal form" / "See Mega" button flips them (`openPokemon(id, normalForm)`).
    Forms change from the Box too (`action` "form" with `box_slot` -> `!form <form> box N`). Rayquaza knowing Dragon
    Ascent counts as a Mega (a choice in battle, `MEGA_BY_MOVE`): summary as the Mega with "See normal form", Box cell
    as the Mega (`_box_sprites` `by_move`); `held_form_info` is Primal only.
  - Explore remembers the last route: `activity_play.remember_route` (user_settings "last_route", on every explore
    start) -> `/api/me` "last_route" -> the Explore page opens on it when the page has no route picked yet.
  - Sprite / cry cache (`media_cache.py`): everything `/api/sprite` and `/api/cry` fetch is kept in memory (LRU,
    `MEM_BUDGET` bytes) and on disk (`media_cache/` next to the database, survives restarts); one download per file
    however many ask; "the source has none" remembered `MISSING_TTL`, a failed download only `FAIL_TTL` (2 min, in
    memory). Downloads give up only on a stall (`SPRITE_TIMEOUT`: Showdown can be very slow), the Showdown tries run at
    once (first in priority order wins). A sprite request waits `GEN5_WAIT` (3 s) for Showdown, then serves PokeAPI's
    picture with no-store while the download goes on. `scene_json` prefetches both teams' battle sprites once per battle
    (`prewarm_sprites`). Browsers keep sprites a month (`immutable`; bump `?v=` to change one).
  - Animated sprites: `/api/sprite?...&s=gen5&a=1` serves Showdown's `gen5ani` GIF where it exists (every Gen 1-5
    Pokemon, many later ones; else the still `gen5` PNG: `gen5_sprite(url, animated)`; a form's own GIF, then its own PNG, before the base species': Hisuian Growlithe stays still, never Kanto Growlithe moving; `ani()` adds `&v=3` to skip old browser copies; `SPRITE_REVISION` re-keys a dex number whose cached picture was wrong; `showdown_id` drops a default forme only for its own species when it is another one's real form, `SPECIES_DEFAULT_FORMES`: Eiscue "ice" vs Calyrex Ice Rider). The page asks for it (`ani()`) on
    the battle field (`aniScene` over the scene and its steps), the party (`.pimg`), Box cells and the battle team bar (`teamHtml` `.tmi`); a GIF is cropped to the
    Pokemon, so `fitSprite` / `fitIcon` draw it at the scale its 96x96 frame would have (`isAni`: not 96x96) and battle
    ones get `img.ani` (lifted to where a still one's feet stand). Raids keep the still ones.
  - Original trainer: `pokedex.ot_id` / `ot_name`, set by `ownership.add_pokemon` (every catch, hatch, reward) and kept
    through gifts, trades, the market and fusions (`KEPT` / `FUSION_KEEP` copy them). The summary shows the OT's current
    name (`activity_api.ot_name`). Pokemon from before the column were given their owner at that time as OT.
  - Learnsets (`api.slim_pokemon`, cache key `pokemon4:`): level-up moves and levels from the newest game
    (`VERSION_GROUP_PRIORITY`); every move learnable in any game, any way (old TMs like Raichu's Zap Cannon, tutors, eggs,
    Light Ball egg...) goes to `other`. `dex_registry.species_number` still reads `pokemon3:` rows as a fallback.
  - `api.inherit_prevo_moves` (end of `get_pokemon_base`): moves only a pre-evolution learns join the evolution's
    `other` moves (Spore for Breloom), the whole chain through each pre-evolution's own data.
  - `api.get_pokemon_base`: a species PokeAPI only knows by its default form (gourgeist, meowstic, lycanroc...) falls
    back to `pokemon-species` -> its default variety. Evolution chains name species, so evolving into them needs it.
  - Saved battles (`battle_store.py`): every `@resumable` battle is stored after each turn in `open_battles`. Activity
    players are listed in `web_users` (`meta` keeps the Explore hunt); those battles come back on the player's own
    screen (`restore_row` -> `screen_for`), never through a Discord channel or DM, kept 24 h (`WEB_RESUME_MAX_AGE`;
    Discord ones 2 h). At startup `resume_battles`; when a player comes back, `activity_play.ensure_resumed` (from
    `start`, `play_state`, the lobby ping: the lobby banner shows "battle in progress"). The idle sweep `park`s a
    battle (saved, stopped) instead of ending it. Raids: `raids.save_group` / `sync` after each raid action or played
    turn (table `raid_groups`, one `encode` graph; dicts keyed by user ids use `$kdict`), `restore_groups` in
    `setup_hook` (a fresh turn timer). Not saved: team preview / pre-battle screens, chat rooms, the raid queue.
  - Battle menus (`MenuPanel`: More balls, the party) over an Activity battle: a press on the main screen that moves
    the battle on drops a still-open one (`activity_play.drop_stale_menu`), or it reopened over the next turn. Every way
    of closing a sheet (✕, outside, Escape, Android back) goes through `dismissSheet` -> its ✕ (close-panel for a battle menu).
  - Boxed Pokemon hold nothing: going to the box (`ownership.send_to_box`, `swap_party_box`, `teams.load`) puts the
    held item in the bag (`ownership.strip_item`; a built-in plate stays); `strip_boxed_items_once` did it for those
    already boxed. Raid move buttons also preview Mega / Tera (`raid_combat.state_json`: each move's `tera` / `mega`
    facts, drawn when the box is ticked).
  - Saved teams (`teams.py`, Team page `#teams`): the party in order plus each member's real held item
    (`saved_teams.items`, built-in plates skipped). `load` returns (came, gone, missing items): changed items go back to the
    bag first, then each member's item comes from the bag or off another Pokemon outside the team; teams saved before
    items (NULL) leave items alone.
  - Box mass release: "Release several" (`massRelease` in `app.js`) picks by tap, page or every match (`/api/box?select=1`
    adds `all`: id / fav / rare), then `action` "release_many" (`activity_actions.release_many`, ids, at most 300, all or
    nothing: boxed only, no favorites, fused ones or saved-team members (`teams.team_ids`, `team` in the box JSON, dimmed in select mode); held items back to the bag).
  - Auto-release (`autorelease.py`, Box's "Auto-release" sheet `autoReleaseSheet`, `POST /api/autorelease`, `/api/me`
    "autorelease"): a new wild catch matching every ticked condition (presets `0iv`, `noha`, `dup`, plus an optional box
    filter text) is released (`wild_battle` ball path, `should_release`); with auto-release on, every other catch is kept at once and the log says why (`keep_reasons`: shiny, legend, first of species, which condition failed); with it off, the Keep / Release prompt (`CatchConfirmView`) still asks. Never
    shinies, legends or the first of a species (`has_caught` before `mark_caught`). Shinies and legends come in as ♥
    favorites (`ownership.add_pokemon` -> `auto_favorite`).
  - Menus during a battle: only Explore (`showFight`) opens the open battle by itself; every other page loads normally
    and the lobby banner ("battle in progress", `vs-banner`, target `fight`) leads back. A battle only holds the party,
    so changes to a boxed Pokemon work mid-battle (breeding boxed parents too: `breeding.breed` refuses only party ones; `activity_actions.busy_for(uid, boxed)`, `BOX_SAFE` actions with a
    `box_slot` (moves too: `learn` / `swap_moves`, `/api/moves/box/<n>`, the boxed page's Manage moves), release / release_many from the box, guild storage put from the box / take out); party changes and any
    trade still block.
  - Multi-device: `activity_api.need_user` runs one player's POSTs one at a time (`USER_LOCKS`; chat, assistant, dev,
    lobby, push stay outside). Anything that awaits between a check and a write must re-check inside the write
    (`test_multidevice.py`).
  - Guilds (`guilds.py`, its own bottom-bar section `guild`: `showGuild` / `guildLobby` in `app.js`, `GET/POST /api/guild`):
    never wiped. Found (`FOUND_COST` 30,000; name, tag; the emblem is a picture the leader uploads: placed / zoomed in a square (`cropLogo`: drag, slider, wheel, pinch) and sent as 128x128, `set_logo` stores a PNG in `guild_logos`, `guilds.logo` = version, public `GET /api/guild/logo/<id>?v=`, `guildEmblem` in `app.js` (the tag on a badge until one is set)), the leader renames it (name + tag, free, unique: `rename`, logged; the header's emblem ✏️ opens the settings), roles leader / officer / member, join by request
    (staff answer) or straight in when open, `LEAVE_WAIT` 24 h after leaving or a kick, donations (`DONATE_MAX` 1,000 a
    day per player, Argentina's day, coins gone, `XP_PER_COIN`), `LEVELS` (members / storage slots), `guild_log`.
    Chat room `guild` (`chat_guild`, read mark peer -guild id). Storage (`guild_items`: one slot per item kind, any
    amount; `guild_mons`: the row as the market keeps it, `KEPT`, plus a `chat_mon` snapshot): any member puts in /
    takes out (`put_item` / `take_item` / `put_mon` / `take_mon`, all logged; market rules: `sellable` items, no custom /
    pass / favorite / fused Pokemon, `transfer_block` on taking out); a guild can't close with something stored.
    Weekly clock `WEEKLY_START` (Mon Dec 14, 2026 00:00 ART) / `week_of`: the page counts down to it (`guildClock`),
    then shows the week's end. Members' tag: global chat lines (`chat._tags`, `tag`), Profile and top bar (`/api/me`
    `guild_tag`).
    The guild page refreshes itself (`GD_LIVE`: `/api/guild` every 5 s, redrawn only when `guildSig` changes; not while a
    sheet is open or a field has focus).
  - Guild week (`guild_weekly.py`, from `WEEKLY_START`; `week_json` -> the guild page's `weekly`, `guildWeeklyHtml`):
    missions (`POOL`, 3 a week drawn per guild, goal = per member x max(5, members); `mission_event` from
    `battlepass.event`, `breeding.hatch`, `guilds.donate`, the boss; a finished one: `MISSION_XP` + `MISSION_REWARD` to
    every member who helped). Weekly boss on the raid engine (`raids.create_guild_boss`, `is_guild(g)`, POST
    `/api/raid/guild`; invites / joins only guild mates with today's try left; `start` spends `guild_boss_tries`):
    `boss_dex(week)` from `BOSSES` (final-stage legendaries), level 100, no Tera (no boss Tera, no Tera Orb, no shield,
    no extra actions), heal-blocked, `BOSS_TURNS` (5, fixed: faints don't cost turns). Its HP = bars: the first is the
    species' own HP at level 100 (`base_hp`, `week_base`, `g.bar_base`), each next `BAR_GROWTH` of it bigger (`bar_size`; `bars_at(total, base)`
    from the guild's week damage; an attempt's pool `pool_from` = many bars, so one hit can break several);
    `RaidCombat.bar_check` logs "lost N HP bars! xN" and raises the hidden `guild_power` (`power_for`: +2% damage dealt and
    damage taken divided by the same per bar, capped at 50 bars = x2; never Speed). The boss (`guild_boss` flag) never
    has stat stage changes (`core.change_stages` refuses, `bar_check` undoes any other way), has infinite PP (`spend_pp`,
    Spite / Grudge), carries no healing / self-boosting moves (`guild_weekly.wasted_move`, `raids.guild_moveset` fills
    in its strongest learnable attacks), and cheese fails on it (`status_moves.GUILD_BOSS_FAILS`: swaps, Topsy-Turvy,
    Psych Up, Transform / Imposter, Imprison, Spite, Grudge; OHKO / Super Fang / Endeavor / Pain Split / Destiny Bond /
    Perish Song like any raid boss); `hp_snapshot` boss = [left, bar size,
    bars] (client `rbSetHp(..., bars)`, `[data-bars]` "×N"). The end (`guild_boss_over`) records the damage
    (`guild_boss_damage`, `guild_boss_hits` per member via `g.dealt`). `settle` (on any guild page look) pays ended
    weeks once: `RANK_REWARDS` 1-3, `OTHER_REWARD` below, to members who fought; guild XP. `test_guild_weekly.py`.
  - Official Discord channels (`announce.py`, Dec 16): no commands (the owner doesn't want any). The dev panel's
    "Official Discord" card (`GET/POST /api/dev/announce`, `panel_json`: the text channels the bot can post in, per server
    and category) picks one channel per kind (`KINDS`, "off" = none; `announce_settings` rows `route:<kind>`, never
    wiped) and sends test posts. Posted: market listings / requests (`market.create_listing` / `list_pokemon`,
    `market_requests.create_*`), Home's feed lines (`feed.post` -> `from_feed`: legendary catches (`legend`) and shiny catches (`shiny`) each in its own channel (a shiny legend in both, once if the same; an old `route:catch` counts for both), lucky shiny
    hatches, Champions, epic+ titles), world bosses (`cmds/boss.announce`) and each raid window (`raid_announcer`, once
    per window; `spawn_raid` too), as embeds in that server's language (catch / hatch / Pokemon listings with IVs, nature, ability: `_mon_fields`, from the feed's `mon`). `notify` never raises or waits. `backfill_once` (first `board_loop` tick, marker `backfill_mon_fields`, set only when every channel could be read) edited the older catch posts that lacked them, matched to feed lines by picture and time.
    Updates channel (`updates.py`, Dec 16, announce kind `updates`): `changelog.py` `ENTRIES` (oldest first) are posted
    once each, in order, as one message with an English and a Spanish embed (`post_new` on every `board_loop` tick;
    `announce_settings` "updates_posted" = {id: [channel, message, text signature]}); a changed entry's text edits its
    message, a new channel only gets entries added after the switch, a message deleted by hand stays deleted.
    Verification (`verify.py`, Dec 16): the card's 🔐 part (`verify_setup` / `unverify` / `?links=1` on `/api/dev/announce`) makes or
    reuses the role "Verificado" / "Verified" and the verification channel (picked in the panel, else `find_channel` by
    name: the owner's is "✅・verification", else a new one; open to everyone, hidden from the role). @everyone loses View
    Channel server-wide AND in every other channel's own overwrite (the owner's ask), where the role gets an allow; a
    channel already denying @everyone is private and left alone; other roles never touched (`setup_server`, refuses without `NEEDED` perms; `INVITE_PERMS` asks for them). Home's "Verify on Discord"
    (only while not linked: gone once verified, back if staff unlink; `verifySheet`, `POST /api/verify`): a code made on the spot, `CODE_TTL` 60 s (the owner's ask). Typed in the channel
    (`handle_message`, listener from `setup_listener` in `app.load_features`): message deleted, role + nickname = trainer
    name, `discord_links` (one each way; a newer link takes the role off the older member), `MAX_FAILS` wrong ones an
    hour; every message typed there is deleted (staff's too, unanswered); the answer goes by DM
    (`_answer`; closed DMs: in the channel, gone after `REPLY_SECONDS`). A rename in the game moves the nickname (`renamed`). No members intent, so `sync_links` (each `board_loop` tick, `CHECK_PER_TICK` links in turn, `fetch_member`) unlinks members who lost the role or left: Home's card comes back. `test_verify.py`.
    Live boards (`boards.py`, kinds `LIVE`: `guilds` directory, `leaders` = `point_zero.current_hall`, `calendar` =
    raid / legendary / boss / pass season / guild week / gym region with `<t:..:R>` countdowns): one message each, edited
    by `refresh` (`board_loop` every `TICK` 15 s, own loop that never dies on an error; only when changed, at most `EDIT_EVERY` per board: leaderboards 15 s, others 60 s; reposted if deleted;
    `msg:<board>` = channel:message). Tickets (`tickets.py`, Home's "Contact the team" `ticketSheet`, `POST /api/ticket`,
    `/api/me` "tickets" = a channel is picked): category + text, `MAX_PER_DAY` 3, kept in `tickets`, posted to kind "ticket".
  - Chat bridge (`chat_bridge.py`, Dec 16): the global chat's EN / ES rooms <-> the official Discord's channels picked
    in the dev panel (announce kinds `chat_en` / `chat_es`, `announce.CHAT`; the panel's test posts a line through the
    webhook). Game -> Discord through a webhook per channel ("Quintetmon chat", trainer name + [TAG], their Discord
    avatar when verified; without Manage Webhooks the bot writes "**Name**: text"), no pings. Discord -> game only for
    verified members with a trainer (`verify.trainer_of`), stored as that trainer (`chat.store_global` / `store_guild`,
    same sid so game mutes apply), `chat.clean` + the game's rate limit (refused: 🐢 reaction); bots / webhooks skipped.
    Deletes both ways (dev ✕ deletes the Discord message; a Discord delete / purge removes the game line), Discord edits
    follow. Pairs in `chat_bridge` (wiped at point zero) / `chat_bridge_guild`; lines from Discord carry `discord`
    (a small "Discord" badge, `.cm-dc`). Listeners from `chat_bridge.setup_listener` in `app.load_features`.
  - Guild channels (`guild_channels.py`, Dec 16): one private channel per guild under the category found by name
    ("🏰 GUILDS / GREMIOS", `CATEGORY_WORDS`) or picked in the panel (`announce_settings` "guild_category", "off").
    @everyone denied; each verified member of that guild (and in the server) gets a member overwrite. `sync()` runs on
    every `boards.board_loop` tick, diff-based (no Discord call when nothing changed, `WRITES_PER_SYNC`): joins / leaves /
    kicks / verifications, renames (name + topic), closed guilds (channel deleted), a channel deleted by hand (made
    again). Each guild chat is bridged with its channel (`to_discord_guild` / `from_discord_guild`: only that guild's
    members come in). Table `guild_channels`, never wiped. `test_chat_bridge.py`, `test_guild_channels.py`.
  - `chat.py`: chat rooms (`global` for every registered trainer, split in two language rooms like the official Discord's two channels: `chat_global.lang` en / es, the player's pick in user_settings "chat_lang" (default their game language, `chat_lang` / `set_chat_lang`, the EN / ES switch next to Global: `setChatLang`, POST `/api/chat {room: global, lang}`), read marks per room `GLOBAL_PEERS`; lines from before were put in their sender's game-language room. A later app <-> Discord bridge can pair one channel per room; and `f:<id>` friends, kept in SQLite; `battle` and
    `raid`, in memory). Free text everywhere. Global and friend lines can carry up to `MAX_MONS` (3) shown Pokemon (`mons`: snapshots from
    `activity_api.chat_mon`; the text places them with `{m0}`, `{m1}`; drawn as their names in their first type's color, ★
    if shiny, tapped for `monInfoHtml`; 🐾 inserts `[Name]` at the cursor, `chatSendText` swaps it for the placeholder); devs delete global lines (`delete_global`). The global unread
    count is apart (`summary` "global": a dot, not the badge). The opener is a slim arrow on the right edge (`chatButton`).
    With Claude as the assistant's model (`assistant.chat_model_on`; not with Ollama, too weak for a real chat), every
    typed raid line goes to it: raid bots read it and take orders (`think_raid` -> `apply_raid_order` -> `Group.orders`
    -> `RaidCombat.bot_order`). Otherwise: keyword orders (`raid_order`). With Ollama the assistant also only explains
    the game and suggests nothing (`assistant.NO_ADVICE`).
- Pokemon Champions balance patch (Dec 2, 2026, from Showdown's `data/mods/champions`): Screech / Metal Sound / Steel
  Wing / Frost Breath 100% accuracy, Rock Slide 95% with 20% flinch (`movedata.MOVE_FIXES`, `data/dexinfo.json`); Toxic
  Boost x2 (`damage.py`); the Flash Fire boost stays after the ability changes (Mega Evolution); Stalwart ignores
  Substitute (`execution.py`, `status_moves._sub_blocks`); ability texts `api.ABILITY_TEXT_FIXES`; 34 species' new
  learnable moves `api.CHAMPIONS_MOVES` (`champions_moves` in `get_pokemon_base`).. Champions status rules too: paralysis 1/8
  (`restrictions.can_act`), sleep 1-2 turns (`core.inflict_status`: choice 1, 2, 2), freeze `FREEZE_TURNS` 2 tries then
  thaws (25% per try). The help page says so. `test_champions_patch.py`.
- Tera's 60 power floor (`damage.tera_floor`) comes after every base-power modifier, as Showdown's `getDamage`:
  Technician on a 40-power Tera-Type move makes 60, never 90; no floor for multi-hit, priority or variable-power moves
  (listed 0 power, Eruption / Water Spout / Dragon Energy) (`test_tera.py`).
- Move effects everywhere: summaries (`pokemon_json` moves carry `desc` {en, es}: `move_descs`, snapshots are shared;
  `summaryMovesHtml`), battle and raid move buttons (`_move_facts` / raid `state_json` `desc`): an ⓘ on each button
  (`moveTipQ` / `bindMoveTips`, the battle's `#tip-pop`; hover on desktop, tap the ⓘ on phones, never uses the move).
  Natures show what they raise / lower wherever they appear (`natureHtml`; `natureText` in selects).
- Chat panel (Dec 16, `openChat` / `renderChatBody`): tabs (Global, guild, battle / raid, Friends) + ✕, a bar about the
  room (`renderChatBar`: EN / ES, ‹ back + the friend's name), lines grouped by sender (5 min, `CHAT_GROUP_GAP`) under
  day dividers (`chatDay`), round pictures (`chatAv`: trainer avatar `av` from `chat._avatars`, else the initial on a
  color from the name), muted senders folded into one row. Pinned to the newest line (`CHAT.stick`, a ResizeObserver;
  scrolled up -> "New messages" button). Every name / picture opens `chatWho`: `GET /api/chat/who?sid=` (`chat.who`,
  the only place the real id goes out) -> profile, add / accept friend, private message, mute. Phones: full height.
- Raid invitations in the chat (`chat.post_invite` from `raids.invite`): a friend gets a private line from the leader
  (quick `raid_invite`; non-friends only the Raid screen), a guild boss invite is a guild chat line (quick `guild_invite`,
  text = the mate's name, bridged to Discord); the invited one gets a Join button (`fetch` "invite" -> `data-cjoin`).
  Table `chat_invites`; lines go on join / start / disband (`drop_invites`) or when stale / `INVITE_TTL` 5 min
  (`sweep_invites`, run by `summary` / `fetch`); `fetch` "drop" lets an open chat remove them; the Discord message goes
  too (`chat_bridge.deleted_in_game(id, "guild")`, and `_post` deletes one whose line went while posting).
  `test_raid_invite_chat.py`.
- Chat 🐾: a picked Pokemon opens its summary first (`previewChatMon`: Back to the list, same filter, or Show in chat).
- Market: the default tab is All (items + Pokemon in one list, newest first, one search for both), then Items / Pokemon / 📜 Requests
  (`market_requests.py`, table `market_requests`, `mktRequestsHtml` / `newRequestSheet` / `deliverMonSheet`): a trainer asks
  for an item (x qty, fills in parts) or one Pokemon with minimum IVs / nature / ability / gender / shiny (`clean_wants`,
  `mon_matches`) and the reward is held at once; a delivery pays it minus `TAX` (lottery pool, `market_sales` with
  `listing_id` NULL) and follows the market's rules (`sellable`, `block_reason`, `transfer_block`, last party member);
  the Pokemon goes to the requester's box, its held item stays with the giver. `REQUEST_HOURS` 7 days, `MAX_OPEN` 10,
  refund on cancel / expiry. `GET /api/market/species`, `GET /api/market/fit`; POST `request_item` / `request_pokemon` /
  `cancel_request` / `fill_item` / `fill_pokemon` (`test_market_requests.py`).
- Move descriptions (`activity_api.move_desc`): only what the move does, in a few words ("Sleeps the target",
  "+1 priority", "10% burn"). Custom moves use their own desc / desc_es; real ones go through `move_short.short`
  (Showdown's short desc from `data/dexinfo.json`, split into sentences: rules first, then `data/move_short.json`,
  sentence -> [EN, ES]). A new move whose sentence nothing covers fails `test_activity_scene.py`: add it to the JSON.
  Shown under each move in the moves sheet (`moveRow`, with the max PP) and in the Info tab.
- Moves sheet (`openMoves`): the learnable moves come sorted by `eff` (`activity_api.effective_power`: `shown_power`
  with the Pokemon's ability / item, x STAB, Adaptability x2), then status moves A-Z (`learnOrder`); a row shows
  "→ eff" when it differs from the listed power. Text filters work as you type everywhere (no Enter): local lists
  filter on `input`, server searches (box, market `showShop({focus})`, dex lookup, friends) wait 300-350 ms and drop
  stale answers.
- Custom content (Dec 17, the owner's ask): the game ships NO custom Pokemon, abilities or moves (`custom/content.py`
  is empty, `GIFTS = {}`); the battle pass Pokemon are real species. The helpers (`custom/tools.py`, `registry.py`
  hooks, `crit_drop`, `terrain_locked`) stay; tests register a sample set with `dev/tests/custom_fixture.py`.
  Nobody owned any of the removed ones (checked on the Dec 17 backup). Born to Rule's engine code (Royal Aura) is gone.
- i18n: templates in `pokebot/i18n.py` + `locales/es.py` (an English sentence with `{0}` holes mapped to Spanish),
  names in `locales/names_es.py`. The client has its own string tables in `app.js`.
- Apps: `android-app/` (Capacitor): targets SDK 35, so on Android 15+ it is edge-to-edge and the WebView reports no insets; `app.js`
  adds `html.e2e` there (style.css `--sab` / `.top`: room for the system bars). The debug signing key of the installed
  1.3 APK was not kept: a new APK won't install over it (players uninstall first); save a keystore before building. If a
  build turns on Capacitor's `adjustMarginsForEdgeToEdge`, drop `e2e`. Also, `desktop-app/` (Tauri: WebView2 window + NSIS installer; build it here with
  `npm run dist` (mingw, nsis); the installer ships as `activity/downloads/Quintetmon-Setup.exe`). `updater.py` deals with the
  Windows host.

## Pending

- **Holidays pass** (built Dec 12, live Dec 21 00:00 ART -> Jan 4): `SEASONS[1]`, rewards per season in
  `battlepass.SEASON_REWARDS` (`rewards(key)`). Skins Delibird Santa (3), Christmas Starmie (8), Fireworks Chandelure
  (20), Gallant Gholdengo (30), sprites cut from the owner's sheet; auras `xmas` (5) / `fireworks` (15); titles
  `merry-xmas` (10) / `happy-new-year` (25). A Pokemon with a skin never Mega Evolves (`core.mega_info`; its stone is
  hidden from the equip picker, `fit.skip`). Spanish name "Fiestas". Next pass: ready a week before Jan 4.
- **Host was off** (Dec 11, power outage while the owner was at work): the merges up to #493 (battle-pass fixed
  Quintetos without a roulette) need `!reload` / a restart once the PC is back; check the bot came up and the data is
  fine.
- **Bug: ranked battle stuck, no points awarded.** Likely cause fixed (Dec 6): `pvp.single_move_turn` used `FLEE_EVENTS`
  without importing it, so every PvP turn where one side switched and the other attacked crashed (`test_pvp_turn.py`).
  `dev/tools/fuzz_pvp.py` (random ranked battles through the real turn code) finished 340 of 340 with ratings (Dec 12).
  Confirm with the owner that ranked battles finish now.
- **Open questions left with the owner (Dec 13)**, not decided, don't change without asking:
  - Random-nature eggs also skip `FREE_NATURES` (done on my own, the ask was only wild Pokemon): revert if they want all 25.
  - Giving an item to a boxed Pokemon from its page still works (the box rule only strips on the way in): block it?
  - Arceus / Silvally that lost their plate before #554 stay Normal until the type is picked again on their page (free).
  - Poke / Great Balls listed on the market before #558 stay listed (buyable / cancellable).
- **Lessons from the long Dec 12-13 session:**
  - Run the WHOLE suite and read its output before every merge (#558 was merged with `test_security` failing, fixed in #559).
  - Changing what the battle screen draws: check it in Chromium (the giant-sprite flash and the double faint came from
    client changes no Python test covers). Mechanics: compare with Showdown's data / code read as text; running
    Showdown's simulator here was refused by the sandbox, don't retry it.
  - Keep sessions short: one topic or one evening per session. Put anything the next session needs here.
- Other ideas (more world bosses, other regions...) are in `ROADMAP.md`.
