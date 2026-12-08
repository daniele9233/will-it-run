# Will It Run 0.4.17

This release brings the local Qwen4 engines and the work from the 0.4.8–0.4.16 line together.

## What's new

- **Qwen4 35B-A3B Fast** (`qwen4_fast`) in Chat and the Arena. The native IQ3_XXS engine uses a 16K context, INT8 KV, DFlash2/hybrid drafting and an OpenAI-compatible local server. Will It Run starts it on the first message and stops it after ten idle minutes or when the app closes. The 25 GB engine and weights are not bundled: they are detected under `D:\Models\qwen4_fast` (override with `WILLITRUN_QWEN4_FAST_DIR`). The installation, the sm_89 prefill patch and the measured numbers are in `D:\Models\qwen4_fast\README-INSTALL.md`.
- **Qwen4 Compact with Strata** in Chat: up to 512K context, Qwen4 Vision, Blender tools, and a resident engine that reuses the KV prefix across turns. The Strata installation and its Vision file stay local and are not bundled.
- **Blender MCP**: inspect, create and modify Blender scenes from Chat, with the scene saved in the connected workspace and previewed in the conversation.
- **ECC skills and workspace skills**: choose guides in Chat; the app reads workspace `SKILL.md` files and the pinned ECC catalog.
- **AnyFlow 2.0 Wan2.1** text-to-video, **LTX 2.5 Layout to Render**, the Qwen4 catalog/full-context control and the 0.4.8–0.4.14 video and model work are included.
- **Video and 3D fixes** from the same line: ComfyUI folder sharing, external engine restart checks, RelayVSR status, TRELLIS setup and previews, and the layout assets used by the Layout to Render panel.

## Notes

- The installer contains the desktop app and the Python core. ComfyUI, LM Studio, the model weights and the local Qwen4/Strata engines are separate and are never installed by the installer.
- Qwen4 Fast needs a one-time local build on Windows with CUDA; it is optional. The release does not publish those 25 GB weights.
- Qwen4 Compact with Strata needs the local Strata installation at `WILLITRUN_STRATA_DIR` or the existing `D:\workspace\Qwen4-Strata-512K`; the 512K profile is powerful but the 16K profile is the stable one on a 16 GB card.
- The Windows installer is unsigned, so SmartScreen warns on first run.
