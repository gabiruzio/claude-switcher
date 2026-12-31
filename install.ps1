# Installs the built app for this Windows user, with a Start menu shortcut.
$ErrorActionPreference = 'Stop'
$name = 'Claude Switcher'
# In the release zip the app sits beside this script; in the source, build.bat puts it in dist.
$from = Join-Path $PSScriptRoot $name
if (-not (Test-Path "$from\$name.exe")) { $from = Join-Path $PSScriptRoot "dist\$name" }
$to = Join-Path $env:LOCALAPPDATA "Programs\$name"
$exe = Join-Path $to "$name.exe"
if (-not (Test-Path "$from\$name.exe")) { throw 'Run build.bat first.' }
if (Get-Process $name -ErrorAction SilentlyContinue) { throw "Close $name and run this again." }
robocopy $from $to /MIR /NJH /NJS /NDL /NFL /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Copy failed ($LASTEXITCODE)." }
$link = Join-Path ([Environment]::GetFolderPath('Programs')) "$name.lnk"
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
$shortcut.TargetPath = $exe
$shortcut.WorkingDirectory = $to
$shortcut.Save()
# Offers the app to Windows as a program that can open claude:// links. Windows only
# uses it after the user picks it in Settings.
$progid = 'HKCU:\Software\Classes\ClaudeSwitcher.Link'
$caps = 'HKCU:\Software\Claude Switcher\Capabilities'
New-Item "$progid\shell\open\command", "$progid\DefaultIcon", "$caps\UrlAssociations" -Force | Out-Null
Set-ItemProperty $progid '(default)' 'Claude link'
Set-ItemProperty $progid 'URL Protocol' ''
Set-ItemProperty "$progid\DefaultIcon" '(default)' "$exe,0"
Set-ItemProperty "$progid\shell\open\command" '(default)' "`"$exe`" `"%1`""
Set-ItemProperty $caps 'ApplicationName' $name
Set-ItemProperty $caps 'ApplicationDescription' 'Opens Claude links in the account you are using'
Set-ItemProperty $caps 'ApplicationIcon' "$exe,0"
Set-ItemProperty "$caps\UrlAssociations" 'claude' 'ClaudeSwitcher.Link'
Set-ItemProperty 'HKCU:\Software\RegisteredApplications' $name 'Software\Claude Switcher\Capabilities'
Add-Type -Namespace Win -Name Shell -MemberDefinition '[DllImport("shell32.dll")] public static extern void SHChangeNotify(int e, int f, IntPtr a, IntPtr b);'
[Win.Shell]::SHChangeNotify(0x08000000, 0, [IntPtr]::Zero, [IntPtr]::Zero)
Write-Host "Installed: $exe"
Write-Host "Shortcut: $link"
exit 0
