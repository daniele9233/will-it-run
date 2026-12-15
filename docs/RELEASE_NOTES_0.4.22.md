# Will It Run 0.4.22

This release adds the native Qwen4 Fast, Strata and Inkling chat models and
restores the LM Studio models that had disappeared from the Chat picker after
the Strata 0.2.31 runtime install.

## Changes

- Chat offers installed **Qwen4 Fast**, **Qwen4 Compact · Strata** and
  **Inkling** engines with their profiles and estimated speeds. Qwen4 Fast uses
  its IQ3_XXS model and DFlash2; Inkling exposes computer use, tool calling and
  vision.
- Strata detection prefers the **0.2.31** engine pair (runtime 0.1.79 and
  control 0.1.80), with the 0.1.77 pair kept as fallback. The model remains
  Compact v2 with the DFlash2 spec-3 setup up to 16K context.
- Strata's Python control environments and engines are looked up in
  `D:\Models-Runtime\Qwen4-Strata-512K` as well as beside the model, and
  `WILLITRUN_STRATA_RUNTIME_DIR` overrides the location. Older layouts keep
  working.
- This keeps the LM Studio models folder under Bionic's indexing limit. The
  folder had crossed 7,000 entries when the second Python control environment
  was installed there, so Bionic indexed only its bundled Nomic model and the
  other GGUF models vanished from Chat. After the runtime move,
  `D:\Models` has 3,318 entries and the index contains Qwen3.8 MTP,
  Qwen3.8 Aggressive and the other local models again.

## Verification

On this PC the installed 0.4.22 candidate listed Qwen4 Fast, Strata, Inkling and
the Qwen3.8 MTP and HauhauCS Aggressive MTP models in Chat. LM Studio/Bionic
reported seven indexed models with no errors. Strata loaded from the relocated
0.1.79 engine at 16K and completed a chat turn through the installed core in
about 19 seconds. The full Python, import, TypeScript, ESLint, Vitest and
translation checks passed.

## Installation

Download `WillItRun-0.4.22-Setup-x64.exe` and its `.sha256` file from this
release. Run the installer to update the current-user installation. Settings,
chat history, project memory and separately downloaded models stay in their
existing locations.

The installer contains the desktop app and Python core. LM Studio/Bionic,
ComfyUI, Blender and the native inference engines with their model weights
remain separate local dependencies. The installer is unsigned and Windows may
show SmartScreen.
