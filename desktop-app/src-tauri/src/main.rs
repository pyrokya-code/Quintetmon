// Quintetmon for Windows: a window on the game the bot serves (SERVER). Built with Tauri, it uses the WebView2 that
// comes with Windows 10/11 (the installer fetches it on the rare PC without it) instead of shipping a browser.
//
// What the page gets (window.QuintetmonDesktop, as the Electron app gave it): the version and openExternal(url).
// No IPC is opened to the page: openExternal navigates to OPEN_HOST, which on_navigation catches and hands to the
// user's browser. Sign-in (Discord, Google) happens there and comes back through quintetmon://auth?token=..., a
// link this app registers for the current user; a second start (the link) is forwarded to the running window.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use tauri::{AppHandle, Manager, Url, WebviewUrl, WebviewWindow, WebviewWindowBuilder};
use tauri_plugin_opener::OpenerExt;

const SERVER: &str = "https://quintetmon.baryonyx-sun.ts.net";
const SCHEME: &str = "quintetmon";
const OPEN_HOST: &str = "open.quintetmon.invalid";      // never a real address: only a signal to this app

fn init_script() -> String {
    format!(
        r#"(() => {{
  if (location.origin !== "{server}") return;
  const open = (u) => {{ try {{ location.href = "https://{open}/#" + encodeURIComponent(new URL(String(u), location.href).href); }} catch (e) {{}} }};
  window.QuintetmonDesktop = {{ version: "{version}", openExternal: open, onDeepLink: () => {{}} }};
  window.open = (u) => {{ if (u) open(u); return null; }};
  document.addEventListener("click", (e) => {{                       // links meant for a new tab: the user's browser
    const a = e.target && e.target.closest && e.target.closest("a[target=_blank]");
    if (a && a.href) {{ e.preventDefault(); open(a.href); }}
  }}, true);
}})();"#,
        server = SERVER, open = OPEN_HOST, version = env!("CARGO_PKG_VERSION")
    )
}

// the server tells the apps from a plain browser by "Quintetmon" in the user agent (a browser gets the download page)
fn user_agent() -> String {
    format!(
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36 Edg/140.0.0.0 Quintetmon/{}",
        env!("CARGO_PKG_VERSION")
    )
}

fn link_in(args: &[String]) -> Option<String> {
    args.iter().find(|a| a.starts_with(&format!("{SCHEME}://"))).cloned()
}

// quintetmon://auth?token=... -> the game signs in with that token (/?token=...)
fn follow_link(win: &WebviewWindow, link: &str) {
    if !link.starts_with(&format!("{SCHEME}://auth")) {
        return;
    }
    let query = link.splitn(2, '?').nth(1).unwrap_or("");
    if let Ok(url) = Url::parse(&format!("{SERVER}/?{query}")) {
        let _ = win.navigate(url);
    }
}

#[cfg(windows)]
fn register_scheme() {
    // HKCU\Software\Classes\quintetmon -> this .exe "%1" (the current user only: no admin needed)
    use winreg::{enums::HKEY_CURRENT_USER, RegKey};
    let Ok(exe) = std::env::current_exe() else { return };
    let exe = exe.to_string_lossy().to_string();
    let hkcu = RegKey::predef(HKEY_CURRENT_USER);
    if let Ok((key, _)) = hkcu.create_subkey(format!("Software\\Classes\\{SCHEME}")) {
        let _ = key.set_value("", &"URL:Quintetmon");
        let _ = key.set_value("URL Protocol", &"");
        if let Ok((icon, _)) = key.create_subkey("DefaultIcon") {
            let _ = icon.set_value("", &format!("\"{exe}\",0"));
        }
        if let Ok((cmd, _)) = key.create_subkey("shell\\open\\command") {
            let _ = cmd.set_value("", &format!("\"{exe}\" \"%1\""));
        }
    }
}
#[cfg(not(windows))]
fn register_scheme() {}

fn open_window(app: &AppHandle) -> tauri::Result<WebviewWindow> {
    let server = Url::parse(SERVER).expect("SERVER is a valid address");
    let handle = app.clone();
    // starts on a small local page (www/index.html): it shows a splash, checks the server is up, then goes there
    // (or says the server is off, with a retry button)
    WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
        .title("Quintetmon")
        .inner_size(1100.0, 820.0)
        .min_inner_size(380.0, 600.0)
        .background_color(tauri::window::Color(15, 18, 24, 255))
        .user_agent(&user_agent())
        .initialization_script(&init_script())
        .on_navigation(move |url| {
            if url.host_str() == Some(OPEN_HOST) {                   // openExternal: the user's browser
                if let Some(target) = url.fragment() {
                    let target = percent_decode(target);
                    if target.starts_with("https://") || target.starts_with("http://") {
                        let _ = handle.opener().open_url(target, None::<&str>);
                    }
                }
                return false;
            }
            let ours = url.origin() == server.origin()
                || matches!(url.host_str(), Some("tauri.localhost") | Some("localhost"))
                || url.scheme() == "tauri";
            if !ours && (url.scheme() == "https" || url.scheme() == "http") {
                let _ = handle.opener().open_url(url.as_str(), None::<&str>);   // the window only ever shows the game
            }
            ours
        })
        .build()
}

fn percent_decode(s: &str) -> String {
    let bytes = s.as_bytes();
    let mut out = Vec::with_capacity(bytes.len());
    let mut i = 0;
    while i < bytes.len() {
        if bytes[i] == b'%' && i + 2 < bytes.len() {
            if let Ok(b) = u8::from_str_radix(&s[i + 1..i + 3], 16) {
                out.push(b);
                i += 3;
                continue;
            }
        }
        out.push(bytes[i]);
        i += 1;
    }
    String::from_utf8_lossy(&out).into_owned()
}

fn main() {
    register_scheme();
    tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, argv, _cwd| {
            // a second start (usually the browser's quintetmon:// link): to the window already open
            if let Some(win) = app.get_webview_window("main") {
                if let Some(link) = link_in(&argv) {
                    follow_link(&win, &link);
                }
                let _ = win.unminimize();
                let _ = win.set_focus();
            }
        }))
        .plugin(tauri_plugin_opener::init())
        .setup(|app| {
            let win = open_window(app.handle())?;
            if let Some(link) = link_in(&std::env::args().collect::<Vec<_>>()) {   // started by the link itself
                follow_link(&win, &link);
            }
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("Quintetmon failed to start");
}
