# Will It Run 0.4.20

This release publishes the local 0.4.18–0.4.19 work together with the Inkling,
context and Italian ECC updates.

## Changes

- Inkling 2 Mini IQ3_S is selectable in Chat when its local GGUF and compatible
  llama.cpp server are installed. Its BF16 projector enables image attachments
  and the visual Blender workflows.
- Inkling shares project memory, tool approvals and Blender MCP with the other
  local chat models. A saved scene and durable notes survive subsequent turns
  and reopening the project database.
- Context can be selected for each Chat model and before loading a model in the
  model detail panel. New chats and Model Settings start at 128K, bounded by
  the model or provider limit. The earlier 8K settings default migrates to 128K.
- Fixed context choices also size the conversation history budget. Cloud context
  choices bound the app's input budget within the configured provider cap.
- All 157 ECC picker entries have Italian display names and descriptions.
  Guide IDs, command names and pinned upstream guide contents are retained.
- Chat displays per-turn model, speed, time and available cost information.
  Tool activity shows readable summaries, scripts and diffs. The local
  Qwen4 Fast and Strata changes include 128K operation, context reporting and
  releasing competing GPU engines before a model switch.

## Verification

The local integration trials on an RTX 4080 SUPER verified Inkling at 128K,
an image question, Blender scene creation and saving, switching to 64K, and
recalling a saved preference after reopening the database without chat history.
The source checks cover the Python backend, import contracts, TypeScript,
ESLint, Vitest and translation catalogs. The release workflow repeats the full
checks before building and publishing its installer and SHA-256 checksum.

## Installation

Download `WillItRun-0.4.20-Setup-x64.exe` and its `.sha256` file from this release.
Run the installer to update the existing current-user installation. Settings,
chat history, project memory and separately downloaded models remain in their
existing data locations.

The installer contains the desktop app and Python core. LM Studio, ComfyUI,
Blender and native inference engines with their model weights are separate local
dependencies. Inkling installation paths and overrides are documented in
`docs/LM_STUDIO.md`. The installer is unsigned and Windows may show SmartScreen.
