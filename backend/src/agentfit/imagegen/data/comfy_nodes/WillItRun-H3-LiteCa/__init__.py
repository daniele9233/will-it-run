"""Bind LiteCa to the native ComfyUI MiniMax H3 text-to-video graph."""

import logging
import sys
from dataclasses import dataclass
from pathlib import Path

import torch
from comfy.cli_args import args as comfy_args
from comfy.k_diffusion.sampling import sample_res_multistep
from comfy.ldm.minimax.model import MiniMaxH3Model, time_shift_sigma
from comfy.ops import CastBiasWeightContext
from comfy.patcher_extension import WrappersMP
from torch.nn import functional as F

# LiteCa is published under Apache 2.0. LICENSE and NOTICE travel in the pinned archive.
# Its binding API is internal to the pinned revision and this node runs only in ComfyUI.
archive = Path(__file__).with_name("LiteCa-1dc8211c685fe6e179313e502573eb12b397dfa5.zip")
source = f"{archive}/{archive.stem}/src"
sys.path.insert(0, source)
try:
    import liteca
    from liteca.backends.model_hooks import bind_model
    from liteca.bindings.model import (
        BlockBinding,
        BlockLayout,
        FeatureTap,
        GateTap,
        ModelInputs,
        StreamLayout,
    )
    from liteca.framework.assembly import assemble
    from liteca.framework.denoising import DenoisingRegion
finally:
    sys.path.remove(source)

if not Path(liteca.__file__).is_relative_to(archive):
    raise ImportError("Will It Run's H3 LiteCa node requires its pinned LiteCa release.")


@dataclass(frozen=True, kw_only=True)
class PackedInputs(ModelInputs):
    modulation: torch.Tensor
    rows: tuple[torch.Tensor, ...]
    time_rows: tuple[int, ...]


class NativeLayout(BlockLayout):
    # ComfyUI represents the packed sequence without a batch axis. LiteCa uses [1, rows, hidden].
    def input_hidden(self, inputs, text_tokens):
        return inputs["x"].unsqueeze(0)

    def output_hidden(self, output, text_tokens):
        return output.unsqueeze(0)

    def skip_output(self, inputs, text_tokens, prediction):
        return inputs["x"] if prediction is None else prediction[0].to(inputs["x"])


class NativeFeature(FeatureTap):
    def select(self, output, text_tokens):
        return output.unsqueeze(0)

    def select_weights(self, weights, inputs):
        tags = inputs.modulation % 3
        return tuple(weight.index_select(0, tags) for weight in weights)


class NativeGate(GateTap):
    def select(self, gates, inputs):
        return tuple(gates[index].index_select(0, inputs.modulation) for index in self.indices)


class NativeReadout:
    """Use the video's and audio's native heads for LiteCa Test-Time Correction."""

    def __init__(self, final, embedding, dtype, heads):
        self.final = final
        self.shift, self.scale = final.adaln_proj(embedding)
        self.dtype = dtype
        self.heads = heads

    def evaluate(self, hidden):
        return torch.cat([
            head((self.final.norm(hidden[0].index_select(0, rows).to(self.dtype)) * (1.0 + self.scale[time])
                  + self.shift[time]).float()).float().flatten()
            for rows, time, head in self.heads
        ])

    def jvp_at(self, full_hidden, direction):
        result = []
        for rows, time, head in self.heads:
            hidden = full_hidden[0].index_select(0, rows).float()
            vector = direction[0].index_select(0, rows).float()
            norm = self.final.norm
            rms = (hidden.square().mean(-1, keepdim=True) + norm.eps).sqrt()
            unit = hidden / rms
            tangent = (vector - unit * (unit * vector).mean(-1, keepdim=True)) / rms
            with CastBiasWeightContext(norm, hidden, offloadable=True) as (weight, _):
                if weight is not None:
                    tangent = tangent * weight
            tangent = tangent * (1.0 + self.scale[time].float())
            with CastBiasWeightContext(head, tangent, offloadable=True) as (weight, _):
                result.append(F.linear(tangent, weight).flatten())
        return torch.cat(result)


class NativeH3Adapter:
    branches = ("cond",)
    stream = "packed"
    stream_names = ("video", "text", "audio")
    reference_precision = "packed"
    shared_gate_basis = True
    additional_schedulers = ()  # ComfyUI derives the audio grid from the video grid.

    def __init__(self, model):
        self.model = model
        layout = NativeLayout(input_mutated=True, hidden_arg="x", embedding_arg="t_emb")
        self.blocks = tuple(BlockBinding(block, layout) for block in model.blocks)
        self.features = tuple(NativeFeature(module) for block in model.blocks for module in (block.attn, block.mlp))
        self.base_gates = tuple(NativeGate(block.adaln_proj, 6, (2, 5)) for block in model.blocks)

    def model_inputs(self, args):
        video, audio = args["x"]
        text, timestep = args["context"], args["timestep"]
        options = args["transformer_options"]
        payload = args.get("minimax_payload") or {}
        layout = payload.get("layout")
        if (video.shape[0] != 1 or layout is None or args.get("denoise_mask") is not None
                or args.get("audio_denoise_mask") is not None or options.get("patches_replace")
                or options.get("cond_or_uncond") != [0] or self.model.final_layer.pdd_steps != 1):
            raise ValueError("LiteCa requires native MiniMax H3 with one unmasked text-to-video sample.")
        segments = {kind: (start, stop) for start, stop, kind in layout.segments}
        if len(layout.segments) != 3 or set(segments) != set(self.stream_names):
            raise ValueError("LiteCa requires MiniMax H3 without keyframes or reference tokens.")
        self.context_dtype = text.dtype
        self.shifts = (
            float(options.get("minimax_h3_sigma_shift_video", self.model.sigma_shift_video)),
            float(options.get("minimax_h3_sigma_shift_audio", self.model.sigma_shift_audio)),
        )
        sigma = (timestep.flatten()[0] / 1000.0).float().clamp(min=1e-6)
        t_video = float(1 - sigma)
        t_audio = float(1 - time_shift_sigma(sigma, *self.shifts))
        native_timesteps = sorted({t_video, t_audio})
        times = tuple(native_timesteps.index(t) for t in (t_video, t_video, t_audio))
        rows = tuple(torch.arange(*segments[name], device=video.device) for name in self.stream_names)
        modulation = torch.empty(layout.seq_len, dtype=torch.long, device=video.device)
        for tag, indices in enumerate(rows):
            modulation[indices] = times[tag] * 3 + tag
        tags = payload.get("text_token_tags")
        if tags is not None:
            modulation[rows[1]] = times[1] * 3 + tags.reshape(-1).to(modulation)
        return PackedInputs(timestep=timestep, latent=video, text_tokens=text.shape[1], conditioning=(text, modulation % 3),
                            layout_key=(video.shape, audio.shape, text.shape), modulation=modulation,
                            rows=rows, time_rows=times)

    def validate_timesteps(self, inputs, timestep, step):
        if not torch.allclose(inputs.timestep.float(), timestep.float(), atol=1e-3):
            raise ValueError(f"LiteCa received an unexpected H3 timestep on step {step + 1}.")

    def gate_tables(self, timesteps):
        sigma = (timesteps.float() / 1000.0).clamp(min=1e-6)
        t_video = (1 - sigma).tolist()
        t_audio = (1 - time_shift_sigma(sigma, *self.shifts)).tolist()
        embedding = self.model._time_embedding(t_video + t_audio, timesteps.device, self.context_dtype)
        cut = len(timesteps) * 3
        tables = ([], [], [])
        for block in self.model.blocks:
            projected = block.adaln_proj(embedding)
            for gate in (projected[2], projected[5]):
                tables[0].append(gate[0:cut:3].float())
                tables[1].append(gate[1:cut:3].float())
                tables[2].append(gate[cut + 2::3].float())
        return tuple(torch.stack(table, dim=1) for table in tables)

    def stream_layouts(self, inputs):
        return tuple(StreamLayout(name, rows, has_readout=name != "text")
                     for name, rows in zip(self.stream_names, inputs.rows, strict=True))

    def _heads(self):
        final = self.model.final_layer
        return ((0, final.video_out), (2, final.audio_out))

    def stream_readouts(self, block_inputs, inputs):
        return {self.stream_names[tag]: self._readout(block_inputs, ((sample_offsets(inputs.rows[tag]),
                inputs.time_rows[tag], head),)) for tag, head in self._heads()}

    def readout(self, block_inputs, *, model_inputs):
        heads = tuple((rows[sample_offsets(rows)], model_inputs.time_rows[tag], head)
                      for tag, head in self._heads() if (rows := model_inputs.rows[tag]).numel())
        return self._readout(block_inputs, heads)

    def _readout(self, block_inputs, heads):
        return NativeReadout(self.model.final_layer, block_inputs["t_emb"], block_inputs["x"].dtype, heads)


def sample_offsets(rows):
    return torch.linspace(0, rows.numel() - 1, min(256, rows.numel()), device=rows.device).long()


class WillItRunH3LiteCa:
    CATEGORY = "model_patches"
    FUNCTION = "patch"
    RETURN_TYPES = ("MODEL",)

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"model": ("MODEL",)}}

    def patch(self, model):
        transformer = model.get_model_object("diffusion_model")
        if type(transformer) is not MiniMaxH3Model:
            raise ValueError("LiteCa requires native MiniMax H3.")
        config = liteca.load_model_config("minimax_h3")
        sampling = model.get_model_object("model_sampling")

        def run(executor, guider, sigmas, extra_args, callback, noise, latent_image=None,
                denoise_mask=None, disable_pbar=False):
            if (executor.class_obj.sampler_function is not sample_res_multistep or guider.cfg != 1.0
                    or denoise_mask is not None or guider.inner_model.diffusion_model is not transformer):
                raise ValueError("LiteCa requires CFG 1, native res_multistep and an unmasked H3 model.")
            region = DenoisingRegion(assemble(NativeH3Adapter(transformer), config))
            region.begin(sampling.timestep(sigmas[:-1]).float(), sigmas[:-1])
            cleanup = []

            def step_index():
                if region.seen:
                    region.commit_step(region.prepare_step())
                return region.expected_step

            # A skip changes ComfyUI's native allocation graph. ComfyUI runs one prompt at a time.
            compiler_disabled = comfy_args.disable_comfy_compiler
            comfy_args.disable_comfy_compiler = True
            try:
                bind_model(region, step_index, cleanup)
                result = executor(guider, sigmas, extra_args, callback, noise, latent_image, denoise_mask, disable_pbar)
                if region.expected_step != len(sigmas) - 2:
                    raise RuntimeError("The H3 sampler ended before LiteCa completed.")
                region.commit_step(region.prepare_step())
                full = sum(region.schedule.is_anchor(step) for step in range(len(sigmas) - 1))
                logging.info("Will It Run H3 LiteCa completed %s full steps and %s cache steps.",
                             full, len(sigmas) - 1 - full)
                return result
            finally:
                comfy_args.disable_comfy_compiler = compiler_disabled
                region.reset()
                for restore in reversed(cleanup):
                    restore()

        patched = model.clone()
        patched.add_wrapper_with_key(WrappersMP.SAMPLER_SAMPLE, "willitrun_h3_liteca", run)
        return (patched,)


NODE_CLASS_MAPPINGS = {"WillItRunH3LiteCa": WillItRunH3LiteCa}
NODE_DISPLAY_NAME_MAPPINGS = {"WillItRunH3LiteCa": "Will It Run LiteCa (MiniMax H3)"}
