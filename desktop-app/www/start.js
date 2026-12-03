// The app's first page: checks that the game's server answers, then goes there; if it's off, says so (retry).
const SERVER = "https://quintetmon.baryonyx-sun.ts.net";
const es = (navigator.language || "").toLowerCase().startsWith("es");
if (es) {
  document.getElementById("msg").textContent = "El servidor está apagado ahora. Probá de nuevo en un rato.";
  document.getElementById("retry").textContent = "Reintentar";
}
async function go() {
  document.getElementById("wait").classList.remove("hidden");
  document.getElementById("off").classList.add("hidden");
  try {
    const ctl = new AbortController();
    setTimeout(() => ctl.abort(), 8000);
    await fetch(SERVER + "/", { mode: "no-cors", cache: "no-store", signal: ctl.signal });
    location.replace(SERVER + "/");
  } catch (e) {
    document.getElementById("wait").classList.add("hidden");
    document.getElementById("off").classList.remove("hidden");
  }
}
document.getElementById("retry").onclick = go;
go();
