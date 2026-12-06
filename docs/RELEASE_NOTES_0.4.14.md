# Will It Run 0.4.14

- Qwen4 35B-A3B Compact can analyze up to four PNG or JPEG images per Chat turn when its local Strata engine supports vision and the matching Vision file is installed. Each attachment can be up to 5 MB.
- Chat can run Blender tools with Qwen4 Compact. Connect a folder to save `Scene.blend` there, and use **Open scene** to inspect the result in Blender. Blender Python follows the Chat approval settings.
- Chat offers a per-turn context selector and shows token usage for the current model call. Qwen4 Compact supports up to 512K in this integration.
- Arena lists Qwen4 Compact and shows loaded embedding models alongside other models when asking for consent to unload them.

## Install on Windows

Download `WillItRun-0.4.14-Setup-x64.exe` from this release and compare its SHA-256 with the checksum asset. Open the installer to install or upgrade Will It Run for the current Windows user. The installer is unsigned and Windows SmartScreen may show a warning.

Vision requires a compatible local Strata engine and `Qwen4-35B-A3B-Vision.strata` beside `Qwen4-35B-A3B-Compact.strata`. Will It Run uses the configured `WILLITRUN_STRATA_DIR`, or the existing local Strata installation at `D:\workspace\Qwen4-Strata-512K`. Use **Attach images** in Chat to send a reference image. Attachments apply to the turn that sends them.
