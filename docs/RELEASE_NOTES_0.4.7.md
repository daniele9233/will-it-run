# Will It Run 0.4.7

**Videos** goes from two local models to four: pi-H3 DWD and 10Eros-Max join MiniMax H3
FL2VA and LTX-2.5. Every one of them also takes a prompt alone (Text-to-Video, new in
0.4.6). The weights are not bundled: each model has its own button that downloads and
verifies its files (size and SHA-256) next to the ones you already have.

## What's new

- **pi-H3 DWD**, a new profile: Lakonik's few-step adapters (4 steps, or a 2-step Turbo
  draft) on the MiniMax H3 base weights you already have, so only two adapters of about
  2 GB each are added. The "decoding without a decoder" step skips the video VAE decoder
  and the generated audio is kept. It needs ComfyUI 0.45.0 or newer and the pinned
  ComfyUI-piFlow node, which the setup panel installs.
- **10Eros-Max v1.0**, a new profile: a community finetune of MiniMax H3 with the 8-step
  Turbo already built in, so there is no Turbo switch. One 22.9 GB INT8 file is added; the
  text encoder and the VAEs are shared with MiniMax H3. It takes keyframes (first and last
  picture, and pictures pinned in between) and plain prompts, runs at 960 × 544 by
  default and keeps the generated audio.
  - On this PC (RTX 4080 SUPER) two keyframes of a lighthouse took 72 seconds for 73
    frames, against 65 seconds for MiniMax H3 with its Turbo LoRA on the same pictures,
    seed and size; a prompt-only run took 64 seconds. One scene and one seed are not a
    ranking: see `docs/VIDEO_STUDIO.md` for what was measured.
  - It is not an official MiniMax release. It falls under the MiniMax H3 community
    licence, which excludes some territories, and under the licences of the models its
    author says it carries traits from. Read them before sharing what it makes.

## Under the hood

- The conditioning shared by MiniMax H3 and 10Eros-Max (first and last picture, pinned
  pictures in between) is one function with unchanged node IDs.
- The progress bar knows the `DWD Decode` step of pi-H3 as decoding.
- Tests cover the new graphs, the manifests (pinned revision, size and SHA-256), the
  profile list and the Text-to-Video recipes of every profile.

The Windows x64 installation bundles the desktop executable and its Python core.
ComfyUI and the video weights are managed separately. The installer and checksum
are attached when the Windows release build completes.
