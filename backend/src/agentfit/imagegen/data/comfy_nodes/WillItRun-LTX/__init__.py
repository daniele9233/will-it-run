"""Will It Run: one LTX guide node for ComfyUI, installed by the Layout to Render setup.

ComfyUI's core LTXVAddGuide reads a negative frame_idx as "counted back from the end of the clip". The official
Layout to Render recipe (Lightricks' LTXAddVideoICLoRAGuide, `resolve_frame_idx`) reads it as a RoPE position before
the clip: the Look Still sits at -1, next to the first generated frame without occupying its slot, and still guides
the attention. This node is the core node with exactly that one difference; everything else (encoding, dilation,
append_keyframe, the attention entry) is the core implementation.
"""
from __future__ import annotations

from comfy_api.latest import ComfyExtension, io
from comfy_extras import nodes_lt
from typing_extensions import override


class WillItRunLTXVReferenceGuide(nodes_lt.LTXVAddGuide):
    @classmethod
    def define_schema(cls) -> io.Schema:
        schema = super().define_schema()
        schema.node_id = "WillItRunLTXVReferenceGuide"
        schema.display_name = "LTXV Reference Guide (RoPE position before the clip)"
        schema.category = "WillItRun"
        return schema

    @classmethod
    def execute(cls, positive, negative, vae, latent, image, frame_idx, strength, attention_mask=None,
                iclora_parameters=None) -> io.NodeOutput:
        if frame_idx >= 0:
            return super().execute(positive, negative, vae, latent, image, frame_idx, strength,
                                   attention_mask=attention_mask, iclora_parameters=iclora_parameters)
        scale_factors = vae.downscale_index_formula
        latent_image = latent["samples"]
        noise_mask = nodes_lt.get_noise_mask(latent)
        _, _, _, latent_height, latent_width = latent_image.shape
        factor = cls.get_reference_downscale_factor(iclora_parameters)
        _, guide = cls.encode(vae, latent_width, latent_height, image[:1], scale_factors, factor)
        positive, negative, latent_image, noise_mask = cls.attach_guide_latent(
            positive, negative, latent_image, noise_mask, guide, frame_idx, strength, scale_factors,
            latent_downscale_factor=factor, causal_fix=True, attention_mask=attention_mask)
        return io.NodeOutput(positive, negative, {"samples": latent_image, "noise_mask": noise_mask})


class WillItRunLtxExtension(ComfyExtension):
    @override
    async def get_node_list(self) -> list[type[io.ComfyNode]]:
        return [WillItRunLTXVReferenceGuide]


async def comfy_entrypoint() -> WillItRunLtxExtension:
    return WillItRunLtxExtension()
