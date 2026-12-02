; Quintetmon for Windows, the light way: a tiny launcher that opens the game in Microsoft Edge's app mode (its own
; window, no tabs or address bar). Edge comes with every Windows 10/11; without it, the default browser opens.
; Built with NSIS: makensis launcher.nsi  (the address is in !define SERVER)
Unicode true
!define SERVER "https://quintetmon.baryonyx-sun.ts.net"
Name "Quintetmon"
OutFile "Quintetmon.exe"
Icon "icon.ico"
RequestExecutionLevel user
SilentInstall silent
VIProductVersion "1.2.0.0"
VIAddVersionKey "ProductName" "Quintetmon"
VIAddVersionKey "FileDescription" "Quintetmon"
VIAddVersionKey "FileVersion" "1.2"
VIAddVersionKey "LegalCopyright" "Free fan-made game"

Section
  StrCpy $0 "$PROGRAMFILES32\Microsoft\Edge\Application\msedge.exe"
  IfFileExists $0 launch
  StrCpy $0 "$PROGRAMFILES64\Microsoft\Edge\Application\msedge.exe"
  IfFileExists $0 launch
  StrCpy $0 "$LOCALAPPDATA\Microsoft\Edge\Application\msedge.exe"
  IfFileExists $0 launch
  ExecShell "open" "${SERVER}/play"
  Goto done
  launch:
  Exec '"$0" --app=${SERVER}/play --window-size=1100,820'
  done:
SectionEnd
