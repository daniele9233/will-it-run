# Will It Run 0.4.21

This release publishes the active image and video studio model lists together
with the optional MiniMax H3 LiteCa integration.

## Changes

- The Images studio offers KreaNoct V4 INT8. Qwen-Image 2.1 is no longer an
  active generation profile. Its files stay on disk, and earlier pictures and
  history remain available.
- The active image model also governs catalog imports, component downloads and
  model routes, so a removed profile cannot be selected through the API.
- The Videos studio offers MiniMax H3 FL2VA for generation from text or
  keyframe pictures. 10Eros-Max, LTX-2.5, AnyFlow 2.0 and LTX 2.5 Layout to
  Render are no longer active profiles. Layout to Render is removed from the
  desktop UI and API. Existing gallery entries, prompts and collections keep
  playing and exporting their media; a removed recipe cannot be generated again
  until an available model is chosen.
- MiniMax H3 FL2VA in Text-to-Video mode with Turbo off now offers the optional,
  experimental **LiteCa** control. The setup installs the pinned, verified
  LiteCa source archive and the Will It Run ComfyUI node; ComfyUI must start or
  restart to load them. The selected mode is saved with each clip. The regular
  MiniMax H3 setup and default output are unchanged when LiteCa is off.
- RelayVSR remains available for existing videos.

## Local comparison

On the RTX 4080 SUPER, the same prompt and seed were run at 640 × 384,
73 frames and 20 steps. ComfyUI reported 39.20 seconds for the standard render
and 31.03 seconds with LiteCa. Both clips contain generated video and audio.
This is one short scene with no reconstruction quality score.

## Verification

On this PC, the 0.4.21 candidate showed KreaNoct as the only Images model and
MiniMax H3 FL2VA as the only Videos model. A 5-second Text-to-Video recipe at
960 × 544 and 20 steps with LiteCa produced a 1920 × 1080 clip with generated
audio; the saved clip recorded `liteca: true` and **Reuse settings** restored
the selected LiteCa mode. KreaNoct produced an 800 × 800 test image in
10.3 seconds.

The source checks cover the Python backend, import contracts, TypeScript,
ESLint, Vitest and translation catalogs. LiteCa setup and workflow behavior,
the active studio lists, removed profile routes and historical collection
access are covered by the backend tests. The release workflow repeats the
complete checks before building and publishing its installer and SHA-256
checksum.

## Installation

Download `WillItRun-0.4.21-Setup-x64.exe` and its `.sha256` file from this release.
Run the installer to update the existing current-user installation. Settings,
chat history, project memory and separately downloaded models remain in their
existing data locations.

The installer contains the desktop app and Python core. LM Studio, ComfyUI,
Blender and native inference engines with their model weights are separate local
dependencies. The installer is unsigned and Windows may show SmartScreen.
