# Will It Run 0.4.9

- **Videos** adds LTX 2.5 Layout to Render. A Blender layout sets camera motion and geometry,
  while an aligned Look Still sets the appearance. It shares the LTX-2.5 base files and preserves
  the layout's timing in the silent output.
- **ComfyUI** loads the shared video folders even when started outside Will It Run. Restart
  requires a readable, idle queue and verifies the configured entrypoint before stopping an
  external process. RelayVSR shows when the verified weights still need to be loaded by ComfyUI.
- The release includes the Qwen4-35B-A3B catalog and full-context control, experimental AnyFlow
  2.0 Wan2.1 text-to-video, pi-H3 DWD and 10Eros-Max. The Qwen4 throughput target at a filled 1M
  context and the AnyFlow run on a 16 GB GPU remain unverified.

The Windows x64 installer includes the desktop executable and the Python core.
ComfyUI and the model weights are managed separately.
