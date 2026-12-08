# Will It Run 0.4.13

- **Qwen4 in Chat.** Use Qwen4 35B-A3B Compact with the dedicated local Strata
  runtime and a 524,288-token context window shared by the prompt and response.
  Existing Qwen4 Strata conversations retain their model key. The portable Windows
  build processed 520,129 input tokens and retrieved a marker from that input on
  a GeForce RTX 4080 SUPER with 16 GB of VRAM.
- **Layout to Render.** Start with the nine-second first-person Blender flight
  through skyscrapers or load a 24 FPS layout video. The example uses a single
  camera and three matched photographic references at the first, middle and last
  frames. Custom scenes can use an MP4 layout or Blender project and generate
  references through a local Qwen-Image 2.1 edit workflow.
- **TRELLIS.2.** Installation discovery can recover an existing runtime from a
  registered WSL distribution. Will It Run verifies the weights before saving
  the selected distribution.
- **Desktop version.** The installed desktop version appears in the lower-left
  sidebar.

## Windows files

The x64 installer and its SHA-256 checksum are built by the release workflow.
`FPV-Skyscrapers.zip` contains the Blender project, motion guide, three
reference frames and completed LTX preview.

Model weights and the Strata runtime are installed separately. Set
`WILLITRUN_STRATA_DIR` to the Strata directory if it is outside
`D:\workspace\Qwen4-Strata-512K`. The directory contains
`Qwen4-35B-A3B-Compact.strata`, `control/python/python.exe`,
`runtime/strata-q4-lite.exe` and the matching `tokenizer/` files. Place
`Qwen4-35B-A3B-PLE-Q4.gguf` alongside the compact model, or use the existing
`D:\Models\strata-engine\Qwen4-35B-A3B-Strata` location.
