"""Entry point run by AnyFlow's isolated interpreter. Its ML dependencies are local to that runtime."""
from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> None:
    sys.path.insert(0, sys.argv[1])

    import torch
    from diffusers.utils import export_to_video
    from far.models import set_model_attention_backend
    from far.models.transformer_wan_anyflow2_model import WanAnyFlow2Transformer3DModel
    from far.pipelines.pipeline_wan_anyflow2 import WanAnyFlow2Pipeline
    from far.schedulers.scheduling_flowmap_euler_discrete import FlowMapDiscreteScheduler
    from far.utils.lora_util import filter_learnable_module
    from peft import LoraConfig, get_peft_model

    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise RuntimeError("AnyFlow needs a CUDA GPU with BF16 support.")
    if len(sys.argv) == 2:
        return
    base, adapter, request, output = sys.argv[2:]
    parameters = json.loads(Path(request).read_text(encoding="utf-8"))

    with torch.inference_mode():
        pipe = WanAnyFlow2Pipeline.from_pretrained(
            base, transformer=None, torch_dtype=torch.bfloat16, local_files_only=True,
            scheduler=FlowMapDiscreteScheduler(shift=10.0, final_step_size_scale=0.3, shift_terminal=None),
        )
        # Release the text encoder before loading the much larger denoiser.
        prompt_embeds, _ = pipe.encode_prompt(
            parameters["prompt"], do_classifier_free_guidance=False, max_sequence_length=512,
            device=torch.device("cpu"),
        )
        pipe.register_modules(text_encoder=None, tokenizer=None)
        transformer = WanAnyFlow2Transformer3DModel.from_pretrained(
            base, subfolder="transformer", torch_dtype=torch.bfloat16, local_files_only=True,
        )
        transformer.setup_continuous_basis_model(num_horizon_basis=128, shift=10.0)
        set_model_attention_backend(transformer, "native")
        targets = filter_learnable_module(transformer, ["attn1", "attn2", "ffn", "proj_out"])
        model = get_peft_model(
            transformer, LoraConfig(r=256, lora_alpha=256, target_modules=targets, lora_dropout=0, bias="none"),
            adapter_name="real", autocast_adapter_dtype=False,
        )
        state = torch.load(adapter, map_location="cpu", weights_only=True, mmap=True)["ema"]
        missing, unexpected = model.load_state_dict(state, strict=False)
        if unexpected or any("lora_" in key for key in missing):
            raise ValueError("The published AnyFlow adapter did not match the Wan transformer.")
        del state
        model.requires_grad_(False).eval()
        pipe.register_modules(transformer=model)
        pipe.vae.enable_tiling()
        # The Wan transformer exceeds 16 GiB on its own. Move blocks and preserve BF16 compute.
        pipe.enable_group_offload(
            onload_device=torch.device("cuda"), offload_device=torch.device("cpu"),
            offload_type="block_level", num_blocks_per_group=2,
        )
        video = pipe(prompt_embeds=prompt_embeds.to("cuda"), width=parameters["width"], height=parameters["height"],
                     num_frames=81, num_inference_steps=4, guidance_scale=1.0,
                     generator=torch.Generator("cpu").manual_seed(parameters["seed"])).frames[0]
        export_to_video(video, output, fps=16)


if __name__ == "__main__":
    main()
