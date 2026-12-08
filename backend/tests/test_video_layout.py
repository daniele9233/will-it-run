"""LTX-2.5 Layout to Render: graph, validation, layout intake and the gated adapter, without ComfyUI or network."""
import time
from types import SimpleNamespace

import httpx
import pytest
from pydantic import ValidationError
from tests.test_video import FakeVideoClient, ready_status

from agentfit.events import EventBus
from agentfit.imagegen import layout_automation, ltx25, ltx25_layout, video_setup
from agentfit.imagegen import video_catalog as catalog
from agentfit.imagegen.video import VideoRequest, VideoStudio, workflow

KEY = ltx25_layout.KEY


def files() -> dict[str, str]:
    return {role: name for role, name, _ in catalog.profile(KEY).requirements()}


def request(**values) -> VideoRequest:
    base = {"model_key": KEY, "input_mode": "layout", "layout_video": "layout.mp4", "image": "look.png",
            "prompt": "A stone gateway in a garden at golden hour.", "frames": 73, "width": 1024, "height": 576}
    return VideoRequest(**(base | values))


def nodes(graph: dict, kind: str) -> list[tuple[str, dict]]:
    return [(key, node) for key, node in graph.items() if node["class_type"] == kind]


def test_layout_to_render_reuses_every_ltx_base_file_and_adds_only_the_adapter():
    base = {(a["folder"], a["filename"]) for a in ltx25.assets()}
    layout = {(a["folder"], a["filename"]) for a in ltx25_layout.assets()}
    assert layout - base == {("loras", "ltx-2.5-22b-ic-lora-layout-to-render-1.0.safetensors")}
    assert catalog.FOLDERS["ltx25-layout"] == catalog.FOLDERS["ltx25"]
    adapter = ltx25_layout.adapter_assets()[0]
    assert adapter["gated"] and adapter["repo"] == "Lightricks/LTX-2.5-22b-IC-LoRA-Layout-To-Render"


def test_the_graph_runs_two_distilled_stages_with_the_official_sampler_and_schedules():
    graph = workflow(request(), files(), "job")
    samplers = nodes(graph, "SamplerCustomAdvanced")
    assert len(samplers) == 2
    assert {n["inputs"]["sampler_name"] for _, n in nodes(graph, "KSamplerSelect")} == {"euler_ancestral"}
    sigmas = [graph[n["inputs"]["sigmas"][0]]["inputs"]["sigmas"] for _, n in samplers]
    assert sigmas == [ltx25.SIGMAS, "0.909375, 0.725, 0.421875, 0.0"]
    guiders = nodes(graph, "CFGGuider")
    assert len(guiders) == 2 and all(n["inputs"]["cfg"] == 1.0 for _, n in guiders)
    assert {n["inputs"]["noise_seed"] for _, n in nodes(graph, "RandomNoise")} == {42}
    latent = nodes(graph, "EmptyLTXVLatentVideo")[0][1]["inputs"]
    assert (latent["width"], latent["height"], latent["length"]) == (512, 288, 73)
    assert len(nodes(graph, "LTXVLatentUpsampler")) == 1


def test_the_layout_guides_both_stages_through_the_adapter_and_the_look_still_sits_before_the_clip():
    graph = workflow(request(), files(), "job")
    lora = nodes(graph, "LoraLoaderModelOnly")[0]
    assert lora[1]["inputs"]["lora_name"] == "ltx-2.5-22b-ic-lora-layout-to-render-1.0.safetensors"
    assert lora[1]["inputs"]["strength_model"] == 1.0
    guides = [n for _, n in nodes(graph, "LTXVAddGuide") if "iclora_parameters" in n["inputs"]]
    assert len(guides) == 2  # stage 1 and stage 2 (--stage-2-ic-lora)
    layout = graph[nodes(graph, "ImageFromBatch")[0][0]]["inputs"]
    assert layout == {"image": [nodes(graph, "GetVideoComponents")[0][0], 0], "batch_index": 0, "length": 73}
    assert all(g["inputs"]["frame_idx"] == 0 and g["inputs"]["strength"] == 1.0 for g in guides)
    # the official graph: the Look Still is a guide at RoPE position -1 in both stages, never pasted into frame 0
    looks = nodes(graph, ltx25_layout.LOOK_NODE)
    assert len(looks) == 2
    assert all(n["inputs"]["frame_idx"] == -1 and graph[n["inputs"]["image"][0]]["inputs"]["image"] == "look.png"
               for _, n in looks)
    assert not nodes(graph, "LTXVImgToVideoInplace")
    # every model input passes through the adapter
    assert all(n["inputs"]["model"] == [lora[0], 0] for _, n in nodes(graph, "CFGGuider"))


def test_guides_are_cropped_before_the_upsampler_and_before_decoding_and_the_output_is_silent():
    graph = workflow(request(), files(), "job")
    crops = [key for key, _ in nodes(graph, "LTXVCropGuides")]
    assert graph[nodes(graph, "LTXVLatentUpsampler")[0][0]]["inputs"]["samples"] == [crops[0], 2]
    assert graph[nodes(graph, "VAEDecodeTiled")[0][0]]["inputs"]["samples"] == [crops[1], 2]
    create = nodes(graph, "CreateVideo")[0][1]["inputs"]
    assert "audio" not in create and create["fps"] == 24.0
    assert not nodes(graph, "LTXVAudioVAEDecode") and not nodes(graph, "LTXVEmptyLatentAudio")


def test_the_bundled_guide_node_is_copied_into_the_engine_and_checked_byte_for_byte(tmp_path):
    from agentfit.imagegen.video_setup import KeyframeModelSetup

    engine = SimpleNamespace(install=lambda: SimpleNamespace(root=tmp_path / "ComfyUI"))
    setup = KeyframeModelSetup(engine, tmp_path / "models", [], recommended_vram_gb=16,
                               custom_node=(ltx25_layout.CUSTOM_NODE_NAME, "bundled", ""))
    assert not setup._source_ready()
    setup.prepare()
    installed = tmp_path / "ComfyUI" / "custom_nodes" / ltx25_layout.CUSTOM_NODE_NAME / "__init__.py"
    assert ltx25_layout.LOOK_NODE in installed.read_text(encoding="utf-8")
    assert setup._source_ready()
    installed.write_text("# an older copy", encoding="utf-8")
    assert not setup._source_ready()  # a stale copy is replaced at the next setup


def test_extra_keyframes_land_on_their_frame_with_their_strength_in_both_stages():
    graph = workflow(request(images=["look.png", "mid.png", "end.png"], keyframe_frames=[36, 72],
                             keyframe_strengths=[0.8, 0.6]), files(), "job")
    extra = [n["inputs"] for _, n in nodes(graph, "LTXVAddGuide") if "iclora_parameters" not in n["inputs"]]
    assert [(e["frame_idx"], e["strength"]) for e in extra] == [(36, 0.8), (72, 0.6), (36, 0.8), (72, 0.6)]


def test_seed_42_is_the_default_and_an_explicit_seed_is_kept():
    assert request().seed == 42
    assert request(seed=7).seed == 7


def test_frame_count_snaps_down_to_eight_k_plus_one_as_the_recipe_trims():
    assert ltx25_layout.snap_frames(72) == 65
    assert ltx25_layout.snap_frames(73) == 73
    assert ltx25_layout.snap_frames(504) == 497


@pytest.mark.parametrize("values", [
    {"layout_video": ""},
    {"image": ""},
    {"frames": 72},
    {"width": 1000},
    {"height": 540},
    {"negative": "warped windows"},
    {"duration_seconds": 5},
    {"turbo": True},
    {"keyframe_times": [0.0]},
    {"images": ["look.png", "mid.png"], "keyframe_frames": [36]},
    {"images": ["look.png", "mid.png"], "keyframe_frames": [80], "keyframe_strengths": [1.0]},
    {"images": ["look.png", "a.png", "b.png"], "keyframe_frames": [50, 20], "keyframe_strengths": [1.0, 1.0]},
    {"images": ["look.png", "mid.png"], "keyframe_frames": [36], "keyframe_strengths": [1.5]},
    {"layout_video": "../outside.mp4"},
    {"input_mode": "keyframes"},
])
def test_layout_requests_that_the_recipe_cannot_run_are_refused(values):
    with pytest.raises(ValidationError):
        request(**values)


def test_the_published_1920_by_1088_size_is_allowed_for_layout_only():
    assert (request(width=1920, height=1088).width, request(width=1920, height=1088).height) == (1920, 1088)
    with pytest.raises(ValidationError):
        VideoRequest(model_key=ltx25.KEY, image="a.png", prompt="move", width=1920, height=1088)


def test_other_models_refuse_layout_inputs():
    with pytest.raises(ValidationError):
        VideoRequest(model_key=ltx25.KEY, image="a.png", prompt="move", layout_video="layout.mp4")
    with pytest.raises(ValidationError):
        VideoRequest(model_key=ltx25.KEY, input_mode="layout", layout_video="layout.mp4", image="a.png", prompt="move")


@pytest.fixture
def studio(tmp_path, monkeypatch):
    monkeypatch.setattr("agentfit.imagegen.video_finish.tools", lambda: {"ffmpeg": "fake", "ffprobe": "fake"})
    client = FakeVideoClient()
    client.upload = lambda data, name: name
    result = VideoStudio(SimpleNamespace(client=client, bus=EventBus()), directory=tmp_path / "videos",
                         models_dir=tmp_path / "models")
    for setup in result.setups.values():
        monkeypatch.setattr(setup, "status", ready_status)
    return result


def probe(width=1920, height=1088, fps=24.0, frames=504):
    return lambda source: {"width": width, "height": height, "fps": fps, "frames": frames, "codec": "h264"}


def test_a_layout_upload_reports_size_rate_and_the_frames_the_model_will_use(studio, monkeypatch):
    monkeypatch.setattr("agentfit.imagegen.video_finish.probe", probe(frames=72))
    row = studio.add_layout(b"mp4", "clay.mp4")
    assert row["name"].endswith("clay.mp4")
    assert (row["frames"], row["usable_frames"], row["trimmed_frames"]) == (72, 65, 7)
    assert row["fps_ok"] and row["size_ok"]


def test_generation_refuses_a_layout_it_has_not_measured_a_wrong_rate_too_many_frames_or_stretching(studio, monkeypatch):
    with pytest.raises(ValueError, match="again"):
        studio.generate(request())
    monkeypatch.setattr("agentfit.imagegen.video_finish.probe", probe(fps=30.0))
    name = studio.add_layout(b"mp4", "a.mp4")["name"]
    with pytest.raises(ValueError, match="24 FPS"):
        studio.generate(request(layout_video=name))
    monkeypatch.setattr("agentfit.imagegen.video_finish.probe", probe(frames=40))
    name = studio.add_layout(b"mp4", "b.mp4")["name"]
    with pytest.raises(ValueError, match="40 frames"):
        studio.generate(request(layout_video=name))
    monkeypatch.setattr("agentfit.imagegen.video_finish.probe", probe(width=1024, height=1024))
    name = studio.add_layout(b"mp4", "c.mp4")["name"]
    with pytest.raises(ValueError, match="stretch"):
        studio.generate(request(layout_video=name))


def test_a_layout_generation_records_the_layout_the_frame_mapping_and_no_audio(studio, monkeypatch):
    monkeypatch.setattr("agentfit.imagegen.video_finish.probe", probe())
    name = studio.add_layout(b"mp4", "clay.mp4")["name"]
    studio.generate(request(layout_video=name, images=["look.png", "mid.png"], keyframe_frames=[36],
                            keyframe_strengths=[0.8]))
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and next(iter(studio.jobs.values()))["status"] in ("queued", "running"):
        time.sleep(0.02)
    job = next(iter(studio.jobs.values()))
    assert job["status"] == "done", job["error"]
    row = studio.gallery()[0]
    assert row["request"]["seed"] == 42 and row["request"]["layout_video"] == name
    assert row["runtime"]["layout"]["frames"] == 504
    assert row["runtime"]["keyframe_frames"] == [0, 36] and row["runtime"]["audio"] == "none"


def test_blender_export_and_automatic_references_feed_ltx_in_frame_order(studio, tmp_path, monkeypatch):
    source = tmp_path / "flight.blend"
    source.touch()
    monkeypatch.setattr("agentfit.imagegen.video_finish.probe", probe())

    def export(path, width, height, frames, directory, cancelled):
        assert path == source and (width, height, frames) == (1024, 576, 73)
        assert not cancelled()
        layout = directory / "layout.mp4"
        layout.write_bytes(b"mp4")
        return layout

    def references(_images, name, indices, _prompt, seed, _run_graph, cancelled):
        assert name in studio.layouts and indices == [0, 36, 72] and seed == 42
        assert not cancelled()
        return ["photo0.png", "photo36.png", "photo72.png"], "qwen-image-2.1-int8"

    monkeypatch.setattr(layout_automation, "blender_layout", export)
    monkeypatch.setattr(layout_automation, "generate_references", references)
    result = studio.generate(request(layout_video="", image="", blend_path=str(source), auto_references=3))
    deadline = time.monotonic() + 5
    job = studio.jobs[result["id"]]
    while time.monotonic() < deadline and job["status"] in ("queued", "running"):
        time.sleep(0.02)
    assert job["status"] == "done", job["error"]
    row = studio.gallery()[0]
    assert row["request"]["images"] == ["photo0.png", "photo36.png", "photo72.png"]
    assert row["runtime"]["reference_model"] == "qwen-image-2.1-int8"
    assert row["runtime"]["keyframe_frames"] == [0, 36, 72]
    assert all(n["inputs"]["frame_idx"] == -1 for _, n in nodes(studio.images.client.graph, ltx25_layout.LOOK_NODE))
    with pytest.raises(ValidationError, match="manually"):
        request(auto_references=3)


def gated_asset() -> dict:
    return dict(ltx25_layout.adapter_assets()[0], size=4)


def test_a_gated_adapter_without_a_hugging_face_login_explains_what_the_owner_must_do(tmp_path, monkeypatch):
    monkeypatch.setattr(video_setup, "hub_token", lambda: None)
    setup = video_setup.VideoModelSetup(None, tmp_path, [gated_asset()])
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500))) as client, \
            pytest.raises(ValueError, match="hf auth login"):
        setup._download(gated_asset(), client)


def test_a_gated_adapter_sends_the_login_only_to_hugging_face_and_explains_a_refusal(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(video_setup, "hub_token", lambda: "secret-token")

    def answer(r: httpx.Request) -> httpx.Response:
        seen.append((r.url.host, r.headers.get("authorization")))
        return httpx.Response(403)

    setup = video_setup.VideoModelSetup(None, tmp_path, [gated_asset()])
    with httpx.Client(transport=httpx.MockTransport(answer)) as client, pytest.raises(ValueError, match="refused"):
        setup._download(gated_asset(), client)
    # the hash lookup on the publisher's API is the first call, refused before any byte is fetched
    assert seen == [("huggingface.co", "Bearer secret-token")]


def test_a_gated_adapter_is_verified_against_the_hash_the_publisher_gives_for_the_pinned_revision(tmp_path, monkeypatch):
    import hashlib

    data = b"adapter-bytes"
    digest = hashlib.sha256(data).hexdigest()
    asset = dict(ltx25_layout.adapter_assets()[0], size=len(data))
    monkeypatch.setattr(video_setup, "hub_token", lambda: "secret-token")

    def answer(r: httpx.Request) -> httpx.Response:
        if r.url.path.startswith("/api/models/"):
            assert asset["revision"] in r.url.path
            return httpx.Response(200, json=[{"path": asset["remote_path"], "size": len(data), "lfs": {"oid": digest}}])
        return httpx.Response(200, content=data)

    setup = video_setup.VideoModelSetup(None, tmp_path, [asset])
    with httpx.Client(transport=httpx.MockTransport(answer)) as client:
        setup._download(asset, client)
    assert video_setup.verified_asset(tmp_path, asset)
    bad = dict(asset, filename="other.safetensors")

    def wrong(r: httpx.Request) -> httpx.Response:
        if r.url.path.startswith("/api/models/"):
            return httpx.Response(200, json=[{"path": asset["remote_path"], "size": len(data), "lfs": {"oid": "1" * 64}}])
        return httpx.Response(200, content=data)

    with httpx.Client(transport=httpx.MockTransport(wrong)) as client, pytest.raises(ValueError, match="SHA-256"):
        setup._download(bad, client)
    assert not video_setup.verified_asset(tmp_path, bad)


def test_the_hub_token_comes_from_the_environment_or_the_hf_login_file(tmp_path, monkeypatch):
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.delenv("HUGGING_FACE_HUB_TOKEN", raising=False)
    monkeypatch.setenv("HF_HOME", str(tmp_path))
    assert video_setup.hub_token() is None
    (tmp_path / "token").write_text("from-file\n", encoding="utf-8")
    assert video_setup.hub_token() == "from-file"
    monkeypatch.setenv("HF_TOKEN", "from-env")
    assert video_setup.hub_token() == "from-env"
