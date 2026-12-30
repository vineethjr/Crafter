# Crafter

A Windows and Android video assistant for short edits. Speak or type one command at a time. This is an experimental build. Keep a copy of active compositions before using native mode.

## Download the 0.3 beta

[Windows setup and Android APK](https://github.com/vineethjr/Crafter/releases/tag/v0.3.0)

**Windows 64-bit** — Setup can offer WinGet installation of missing prerequisites. Alternatively install Python 3.11–3.13 with Tk and FFmpeg including ffprobe on PATH first. CrafterSetup.exe is unsigned. It checks for existing dependencies and offers to install missing Python packages into an isolated environment. Open Crafter from Start. Remove the shortcut and %LOCALAPPDATA%/Crafter to uninstall, including saved settings.

**Android 10+** — Crafter.apk is a signed standalone Android build. There is no iOS build. Tap + next to an installed editor to add it as a sharing destination. Tap Added to disconnect. The system share menu provides additional destinations. Optional editor alerts use a visible foreground service. There is no accessibility service. Some editors accept only manual imports.

## Automatic prompts

**Windows** — Leave Crafter running. Setup offers an optional sign-in shortcut called Crafter Watch. Remove it from shell:startup to disable automatic startup. Recognized video editor processes trigger a topmost prompt when first seen in the foreground. Each process prompts once, including after Skip. Opening another project in the same process does not prompt again. Click Yes to start voice, Type instead for keyboard control, or Skip. The prompt times out after 30 seconds. In My editors, disable automatic detection to limit prompts to + connections. Use Browse for unfamiliar executables. An emulator or a browser may hide the underlying editor identity.

**Android** — Add an editor with + and tap Start alerts. Allow notifications and usage access only if you want this feature. Return to Crafter and tap Start alerts again after granting usage access. The visible service checks recent app launches locally while the screen is on. It keeps no app usage log. It posts an assistance notification when a selected app opens. Tap it, then Speak. Banner visibility depends on notification channel and device settings. Stop alerts disables the watcher. It does not automatically restart after a reboot. This is not a floating overlay or an accessibility controller.

| Editor | Windows | Android |
| --- | --- | --- |
| DaVinci Resolve | Prompt observed on a live launch. Scripting bridge unverified. | No dedicated bridge |
| After Effects | Prompt logic tested with a fixture. Live launch failed. Composition commands experimental. | No dedicated bridge |
| Premiere Pro | Simulated prompt. Cuts XML for manual import. | No Premiere Pro integration |
| CapCut | Simulated prompt. Independent edit and MP4 handoff. | Package recognition, optional alerts and share |
| VN, InShot, Alight Motion | Only simulated executable names. No native compatibility claim. | Package recognition, optional alerts and share |

Android behaviour needs device testing. No editor automatically grants access to its active timeline. **Cuts XML** or “export for Premiere” writes video-only Final Cut Pro 7 XML with original file paths. Use matching constant frame rates and verify timing in your editor. Do not publish the XML if local paths are private. Audio, effects, grading and titles require a rendered export.

## Test a USB-connected Android phone

Place the release APK and CheckPhone.cmd together on Windows with Android platform tools installed. Run the script with one authorized USB phone. It checks selected installed packages, asks before installing or updating Crafter and opens it. Follow the prompts to test alerts, and confirm whether a banner was actually visible. No usage or notification permissions are granted by the script.

## Your first reference edit

1. Choose a short example video you are allowed to use. Add your own footage separately. Reference video and audio are never inserted into your project.
2. On Windows use My editors to connect a detected application or browse for an executable. Keep Crafter open. Select Reference, Add clip and Match style. Try saying “make it like my reference”. Crafter samples the first 90 seconds at four frames per second. It estimates shot changes, matches the frame shape, applies bounded colour adjustments and scores candidate sections by exposure, movement and contrast. Multiple inputs can alter timing. Shots are kept within the available footage. Check the crop and audio before publishing.
3. Click Preview, then Save MP4 for sharing. Save session stores one local set of edits and paths. Resume session needs the original media files. Clear timeline starts another project.
4. Android handles one source at a time. Select Add video and Reference, tap Match pace, then Export MP4. It estimates scene changes from the first minute of the reference and spreads excerpts across the original. It preserves the original resolution and colour. It does not grade or crop. Cuts start on earlier keyframes and may fail with widely spaced keyframes or unsupported codecs. Try a standard H.264/AAC MP4. Exports appear under Movies/Crafter. Tap Play to review and Send to hand off a copy.
5. Tap Speak on Android for each instruction. Try “keep last 5 seconds”, “trim to 10 seconds”, “match reference”, “export”, “play”, “share” and “reset”. Each new selection starts from the original clip. Android's speech provider may process voice online. No footage is uploaded by Crafter. Android sessions are temporary.

These are heuristic editing tools. They do not infer story meaning or control an arbitrary third-party app. Review every export. The APK has been compiled and signature-checked but needs physical-device testing. Windows tests cover local media processing and the picker. Live speech and native editor integrations still require real-world testing.

## Build from source

Run build-windows.ps1 with the .NET Framework 4.x C# compiler. The setup executable accepts --check to extract in a temporary directory and test startup without installing shortcuts. For Android use JDK 17, Android platform 35 and build-tools 35.0.0. Set ANDROID_HOME, CRAFTER_KEYSTORE (your own single-key signing store) and CRAFTER_STORE_PASS, then run build-android.ps1. Keep keys outside this repository. Different signing keys cannot update each other.

## Windows source setup

Use 64-bit Python 3.11–3.13 with Tk and put FFmpeg and FFprobe on PATH. Use a build with libx264 and drawtext. In PowerShell from this folder run

    python -m venv .venv
    .\.venv\Scripts\python -m pip install -r requirements.txt
    .\Crafter.cmd

Minimize the panel to keep watching. Save session before closing to retain edits. To run at sign-in, place a shortcut to Crafter.cmd in the Windows Startup folder. Run only one instance.

Crafter checks foreground process names locally. The first time a recognized video editor or connected process comes forward it asks “Do you need me to assist?” Yes activates the default microphone. Whisper base downloads on first use unless cached. Speech runs locally in memory. Stop voice before private conversations or playback. Recognition can trigger edits accidentally. Use short phrases in English and wait for Listening between commands. The mic pauses during transcription. Typed commands also work without Whisper.

## First edit

1. Add clip, then say “cut that video at the 9th second”. The split is a timeline boundary with no footage removed. Select a shot to insert immediately after it.
2. Try “generate a clip of a boy staring at the wall between those clips”. This renders a built-in four-second animated illustration under Videos/Crafter. For other scenes set CRAFTER_GENERATOR to a trusted Python script accepting a prompt and output MP4 path as separate arguments. No external generation service is configured.
3. Say “make it 9:16”, “add colour grading”, “show available overlays”, then “select the stars overlay”. Vignette and remove overlay are also supported.
4. Say “add the Veera Soora song from my device”. A unique filename match under Music requires confirmation. Otherwise pick a local file. Music mixes at 40% and ends when the track runs out. No music is bundled or fetched.
5. “Cut according to the beat and add transitions” shortens shots to nearby audio onsets with brief dips to black. This needs at least two shots and detectable peaks.
6. “Trim to the first 10 seconds” keeps the beginning. “Fit to 30 seconds” takes proportional centre sections from longer footage. It cannot identify story importance. “Do the instancing” duplicates a shot referencing the same media.
7. “Add text like MADE BY VJR at the end” displays a single line for up to three seconds. “Analyse the video” checks sampled source brightness and movement, timing, audio presence and potential cropping on up to 12 shots.
8. Preview writes an MP4 in the temporary folder. Export uses lossless H.264 in 8-bit YUV420 and PCM in a new MKV. Geometry and frame rate follow the first clip with a centre crop for ratio changes. Colour space conversion, cropping and retiming can change pixels. This is an SDR workflow. Large files and slow CPU renders are possible. Undo retains up to 40 changes.

## Editor support

- After Effects uses a confirmation before sending a script to the active composition. Select a layer for split, duplicate or contrast. Trim sets comp duration. Ratio resizes the comp and recentres simple layers. Titles, music import and basic composition information are supported. Export adds a queue entry. Review settings and render in After Effects. Use its own undo. Disable Direct to use the independent timeline.
- Resolve in reads the playhead shot as a source range. Send cuts imports source files and creates a new cuts-only timeline. Requires working external Python scripting. Use matching frame rates and ordinary file clips. Check frame boundaries before finishing. Effects, retimes, multicam and audio mixes do not transfer. Import a render for baked effects.
- Premiere Pro, CapCut, Filmora, Blender and other executables listed in editors.py trigger the independent panel only. Add executable names to EDITORS for other apps. No universal timeline access.
- Native integrations are experimental. Verify them on a disposable project. The automated tests cover the popup, parsing, XML structure and local rendering. They do not exercise editor APIs or microphone hardware.

## Development

Run python -m unittest -v on Windows. Tests generate temporary synthetic footage and audio pulses. Contributions with reproducible examples are welcome. MIT licensed. Third-party software and models have their own licenses.
