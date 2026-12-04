# Qwen4 and AnyFlow 2.0 on a 16 GB RTX GPU

Reviewed 2026-12-04 for Windows 11, RTX 4080 SUPER and 32 GB of system RAM. The GPU reported
16,376 MiB total and 14,878 MiB free during the hardware check. Other processes affect the usable
budget. The measurements below from publishers apply to their own configurations.

## Qwen4-35B-A3B

Qwen publishes a 1,048,576-token limit. There are 35B main parameters with about 3B active per
token, a separate per-layer n-gram table of about 20B parameters, and an optional MTP head.
Ten layers use Qwen Sparse Attention (QSA). The other thirty use Gated DeltaNet.
QSA reduces the tokens attended to in each step while the engine still needs the required
context state. See the [Qwen model card](https://huggingface.co/Qwen/Qwen4-35B-A3B),
[config](https://huggingface.co/Qwen/Qwen4-35B-A3B/blob/main/config.json) and
[llama.cpp model release](https://huggingface.co/ggml-org/Qwen4-35B-A3B-GGUF).

| GGUF | Published size on disk | Quality and placement |
| --- | ---: | --- |
| ggml-org Q4_K_M | 36.0 GB | Calibrated 4-bit starting point. The publisher reports 21.9 GB resident before KV with lazy n-gram loading and KL divergence 0.1252 versus BF16 on 20 × 512 tokens. Requires split placement on 16 GB. |
| Unsloth UD-IQ4_XS | See the linked shard listing | Alternative 4-bit candidate to compare with the 3090 report. The speed and quality on the 4080 SUPER at 1M need measurement. |
| ggml-org Q6_K | 51.0 GB | A quality reference. Publisher reports 29.2 GB resident before KV and KL divergence 0.0479 on the same short test. CPU or disk offload eats into the throughput margin. |
| ggml-org Q8_0 | 59.4 GB | Publisher reports 37.6 GB resident and KL divergence 0.0359. More useful here as a reference on a machine with more memory. |

Sources are the [GGML quality and memory table](https://huggingface.co/ggml-org/Qwen4-35B-A3B-GGUF)
and [Unsloth shard listing](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/main/UD-IQ4_XS).
The short KL comparison does not measure long-context retrieval, tool use or Italian prose.

At 1,048,576 tokens, ten layers with two KV heads of dimension 256 need **10 GiB of raw
8-bit K/V values** (about 10.6 GiB with Q8_0 scales), excluding QSA index state,
compute buffers, auxiliary weights and MTP. This is a geometry estimate for ordinary
K/V storage. The [vLLM report](https://vllm.ai/blog/2026-12-04-qwen4-35b-a3b) reports 8 GiB
for its specialized NVFP4 cache on supported hardware. That result cannot be assumed on
this Windows/Ada runtime. The reported 3090 example used 256K and nearly filled 24 GB.
The 3090 throughput cannot validate a 1M window on 16 GB.

### App and measurement

- In **Models**, search for `Qwen4-35B-A3B`. The catalog knows the two publishers offline and
  resolves the current file list, sizes, and hashes through the Hub. The direct downloader
  queues every model shard. The full-context checkbox sends the exact request and checks the
  context value LM Studio returns. Ordinary loads retain their existing fit-based settings.
  The catalog entry appears before installation. The installed filter shows Qwen4 after its GGUF
  files have downloaded and the LM Studio runtime reports the model.
- Confirm that the installed LM Studio engine recognizes the `qwen4exp` GGUF architecture.
  The available local LM Studio runtime could not be exercised during this review. A GGUF's native
  context limit is a model capability and does not attest to an engine's ability to allocate it.
- Upstream [llama.cpp](https://huggingface.co/blog/qwen4#llamacpp) has documented Qwen4 support.
  For tuning, use a Windows CUDA build with Qwen4 and
  [MoE expert caching](https://github.com/ggml-org/llama.cpp/blob/master/docs/moe-cache.md).
  The ggml-org MTP weights are a sidecar. Upstream `-hf` can select it when
  `--spec-type draft-mtp` is enabled. The existing LM Studio auto-MTP path recognizes
  embedded prediction heads, so test the external sidecar with llama.cpp.
- Tune at 32K and 128K first. Compare Q4_K_M and UD-IQ4_XS, MTP off and 2–3 draft
  tokens, and CPU MoE with the largest expert cache that leaves room for context and
  buffers. Measure Q8 K/V as a quality baseline wherever supported. A smaller cache or
  CPU KV can make testing 1M feasible at the expense of quality or decode speed.
  Treat any KV quantization at 1M as a separate configuration in the results.

On a local `llama-server` started with one slot and the target context, use distinct UTF-8 text
files containing real code and prose. Each file must have enough tokens to fill the window.
The script submits that much input with cache reuse disabled and records prefill and decode
separately. Exit 1 means at least one workload missed the speed target. Exit 2 means the
run could not establish the requested conditions.

```powershell
python -X utf8 scripts/benchmark_long_context.py code.txt prose.txt --context 1048576 --decode 256 --target 80
```

Record CUDA build, variant and revision, KV precision, MTP acceptance, peak VRAM/RAM and decode
speed across several cold runs. Validate retrieval near the beginning, middle and end of
the prompt and code/tool-call correctness against the higher precision baseline.
A reserved 1M slot with little input is useful for capacity checks only.

### Downloaded Q4_K checkpoint checked on 2026-12-04

The owner's downloaded files were inspected in `D:\Models\ggml-org\Qwen4-35B-A3B-GGUF`.
These are a split Q4_K checkpoint and a separate vision projector.

| File | Bytes on disk | Header observation |
| --- | ---: | --- |
| `Qwen4-35B-A3B-Q4_K-00001-of-00003.gguf` | 10,948,032 | `qwen4exp`, split 0 of 3, 0 tensors, tokenizer and model metadata |
| `Qwen4-35B-A3B-Q4_K-00002-of-00003.gguf` | 27,989,660,224 | Split 1 of 3, 118 tensors |
| `Qwen4-35B-A3B-Q4_K-00003-of-00003.gguf` | 4,897,230,240 | Split 2 of 3, 764 tensors |
| `mmproj-Qwen4-35B-A3B-Q8_0.gguf` | 614,194,208 | `clip` vision architecture, 334 tensors |

The three model shards declare 882 tensors in total, matching their combined tensor counts.
The first shard declares 40 layers and a native context of 1,048,576 tokens. No embedded
MTP-head declaration was found in the inspected metadata. Open the first model shard with
a compatible runtime so it can resolve the other two shards. Keep the projector alongside
the model for vision. This inspection checked headers and file lengths only. It did not
compare whole-file checksums against a pinned publisher revision.

The local executable `D:\LMStudio\llama-cpp\b11146-cuda12\llama-cli.exe` reports build
11146, commit `7fe450e19`. A single-turn test was attempted with a 4,096-token context,
a 256-token output limit, automatic GPU fitting, Flash Attention, Q8_0 K/V cache and
reasoning disabled. The prompt was:

> Scrivi in italiano una guida pratica di almeno 400 parole per diagnosticare un servizio
> Linux che non si avvia con systemd. Includi comandi e spiegazioni. Non usare strumenti esterni.

Model loading failed with `error loading model vocabulary: unknown pre-tokenizer type: 'qwen4'`.
Generation did not start. Generation speed, time to first token and allocated context remain
unmeasured. This attempted short-context test establishes no performance result at 1M.

The configured models folder was detected as `D:\Models`. Both the user CLI and the CLI
bundled with Bionic failed to connect to their local service. Starting Bionic in service mode
and starting the daemon did not establish a CLI connection. The session also could not resolve
`api.github.com`, preventing a direct download of an updated llama.cpp executable. About
14,357 MiB of GPU memory was occupied and only 4.05 GiB of system RAM was available at the
initial check.

### Windows CUDA benchmark on the RTX 4080 SUPER and 32 GB RAM

llama.cpp [b12977](https://github.com/ggml-org/llama.cpp/releases/tag/b12977), commit
`1579b0254`, loads the 882 tensors and generates text from the same three Q4_K shards.
Both Windows CUDA 12.4 archives passed the release SHA-256 checks before extraction.
The tests used the systemd prompt above in a single slot, Q8_0 K/V, Flash Attention,
and disabled reasoning. The 4,096-token server run used 65 input tokens and generated
256 output tokens from a cold prompt cache.

| Placement and runtime | Slot context | Prompt tok/s | Generation tok/s |
| --- | ---: | ---: | ---: |
| Automatic fitting and lazy PLE, CLI | 4,096 | 12.0 | 16.1 |
| All experts on CPU and 10 GiB MoE cache, CLI | 4,096 | 4.4 | 17.9 |
| 22 CPU expert layers, 3 GiB MoE cache, lazy PLE, CLI | 4,096 | 26.6 | 51.8 |
| 24 CPU expert layers, 4,352 MiB MoE cache, CPU share 0.5, lazy PLE, server | 4,096 | 42.37 | 63.24 |
| 20 CPU expert layers, 2,560 MiB MoE cache, pinned host weights, server | 4,096 | 84.77 | 84.48 |
| 20 CPU expert layers, 2,048 MiB MoE cache, pinned host weights, server | 65,536 | 756.76 | 67.84 |

The first two runs used the CLI's default sampling and ran while memory availability was
changing. The later runs used greedy sampling, backend sampling and a batch of 1,024
with microbatch 512. The 84.48 tok/s run placed 11,221 MiB of weights in GPU memory,
9,155 MiB in page-locked host memory (`CUDA_Host`) and 10,987 MiB in ordinary CPU memory.
All layers used GPU offload with the experts of 20 layers explicitly placed in host memory.
`--load-mode none --lazy-mode off` keeps the PLE table resident and lets CUDA access the
host experts through pinned buffers. This placement uses more RAM than lazy loading.

For the 65,536-token slot, project documentation prefixed the same question. The complete
request contained 44,572 input tokens, zero reused tokens, and 256 generated tokens.
Prompt evaluation took 58.90 s and generation took 3.76 s. The two CUDA KV buffers totaled
850 MiB. Relative to the short profile, the server ran with `-c 65536 --moe-cache-mib 2048
--ctx-checkpoints 0`. The 80 tok/s threshold passed on the short prompt and missed on the
44,572-token prompt. No 1M-token run was performed.

Reproduce the short-context profile with the first split file:

```powershell
& 'D:\SotwareKikko\tools\llama-cpp-qwen4-b12977\llama-server.exe' `
  -m 'D:\Models\ggml-org\Qwen4-35B-A3B-GGUF\Qwen4-35B-A3B-Q4_K-00001-of-00003.gguf' `
  -c 4096 -np 1 -b 1024 -ub 512 -fa on -ctk q8_0 -ctv q8_0 `
  -ngl all -ncmoe 20 --moe-cache-mib 2560 --moe-cache-cpu-share 0 `
  --load-mode none --lazy-mode off --backend-sampling --temp 0 --reasoning off `
  --host 127.0.0.1 --port 8080 --offline
```

[Abemelech's RTX 4080 SUPER report](https://x.com/AbemelechM/status/2128730824765825213)
used Strata's Qwen4 engine and Unsloth UD-Q3_K_XL with an IQ4_NL PLE table. The author
reported 109.5–123.3 tok/s, 128K configured context, a separate 44.5K prompt test and
98.7% expert-cache hits. The [Linger AI report](https://x.com/HeyLingerAI/status/2128853801314685070)
used PolyStrata and a Q3 checkpoint. [Strata 0.2.26](https://github.com/Niko1221/Strata/releases/tag/v0.2.26)
ships a Windows Qwen4 engine, with up to 1M context for the supported Unsloth GGUF files.
The Windows direct download was blocked in the managed browser. These third-party results
were not reproduced with Strata on this PC. A short prompt inside a 4,096-token slot
does not establish 80 tok/s with a million tokens in use.

## AnyFlow 2.0

AnyFlow 2.0 distills a teacher's diffusion trajectories using distributional trajectory regression.
Its adapters depend on a matching base model, learned curvature head and FlowMap scheduler.
The [NVIDIA paper, Tables 7 and 8](https://arxiv.org/html/2612.05524v1) reports Wan2.1
VBench Overall 85.02 at 4 network evaluations against 83.58 for its teacher at 50 × 2.
The two reported diversity measures are below the teacher. The result describes the authors'
480p test, with no evidence of equal speedup in end-to-end rendering or relative to WAN 2.2
Lightning. Text encoding, weight transfers, VAE decoding and export still take time.

| Official adapter | Source task | Integration status |
| --- | --- | --- |
| Wan2.1 T2V 14B | Prompt-only silent video | Experimental local Videos profile. Uses the reference four-step schedule, CFG 1, 16 FPS and 81 frames. |
| H3 T2VA and Ref2VA | Video with audio, with or without references | The upstream recipes use the H3 Diffusers transformers and dedicated scheduler. The installed ComfyUI FL2VA INT8 weights are a different target. |
| FLUX.1 Dev and FLUX.3 Klein Base | Text-to-image | The official adapters target distinct pipelines. FLUX.3 uses a separate prompt upsampler. Existing ComfyUI/GGUF weights have no validated path to these adapters here. |

See the [official adapters](https://huggingface.co/guyuchao/AnyFlow2-LoRA-Collections)
and [pinned code](https://github.com/NVlabs/AnyFlow/tree/3deb480a02af6572ad67c03ea7aece47decffb99/AnyFlow2.0).

Select **AnyFlow 2.0 · Wan2.1 14B · BF16** in **Videos**. Its setup verifies the base
snapshot and only the Wan adapter and prepares a private Python/CUDA environment.
The default location is `D:\Models\video\anyflow2`. The published Wan Diffusers repository
is about 80.4 GB on disk, before the adapter, environment and the existing safety reserve.
The snapshot download verifies file lengths and hashes against an immutable Hub revision.
The installer carries the integration code. Weights and the isolated runtime download on
explicit setup. See the [Wan file tree](https://huggingface.co/Wan-AI/Wan2.1-T2V-14B-Diffusers/tree/main).

Text encoding runs before loading the transformer. Diffusers moves denoiser blocks between
host RAM and CUDA and uses tiled VAE decoding. This keeps BF16 compute and reduces the
GPU memory peak, with a CPU RAM and transfer cost. The app supports the 832 × 480 reference
size and its portrait orientation with a five-second export to the existing video gallery.
The initial render must verify peak RAM/VRAM, local setup, motion consistency and MP4 output.
Compare the same prompt and seed against WAN 2.2 Lightning at matched native size and length.

In this session PowerShell could not resolve the Hub or GitHub. No new weights were downloaded
and no Qwen decode or AnyFlow video was measured on the RTX 4080 SUPER. The observed free
space on D: was about 94 GB before development scratch files. The Wan snapshot and the
app's reserve already exceed that figure.
