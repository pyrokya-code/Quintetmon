// Quintetmon for Windows: a window on the game the bot serves (SERVER). Built with Tauri, it uses the WebView2 that
// comes with Windows 10/11 (the installer fetches it on the rare PC without it) instead of shipping a browser.
//
// What the page gets (window.QuintetmonDesktop, as the Electron app gave it): the version, openExternal(url) and
// notify(title, body). No IPC is opened to the page: openExternal navigates to OPEN_HOST, which on_navigation catches
// and hands to the user's browser; notify navigates to NOTIFY_HOST, which becomes a Windows notification (the game
// checks the bot's alerts every minute: pokebot/push.py). Closing the window hides it to the tray, so the alerts keep
// coming; the tray icon opens it again or quits. Sign-in (Discord, Google) happens there and comes back through quintetmon://auth?token=..., a
// link this app registers for the current user; a second start (the link) is forwarded to the running window.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use tauri::menu::{Menu, MenuItem};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri::{AppHandle, Manager, Url, WebviewUrl, WebviewWindow, WebviewWindowBuilder, WindowEvent};
use tauri_plugin_notification::NotificationExt;
use tauri_plugin_opener::OpenerExt;

const SERVER: &str = "https://quintetmon.baryonyx-sun.ts.net";
const SCHEME: &str = "quintetmon";
const OPEN_HOST: &str = "open.quintetmon.invalid";      // never a real address: only a signal to this app
const NOTIFY_HOST: &str = "notify.quintetmon.invalid";  // the same, for a notification

fn init_script() -> String {
    format!(
        r#"(() => {{
  if (location.origin !== "{server}") return;
  const open = (u) => {{ try {{ location.href = "https://{open}/#" + encodeURIComponent(new URL(String(u), location.href).href); }} catch (e) {{}} }};
  const notify = (title, body) => {{
    try {{ location.href = "https://{notify}/#" + encodeURIComponent(JSON.stringify([String(title || ""), String(body || "")])); }} catch (e) {{}}
  }};
  window.QuintetmonDesktop = {{ version: "{version}", openExternal: open, notify, onDeepLink: () => {{}} }};
  window.open = (u) => {{ if (u) open(u); return null; }};
  document.addEventListener("click", (e) => {{                       // links meant for a new tab: the user's browser
    const a = e.target && e.target.closest && e.target.closest("a[target=_blank]");
    if (a && a.href) {{ e.preventDefault(); open(a.href); }}
  }}, true);
}})();"#,
        server = SERVER, open = OPEN_HOST, notify = NOTIFY_HOST, version = env!("CARGO_PKG_VERSION")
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
            if url.host_str() == Some(NOTIFY_HOST) {                 // notify: a Windows notification
                if let Some(data) = url.fragment() {
                    notify(&handle, &percent_decode(data));
                }
                return false;
            }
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

// ["title", "body"] from the page -> a Windows notification (short: Windows cuts long ones anyway)
fn notify(app: &AppHandle, json: &str) {
    let Ok(parts) = serde_json::from_str::<Vec<String>>(json) else { return };
    let title: String = parts.first().map(|t| t.chars().take(120).collect()).unwrap_or_default();
    let body: String = parts.get(1).map(|b| b.chars().take(500).collect()).unwrap_or_default();
    if title.is_empty() && body.is_empty() {
        return;
    }
    let _ = app.notification().builder().title(if title.is_empty() { "Quintetmon".to_string() } else { title }).body(body).show();
}

fn spanish() -> bool {
    sys_locale::get_locale().map(|l| l.to_lowercase().starts_with("es")).unwrap_or(false)
}

fn show_main(app: &AppHandle) {
    if let Some(win) = app.get_webview_window("main") {
        let _ = win.show();
        let _ = win.unminimize();
        let _ = win.set_focus();
    }
}

// the tray icon: a click opens the window; its menu opens it or quits for real
fn build_tray(app: &AppHandle) -> tauri::Result<()> {
    let es = spanish();
    let open = MenuItem::with_id(app, "open", if es { "Abrir Quintetmon" } else { "Open Quintetmon" }, true, None::<&str>)?;
    let quit = MenuItem::with_id(app, "quit", if es { "Salir" } else { "Quit" }, true, None::<&str>)?;
    let menu = Menu::with_items(app, &[&open, &quit])?;
    let mut tray = TrayIconBuilder::with_id("main")
        .tooltip("Quintetmon")
        .menu(&menu)
        .show_menu_on_left_click(false)
        .on_menu_event(|app, event| match event.id().as_ref() {
            "open" => show_main(app),
            "quit" => app.exit(0),
            _ => {}
        })
        .on_tray_icon_event(|tray, event| {
            if let TrayIconEvent::Click { button: MouseButton::Left, button_state: MouseButtonState::Up, .. } = event {
                show_main(tray.app_handle());
            }
        });
    if let Some(icon) = app.default_window_icon() {
        tray = tray.icon(icon.clone());
    }
    tray.build(app)?;
    Ok(())
}

// the first time the window goes to the tray, say where it went (a marker file remembers it was said)
fn tell_tray_once(app: &AppHandle) {
    let Ok(dir) = app.path().app_data_dir() else { return };
    let mark = dir.join("tray-told");
    if mark.exists() {
        return;
    }
    let _ = std::fs::create_dir_all(&dir);
    let _ = std::fs::write(&mark, b"1");
    let (title, body) = if spanish() {
        ("Quintetmon sigue abierto", "Está en la bandeja, al lado del reloj, para avisarte. Para cerrarlo del todo: clic derecho > Salir.")
    } else {
        ("Quintetmon is still running", "It's in the tray, next to the clock, to keep alerting you. To close it for good: right-click > Quit.")
    };
    let _ = app.notification().builder().title(title).body(body).show();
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
                let _ = win.show();
                let _ = win.unminimize();
                let _ = win.set_focus();
            }
        }))
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_notification::init())
        .setup(|app| {
            let win = open_window(app.handle())?;
            let _ = build_tray(app.handle());
            let handle = app.handle().clone();
            win.on_window_event(move |event| {
                if let WindowEvent::CloseRequested { api, .. } = event {     // the X: to the tray (alerts keep coming)
                    if let Some(w) = handle.get_webview_window("main") {
                        api.prevent_close();
                        let _ = w.hide();
                        tell_tray_once(&handle);
                    }
                }
            });
            if let Some(link) = link_in(&std::env::args().collect::<Vec<_>>()) {   // started by the link itself
                follow_link(&win, &link);
            }
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("Quintetmon failed to start");
}
