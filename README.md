# Crafter

A Windows video assistant for short edits. Speak or type one command at a time. This is an experimental build. Keep a copy of active compositions before using native mode.

## Run

Use 64-bit Python 3.11–3.13 with Tk and put FFmpeg and FFprobe on PATH. Use a build with libx264 and drawtext. In PowerShell from this folder run

    python -m venv .venv
    .\.venv\Scripts\python -m pip install -r requirements.txt
    .\Crafter.cmd

Minimize the panel to keep watching. Closing exits and discards the in-memory timeline. To run at sign-in, place a shortcut to Crafter.cmd in the Windows Startup folder. Run only one instance.

Crafter checks foreground process names locally. The first time a supported process comes forward it asks “Do you need me to assist?” Yes activates the default microphone. Whisper base downloads on first use unless cached. Speech runs locally in memory. Stop voice before private conversations or playback. Recognition can trigger edits accidentally. Use short phrases in English and wait for Listening between commands. The mic pauses during transcription. Typed commands also work without Whisper.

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
- Native integrations are experimental. Verify them on a disposable project. The automated tests cover parsing and local rendering, not editor APIs or microphone hardware.

## Development

Run python -m unittest -v on Windows. Tests generate temporary synthetic footage and audio pulses. Contributions with reproducible examples are welcome. MIT licensed. Third-party software and models have their own licenses.
