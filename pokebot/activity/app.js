// Quintetmon's Discord Activity, phase 1: profile, party, Storage Box and badges (read only).
// Inside Discord it logs in with the Embedded App SDK; on localhost, ?dev=<user id> uses the test login (only when the
// bot runs with WEB_DEV_LOGIN=1).

const TYPE_COLORS = {
  Normal: "#a8a878", Fire: "#f08030", Water: "#6890f0", Electric: "#d8b020", Grass: "#68b848", Ice: "#78c8c8",
  Fighting: "#c03028", Poison: "#a040a0", Ground: "#c8a050", Flying: "#9080e0", Psychic: "#f05888", Bug: "#98a820",
  Rock: "#b8a038", Ghost: "#705898", Dragon: "#7038f8", Dark: "#705848", Steel: "#9898b8", Fairy: "#e898ac",
  Stellar: "#40aadc",
};
const STAT_NAMES = { max_hp: "HP", attack: "Atk", defense: "Def", "special-attack": "SpA", "special-defense": "SpD", speed: "Spe" };
const IV_KEYS = { max_hp: "hp", attack: "attack", defense: "defense", "special-attack": "special-attack",
                  "special-defense": "special-defense", speed: "speed" };

const TEXT = {
  es: {
    profile: "Perfil", party: "Equipo", box: "Caja", badges: "Medallas", loading: "Cargando…",
    openInDiscord: "Abrí Quintetmon desde Discord: botón de Actividades (el cohete) en un canal o MD.",
    loginFailed: "No se pudo iniciar sesión con Discord. Cerrá y volvé a abrir la actividad.",
    notRegistered: "Todavía no tenés entrenador. Usá !starter en Discord para empezar.",
    coins: "Monedas", rank: "Ranked", record: "Récord", species: "Especies", pokemon: "Pokémon",
    wildCap: "Salvajes hasta Nv.", emptyParty: "Tu equipo está vacío.", emptyBox: "Tu caja está vacía.",
    noMatch: "Ningún Pokémon coincide.", search: "Filtrar: nombre, #25, shiny, legendary, sort:level…",
    page: "Página", of: "de", prev: "Anterior", next: "Siguiente", level: "Nv.", battleAt: "combate a Nv.",
    ability: "Habilidad", item: "Objeto", nature: "Naturaleza", tera: "Teratipo", friendship: "Amistad",
    none: "Ninguno", stats: "Estadísticas", moves: "Movimientos", won: "Conseguida", missing: "Pendiente",
    leader: "Líder", party_short: "Equipo", box_short: "Caja", ivs: "IV", evs: "EV", slot: "Espacio",
  },
  en: {
    profile: "Profile", party: "Party", box: "Box", badges: "Badges", loading: "Loading…",
    openInDiscord: "Open Quintetmon from Discord: the Activities button (the rocket) in a channel or DM.",
    loginFailed: "Could not log in with Discord. Close the activity and open it again.",
    notRegistered: "You don't have a trainer yet. Use !starter in Discord to begin.",
    coins: "Coins", rank: "Ranked", record: "Record", species: "Species", pokemon: "Pokémon",
    wildCap: "Wild up to Lv.", emptyParty: "Your party is empty.", emptyBox: "Your Storage Box is empty.",
    noMatch: "No Pokémon match.", search: "Filter: name, #25, shiny, legendary, sort:level…",
    page: "Page", of: "of", prev: "Previous", next: "Next", level: "Lv.", battleAt: "battles at Lv.",
    ability: "Ability", item: "Item", nature: "Nature", tera: "Tera Type", friendship: "Friendship",
    none: "None", stats: "Stats", moves: "Moves", won: "Earned", missing: "Not yet",
    leader: "Leader", party_short: "Party", box_short: "Box", ivs: "IV", evs: "EV", slot: "Slot",
  },
};

const state = { session: null, lang: "es", tab: "profile", me: null, boxQuery: "", boxPage: 1 };
const $ = (sel) => document.querySelector(sel);
const t = (key) => (TEXT[state.lang] || TEXT.es)[key] || key;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (state.session) headers.Authorization = `Bearer ${state.session}`;
  const r = await fetch(path, { ...options, headers });
  if (!r.ok) throw new Error(`${path}: ${r.status}`);
  return r.json();
}

// ---------------------------------------------------------------------------------------------- login
async function login() {
  const params = new URLSearchParams(location.search);
  const local = ["localhost", "127.0.0.1"].includes(location.hostname);
  if (local && params.get("dev")) {                          // tests and screenshots
    state.session = (await api(`/api/dev-login?user=${encodeURIComponent(params.get("dev"))}`)).session;
    return true;
  }
  if (!params.has("frame_id")) return false;                 // not inside Discord
  const { DiscordSDK } = await import("/static/vendor/discord-sdk.mjs");
  const { client_id } = await api("/api/config");
  const sdk = new DiscordSDK(client_id);
  await sdk.ready();
  const { code } = await sdk.commands.authorize({ client_id, response_type: "code", state: "", prompt: "none", scope: ["identify"] });
  const res = await api("/api/token", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ code }) });
  await sdk.commands.authenticate({ access_token: res.access_token });
  state.session = res.session;
  return true;
}

// ---------------------------------------------------------------------------------------------- pieces
const chip = (type) => `<span class="chip" style="background:${TYPE_COLORS[type] || "#777"}">${esc(type)}</span>`;
const gender = (g) => (g === "♂" || g === "M") ? `<span style="color:#6ea8ff">♂</span>` : (g === "♀" || g === "F") ? `<span style="color:#ff85b4">♀</span>` : "";
const sprite = (url, cls = "") => url ? `<img class="${cls}" src="${esc(url)}" alt="" loading="lazy">` : `<img class="${cls}" alt="">`;

function monCard(p) {
  const lvl = p.battle_level ? `${t("level")} ${p.level} · <span class="muted">${t("battleAt")} ${p.battle_level}</span>` : `${t("level")} ${p.level}`;
  return `<button class="card mon" data-id="${p.id}">${sprite(p.sprite)}
    <div class="info"><div class="name">${esc(p.name)} ${gender(p.gender)} ${p.shiny ? "★" : ""}</div>
    <div class="muted" style="font-size:13px">${lvl}</div>
    <div class="row" style="margin-top:4px">${p.types.map(chip).join("")}${p.item ? `<span class="tag">${esc(p.item)}</span>` : ""}</div></div></button>`;
}

function bindMons(root) {
  root.querySelectorAll("[data-id]").forEach((el) => el.addEventListener("click", () => openPokemon(el.dataset.id)));
}

// ---------------------------------------------------------------------------------------------- views
async function showProfile() {
  const me = state.me;
  $("#view").innerHTML = `
    <div class="card"><div style="font-size:20px;font-weight:700">${esc(me.name)}</div>
      <div class="muted">${me.counts.party} ${t("party_short")} · ${me.counts.box} ${t("box_short")}</div></div>
    <div class="grid stats4" style="margin-top:10px">
      <div class="card stat"><div class="k">${t("coins")}</div><div class="v">${me.coins.toLocaleString()}</div></div>
      <div class="card stat"><div class="k">${t("rank")}</div><div class="v">${me.rank.rating}</div><div class="muted">${esc(me.rank.tier)}</div></div>
      <div class="card stat"><div class="k">${t("record")}</div><div class="v">${me.rank.wins}-${me.rank.losses}</div><div class="muted">PvP ${me.pvp.wins}-${me.pvp.losses}</div></div>
      <div class="card stat"><div class="k">${t("badges")}</div><div class="v">${me.badges}/8</div><div class="muted">${t("wildCap")} ${me.wild_ceiling}</div></div>
      <div class="card stat"><div class="k">${t("species")}</div><div class="v">${me.counts.species}</div></div>
    </div>
    <h2>${t("party")}</h2><div class="grid party" id="profile-party"><div class="muted">${t("loading")}</div></div>`;
  const { party } = await api("/api/party");
  const el = $("#profile-party");
  el.innerHTML = party.length ? party.map(monCard).join("") : `<div class="muted">${t("emptyParty")}</div>`;
  bindMons(el);
}

async function showParty() {
  $("#view").innerHTML = `<div class="muted">${t("loading")}</div>`;
  const { party } = await api("/api/party");
  $("#view").innerHTML = party.length ? `<div class="grid party">${party.map(monCard).join("")}</div>` : `<div class="center muted">${t("emptyParty")}</div>`;
  bindMons($("#view"));
}

async function showBox() {
  $("#view").innerHTML = `
    <div class="toolbar"><input id="q" placeholder="${esc(t("search"))}" value="${esc(state.boxQuery)}"></div>
    <div id="box-body" class="muted">${t("loading")}</div>`;
  const input = $("#q");
  let timer;
  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(() => { state.boxQuery = input.value; state.boxPage = 1; loadBox(); }, 300);
  });
  loadBox();
}

async function loadBox() {
  const q = encodeURIComponent(state.boxQuery);
  const data = await api(`/api/box?q=${q}&page=${state.boxPage}`);
  const body = $("#box-body");
  if (!body) return;
  if (!data.total) { body.innerHTML = `<div class="center">${t("emptyBox")}</div>`; return; }
  if (!data.matching) { body.innerHTML = `<div class="center">${t("noMatch")}</div>`; return; }
  body.className = "";
  body.innerHTML = `<div class="grid box">${data.items.map((m) => `
      <button class="card cell" data-id="${m.id}">${sprite(m.sprite)}
        <div class="n">${esc(m.name)} ${m.shiny ? "★" : ""}</div><div class="dim" style="font-size:12px">${t("level")} ${m.level} · #${m.box_slot}</div></button>`).join("")}</div>
    <div class="pager"><button class="btn" id="prev" ${data.page <= 1 ? "disabled" : ""}>${t("prev")}</button>
      <span class="muted">${t("page")} ${data.page} ${t("of")} ${data.pages}</span>
      <button class="btn" id="next" ${data.page >= data.pages ? "disabled" : ""}>${t("next")}</button></div>`;
  bindMons(body);
  $("#prev").onclick = () => { state.boxPage -= 1; loadBox(); };
  $("#next").onclick = () => { state.boxPage += 1; loadBox(); };
}

async function showBadges() {
  $("#view").innerHTML = `<div class="muted">${t("loading")}</div>`;
  const data = await api("/api/badges");
  $("#view").innerHTML = `<div class="muted" style="margin-bottom:10px">${t("wildCap")} ${data.wild_ceiling}</div>
    <div class="grid badges">${data.badges.map((b) => `
      <div class="card badge ${b.won ? "" : "off"}"><span class="dot" style="background:${b.won ? TYPE_COLORS[b.type] : "transparent"}"></span>
        <div><div style="font-weight:700">${esc(b.badge)}</div>
        <div class="muted" style="font-size:13px">${t("leader")}: ${esc(b.leader)} · ${esc(b.city)}</div>
        <div style="font-size:12px;color:${b.won ? "var(--good)" : "var(--dim)"}">${b.won ? t("won") : t("missing")}</div></div></div>`).join("")}</div>`;
}

// ---------------------------------------------------------------------------------------------- one Pokemon
async function openPokemon(id) {
  const sheet = $("#sheet");
  $("#sheet-card").innerHTML = `<div class="muted">${t("loading")}</div>`;
  sheet.classList.remove("hidden");
  const p = await api(`/api/pokemon/${id}`);
  const statRows = Object.entries(STAT_NAMES).map(([k, label]) => {
    const v = p.stats[k] ?? 0;
    const pct = Math.min(100, Math.round((v / 400) * 100));
    const color = pct > 60 ? "var(--good)" : pct > 35 ? "var(--warn)" : "var(--bad)";
    const iv = (p.ivs || {})[IV_KEYS[k]] ?? "-", ev = (p.evs || {})[IV_KEYS[k]] ?? 0;
    return `<span class="muted">${label}</span><b>${v}</b><span class="bar"><i style="width:${pct}%;background:${color}"></i></span>
            <span class="dim" style="font-size:12px">${iv} / ${ev}</span>`;
  }).join("");
  const moves = p.moves.map((m) => `<div class="move" style="border-left-color:${TYPE_COLORS[m.type] || "#777"}">
      <div class="m">${esc(m.name)}</div><div class="d">${esc(m.type)} · ${esc(m.class)}${m.power ? ` · ${m.power}` : ""}${m.accuracy ? ` · ${m.accuracy}%` : ""}</div></div>`).join("");
  $("#sheet-card").innerHTML = `
    <button class="close" aria-label="close">×</button>
    <div class="detail-head">${sprite(p.sprite)}<div>
      <div style="font-size:20px;font-weight:700">${esc(p.name)} ${gender(p.gender)} ${p.shiny ? "★" : ""}</div>
      <div class="muted">${p.nickname ? esc(p.species) + " · " : ""}#${p.dex} · ${t("level")} ${p.level}${p.battle_level ? ` (${t("battleAt")} ${p.battle_level})` : ""}</div>
      <div class="row" style="margin-top:6px">${p.types.map(chip).join("")}</div></div></div>
    <div class="kv">
      <span class="k">${t("ability")}</span><span>${esc(p.ability || "-")}${p.hidden_ability ? " (HA)" : ""}</span>
      <span class="k">${t("item")}</span><span>${esc(p.item || t("none"))}</span>
      <span class="k">${t("nature")}</span><span>${esc(p.nature)}</span>
      <span class="k">${t("tera")}</span><span>${p.tera_type ? chip(p.tera_type) : "-"}</span>
      <span class="k">${t("friendship")}</span><span>${p.friendship ?? "-"}</span>
      <span class="k">${t("slot")}</span><span>${p.slot ? `${t("party_short")} ${p.slot}` : `${t("box_short")} #${p.box_slot}`}</span>
    </div>
    <h2>${t("stats")} <span class="dim" style="font-size:12px;font-weight:400">${t("ivs")} / ${t("evs")}</span></h2>
    <div class="bars">${statRows}</div>
    <h2>${t("moves")}</h2><div class="moves">${moves}</div>`;
  $("#sheet-card .close").onclick = closeSheet;
}

function closeSheet() { $("#sheet").classList.add("hidden"); }

// ---------------------------------------------------------------------------------------------- shell
const VIEWS = { profile: showProfile, party: showParty, box: showBox, badges: showBadges };

function renderTabs() {
  $("#tabs").innerHTML = Object.keys(VIEWS).map((k) => `<button data-tab="${k}" class="${k === state.tab ? "on" : ""}">${t(k)}</button>`).join("");
  $("#tabs").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => go(b.dataset.tab)));
}

async function go(tab) {
  state.tab = tab;
  renderTabs();
  closeSheet();
  try { await VIEWS[tab](); } catch (e) { console.error(e); $("#view").innerHTML = `<div class="center muted">${esc(e.message)}</div>`; }
}

async function main() {
  $("#sheet").addEventListener("click", (e) => { if (e.target.id === "sheet") closeSheet(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeSheet(); });
  let ok = false;
  try { ok = await login(); } catch (e) { console.error(e); $("#boot").textContent = t("loginFailed"); return; }
  if (!ok) { $("#boot").textContent = t("openInDiscord"); return; }
  state.me = await api("/api/me");
  state.lang = state.me.lang === "en" ? "en" : "es";
  document.documentElement.lang = state.lang;
  if (!state.me.registered) { $("#view").innerHTML = `<div class="center muted">${t("notRegistered")}</div>`; return; }
  go("profile");
}

main();
