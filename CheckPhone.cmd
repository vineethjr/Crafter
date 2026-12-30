@echo off
setlocal
cd /d "%~dp0"
set "ADB=%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"
if not exist "%ADB%" set "ADB=adb.exe"
echo Crafter 0.3 - USB phone check
echo Only the attached USB phone is targeted. No permission or setting is changed automatically.
"%ADB%" -d get-state
if errorlevel 1 goto unavailable
echo Connected model:
"%ADB%" -d shell getprop ro.product.model
echo Looking for installed video editors...
for %%P in (com.lemon.lvoverseas com.camerasideas.instashot com.alightcreative.motion com.frontrow.vlog com.adobe.premiererush.videoeditor com.nexstreaming.app.kinemasterfree com.wondershare.filmorago) do "%ADB%" -d shell pm list packages %%P
if not exist "Crafter.apk" (
 echo Put Crafter.apk next to this script and run again.
 goto finish
)
choice /m "Install or update Crafter on this phone and open the app"
if errorlevel 2 goto finish
"%ADB%" -d install -r "Crafter.apk"
if errorlevel 1 goto finish
"%ADB%" -d shell am start -W -n io.github.vineethjr.crafter/.MainActivity
if errorlevel 1 goto finish
echo On your phone tap + by an installed editor. Tap Start alerts.
echo If prompted, review notification and usage access. Return and tap Start alerts again.
echo Open the connected editor and leave it on screen for five seconds.
pause
echo Checking the Crafter service and active prompt. If dismissed or expired, repeat the test.
"%ADB%" -d shell dumpsys activity services io.github.vineethjr.crafter | findstr /i /c:"EditorWatch" /c:"isForeground"
"%ADB%" -d shell cmd notification list | findstr /c:"io.github.vineethjr.crafter|32|"
if errorlevel 1 (echo No active editor prompt found.) else (echo Crafter prompt posted. Confirm banner visibility on the phone.)
goto finish
:unavailable
echo No authorized USB device available. Check your cable and the phone authorization prompt.
:finish
pause
