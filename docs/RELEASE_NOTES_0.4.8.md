# Will It Run 0.4.8

- **Models** adds Qwen4-35B-A3B in GGML and Unsloth GGUF variants. The full-context
  control requests 1,048,576 tokens from LM Studio and checks the context it reports.
  Direct GGUF downloads now include all shards of a split model.
- **Videos** adds the experimental AnyFlow 2.0 Wan2.1 profile. It uses the official
  four-step scheduler and generates a five-second silent shot from text in its own
  local BF16 CUDA runtime.
- The [technical study](QWEN4_ANYFLOW.md) documents the weights, sources, comparison
  method and hardware bounds. 80 tokens/s with an occupied 1M context and AnyFlow
  generation on a 16 GB RTX GPU remain unverified.

Includes the pi-H3 and 10Eros-Max improvements built in the local 0.4.7.
