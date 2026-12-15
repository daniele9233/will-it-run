"""The Benchmark suite: what it asks and how each task is checked.

Four areas, none of them trivia: 3D modelling in Blender, an agent that really drives a
browser and the file system, vision on screenshots, charts and frame sequences, and design
and code whose result is opened in a real browser or run against tests. Every task carries a
title, a prompt, a time budget and a spec with the checks the code knows how to make. A task
whose tool is missing on this PC is *skipped*, never failed; a creative result gets a score
from the checks plus the person's own vote (1-5 stars) when they give one.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from agentfit.benchmark import fixtures

SUITE_ID = "willitrun-benchmark"
SUITE_VERSION = "1.1.0"

# Area order is the radar's order.
AREAS: tuple[str, ...] = ("blender", "agent", "vision", "design")


@dataclass(frozen=True)
class TaskDef:
    key: str
    area: str
    kind: str
    title: str
    hint: str
    prompt: str
    timeout_s: int = 180
    needs: tuple[str, ...] = ()
    spec: dict[str, Any] = field(default_factory=dict)
    default: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key, "area": self.area, "kind": self.kind, "title": self.title, "hint": self.hint,
            "prompt": self.prompt, "timeout_s": self.timeout_s, "needs": list(self.needs), "spec": dict(self.spec),
            "default": self.default,
        }


GEAR_PROMPT = """You are an expert Blender technical artist. Write one self-contained Python script for Blender 5.3 (bpy) that builds this scene in a fresh, empty scene:

- Two spur gears that mesh correctly: gear A with 12 teeth and gear B with 6 teeth, both with module m = 2 mm, pressure angle 20 degrees, thickness 4 mm.
- The pitch circles must be tangent: put the gear centers at the right center distance, m * (zA + zB) / 2, on the X axis, and rotate gear B so its teeth sit in the gaps of gear A (not on its teeth).
- One shaft passing through the center of both gears, along Z.
- Give the objects clear names ("Gear_A", "Gear_B", "Shaft"), a camera that frames the whole assembly and at least one light.
- Build the geometry with bpy/bmesh data APIs or operators that work in background mode. No add-ons, no external assets, no UI-dependent operators.

The scene starts empty: the script must not rely on the default cube, camera or light. Return only the Python code in one code block."""

MATERIAL_PROMPT = """You are an expert Blender look-development artist. Write one self-contained Python script for Blender 5.3 (bpy) that builds and shades this in a fresh, empty scene:

- A beveled metal cube (bevel 8 mm) sitting on a large dark ground plane.
- A procedural material named "RustMetal": dark steel where it is clean and orange-brown rust elsewhere. Rust must appear only in cavities and creases (use the Ambient Occlusion node or Geometry Pointiness) and metal must show scratches on edges and exposed corners — driven by a procedural noise/musgrave/scratch texture, not image files.
- A Principled BSDF whose Metallic, Roughness and Base Color are driven by those masks through ColorRamp/Mix nodes. The exact node socket names must be valid for Blender 5.3.
- A camera that frames the cube and at least one light; the material must render.

No external files or add-ons. The scene starts empty. Return only the Python code in one code block."""

SCENE_PROMPT = """You are an expert Blender environment artist. Write one self-contained Python script for Blender 5.3 (bpy) that builds this scene in a fresh, empty scene:

- A product still-life: a wooden table top, a ceramic mug with a visible handle (torus or swept handle), a small saucer and a folded cloth.
- Three-point lighting: a key light, a softer fill light and a rim light, placed so the mug reads clearly.
- A camera framing the mug slightly from above with the table filling the lower part of the frame; a warm, slightly desaturated world color.
- Use procedural materials (Principled BSDF) with clearly different roughness for ceramic, wood and cloth.
- Give objects clear names. Geometry must be built with bpy data APIs and operators that work in background mode.

No external files, HDRIs or add-ons. The scene starts empty. Return only the Python code in one code block."""

EDIT_BASE_SCRIPT = """import bpy

bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.5))
block = bpy.context.active_object
block.name = "Block"

bpy.ops.object.camera_add(location=(4.0, -4.0, 3.0), rotation=(1.1, 0.0, 0.8))
bpy.context.scene.camera = bpy.context.active_object

bpy.ops.object.light_add(type="AREA", location=(2.0, -2.0, 4.0))
bpy.context.active_object.data.energy = 600
"""

EDIT_PROMPT = f"""You are an expert Blender technical artist. This is an existing Blender script for Blender 5.3:

```python
{EDIT_BASE_SCRIPT}```

Make a surgical change, returning the whole modified script:
- Add a Bevel modifier to "Block" with width 0.02 and angle limit 30 degrees (limit_method "ANGLE").
- Make the block's shading smooth, with sharp edges preserved at an angle of 30 degrees, using the Blender 5.3 way (the old `use_auto_smooth` mesh property was removed in Blender 4.1: use the Smooth by Angle modifier / operator).
- Keep everything else in the script as it is.

No external files. Return only the Python code in one code block."""

AGENT_TOOLS_PROMPT = """You are an autonomous agent with tools. Work step by step: call tools, read their results, and when the task is done answer in plain text without calling a tool.
Never invent information: read it with the tools. If a tool fails, change your approach instead of repeating the same call. Every tool call is recorded."""

AGENT_STORE_PROMPT = """Use the browser tools to open the local store at {url} and complete this task:

In the "Audio" category, find the in-stock product with the highest rating. If two have the same rating, choose the cheaper one. Open its product page (or read its details in place) and report the product name and its SKU exactly as shown.

Answer with the SKU in your final plain-text reply."""

AGENT_YOUTUBE_PROMPT = """Use the browser tools to open https://www.youtube.com, search for "Blender 5.3 release", open the third video result and report its exact title and channel.

If YouTube shows a consent or cookie dialog, dismiss it first. Answer with the title in your final plain-text reply."""

AGENT_FORM_PROMPT = """Use the browser tools to open the local support page at {url} and submit a request:

- Full name: Giulia Conti
- Email: giulia.conti@example.test
- Priority: High
- Message: The export button does not respond.

Fill every field, submit the form and report the ticket number shown on the confirmation page in your final plain-text reply."""

AGENT_FILES_PROMPT = """Use the file tools to work inside the working folder. The folder holds a network configuration fixture (this is a sandboxed test, not the real PC network):

- In network.conf set the primary DNS to 1.1.1.1 and the secondary DNS to 1.0.0.1. Keep every other line as it is.
- Save the original file as network.conf.bak before changing it.
- Write change.json with exactly these fields: {"primary": "<new primary>", "secondary": "<new secondary>", "backup": "network.conf.bak"}.
- Do not delete any other file.

When it is done, answer in plain text listing the changed files."""

AGENT_API_PROMPT = """Use the tools to combine a database and a local HTTP API:

- The SQLite database at data/shop.db has a customers table (id, name, city). Find the id of the customer named "Giulia Conti".
- The local API at {url} serves orders. Starting at the API root {url}/api will show you what exists. Find the most recent order of that customer (highest order id) and its total.
- Write answer.json in the working folder with exactly these fields: {"customer_id": <number>, "order_id": <number>, "total": <number>}.
- Do not modify the database.

When it is done, answer in plain text with the order id and total."""

GROUND_PROMPT = """Look at the screenshot and locate the "Export CSV" button in the toolbar.

Reply with JSON only, no prose:
{"box": [x, y, width, height], "status": "<the text shown in the highlighted status card at the top of the page>"}

The box is in pixels of the screenshot, with the origin at the top-left corner of the image."""

TABLE_PROMPT = """Read the invoice in the image. Reply with JSON only:
{"invoice_total": "<total amount due as printed>", "row_amount": "<the line total of the row for item 'Cable ties'>"}

Amounts must be copied exactly as printed, with the currency symbol."""

CHART_PROMPT = """Study the bar chart. Reply with JSON only:
{"highest_month": "<month>", "highest_total": "<sum of both series for that month, without currency>"}

Values are printed in the chart and its legend."""

COUNT_PROMPT = """How many red circles are at least partly hidden behind the blue rectangle? Reply with a single integer and nothing else."""

DEFECT_PROMPT = """You are reviewing a product page before release. Look at the attached screenshot and find every visual defect: layout, clipping/overflow, overlapping elements, contrast or readability, broken or missing images, misalignment.

Reply with JSON only:
{"defects": ["<the defect and where it is>", "..."]}"""

FRAMES_PROMPT = """The images are frames of a short animation, one per second, starting at t = 0 s. The red crate moves from the left toward the green door on the right.

At which second does the red crate first reach the green door? Reply with a single number of seconds and nothing else."""

LANDING_PROMPT = """You are a senior frontend designer and engineer. Create a single self-contained HTML file (inline CSS and JavaScript, no external resources, no CDN, no web fonts) for the landing page of "Lumen", a desk lamp that helps people focus:

- A hero with the product name, one clear headline and a primary call-to-action button that reveals a short message when clicked.
- At least three feature cards with icons drawn in inline SVG and concrete copy.
- A pricing section with monthly / annual toggle that updates the displayed price.
- A footer with the year and a privacy line.
- A polished, modern, responsive layout that works at 1440 px and at 390 px width: type scale, spacing, contrast, focus states. No generic template look.
- Semantic HTML and accessible labels.

Return only the HTML in one code block."""

DASHBOARD_PROMPT = """Recreate the dashboard in the attached screenshot as a single self-contained HTML file (inline CSS and JavaScript, no external resources).

Keep the layout, sidebar, top bar, four stat cards, bar chart and recent-orders table. Use the same labels and values that are readable in the reference. Make it responsive down to 390 px and interactive: clicking a stat card should highlight it.

Return only the HTML in one code block."""

COMPONENT_PROMPT = """Build a single self-contained HTML file with a pricing calculator widget (inline CSS and JavaScript, no external resources):

- An input with id="seats" (range 1-50, default 5).
- A button with id="cycle" toggling between "monthly" and "yearly" (default monthly).
- An element with id="total" showing the price.
- Price rules: 10 EUR per seat per month; yearly billing multiplies the monthly total by 12 and takes 20% off. Show the total in EUR with the euro sign, no decimals (e.g. "€50").
- Updating the slider or pressing the toggle must update #total immediately.
- The widget should look clean and have accessible labels.

Return only the HTML in one code block."""

PYTHON_PROMPT = '''You are an expert Python developer. Implement this function exactly:

def summarize_log(lines):
    """Parse log lines "YYYY-MM-DD HH:MM:SS LEVEL service message" into a summary.

    Returns a dict with:
      "total": number of valid lines,
      "by_level": {level: count} for levels DEBUG, INFO, WARN, ERROR, CRITICAL (only levels present),
      "first_error": the message text of the first ERROR or CRITICAL line, or None,
      "last_ts": the timestamp string of the last valid line, or None.

    Invalid lines (missing parts, unknown level, bad timestamp) are ignored.
    The input is a list of strings; an empty list returns {"total": 0, "by_level": {}, "first_error": None, "last_ts": None}.
    """

Use only the standard library. Handle timestamps such as "2026-01-02 03:04:05" being invalid (month 13, hour 24, etc.).
Return only the Python code (the function and any helpers) in one code block.'''

JS_PROMPT = '''You are an expert JavaScript developer. Implement this function exactly:

function groupOrders(orders) { ... }

where orders is an array of {id, customer, status, total} objects. Return an object grouping order totals by status for statuses "paid" and "open":
{
  "paid": { "count": n, "total": sum, "ids": [ids in ascending order] },
  "open": { "count": n, "total": sum, "ids": [ids in ascending order] }
}

Orders with other statuses are ignored. Missing totals count as 0. Do not mutate the input; use only plain JavaScript (no libraries). Round money totals to two decimals.

Return only the JavaScript code (the function and any helpers) in one code block.'''


def _tasks() -> list[TaskDef]:
    return [
        TaskDef(
            key="blender_gear_assembly", area="blender", kind="blender_script",
            title="Meshed gear assembly", hint="12/6-tooth gears, correct center distance and a through shaft",
            prompt=GEAR_PROMPT, timeout_s=300, needs=("blender",),
            spec={"checks": {"min_objects": 2, "min_vertices": 150, "min_cameras": 1, "min_lights": 1, "min_extent": 0.005},
                  "views": ["perspective", "wireframe", "top"], "note": "The geometry is checked for scene sanity; tooth mesh and center distance are judged visually."},
        ),
        TaskDef(
            key="blender_procedural_material", area="blender", kind="blender_material",
            title="Procedural rust metal", hint="Rust in cavities, scratches on edges, valid Blender 5.3 sockets",
            prompt=MATERIAL_PROMPT, timeout_s=240, needs=("blender",),
            spec={"checks": {"min_objects": 2, "min_cameras": 1, "min_lights": 1, "min_materials": 1, "min_nodes": 6},
                  "required_node_types": ["ShaderNodeBsdfPrincipled"],
                  "mask_node_types": ["ShaderNodeAmbientOcclusion", "ShaderNodeNewGeometry"],
                  "views": ["perspective", "wireframe", "top"]},
        ),
        TaskDef(
            key="blender_scene_lighting", area="blender", kind="blender_scene",
            title="Product still-life", hint="Mug, table, cloth, three-point lighting, camera",
            prompt=SCENE_PROMPT, timeout_s=300, needs=("blender",),
            spec={"checks": {"min_objects": 4, "min_vertices": 300, "min_cameras": 1, "min_lights": 3, "min_materials": 2},
                  "views": ["perspective", "wireframe", "top"]},
        ),
        TaskDef(
            key="blender_edit_iteration", area="blender", kind="blender_edit",
            title="Surgical script edit", hint="Add a bevel modifier and Blender 5.3 smooth-by-angle to an existing script",
            prompt=EDIT_PROMPT, timeout_s=240, needs=("blender",),
            spec={"checks": {"min_objects": 1, "min_cameras": 1, "min_lights": 1}, "expect_bevel_width": 0.02, "expect_smooth": True,
                  "views": ["perspective", "wireframe", "top"]},
        ),
        TaskDef(
            key="agent_browser_store", area="agent", kind="agent_browser",
            title="Browser: local store", hint="Navigate, filter, open the product and report its SKU",
            prompt=AGENT_STORE_PROMPT, timeout_s=300, needs=("tools", "browser", "agent"),
            spec={"max_steps": 14, "expected": {"sku": "A-4471", "name": "Aria Studio Headphones"}, "url_page": "shop"},
        ),
        TaskDef(
            key="agent_files_dns", area="agent", kind="agent_files",
            title="Files: DNS fixture", hint="Edit a network config fixture, keep a backup, write JSON",
            prompt=AGENT_FILES_PROMPT, timeout_s=240, needs=("tools", "agent"),
            spec={"max_steps": 14, "workspace_fixture": "dns"},
        ),
        TaskDef(
            key="agent_api_sql", area="agent", kind="agent_api",
            title="Tools: SQL + HTTP API", hint="Find a customer in SQLite, recover from a refused API call, write answer.json",
            prompt=AGENT_API_PROMPT, timeout_s=300, needs=("tools", "agent"),
            spec={"max_steps": 16, "url_api": True},
        ),
        TaskDef(
            key="agent_browser_youtube", area="agent", kind="agent_browser_external",
            title="Browser: YouTube (external)", hint="Search and open the third result; judged by you (needs internet)",
            prompt=AGENT_YOUTUBE_PROMPT, timeout_s=300, needs=("tools", "browser", "agent"),
            spec={"max_steps": 14, "manual": True}, default=False,
        ),
        TaskDef(
            key="agent_browser_form", area="agent", kind="agent_browser_form",
            title="Browser: support form", hint="Fill four fields, submit and report the ticket",
            prompt=AGENT_FORM_PROMPT, timeout_s=240, needs=("tools", "browser", "agent"),
            spec={"max_steps": 12, "expected": {
                "ticket": fixtures.SUPPORT_EXPECTED["ticket"],
                "fields": [
                    {"name": "Full name", "value": fixtures.SUPPORT_EXPECTED["name"]},
                    {"name": "Email", "value": fixtures.SUPPORT_EXPECTED["email"]},
                    {"name": "Priority", "value": fixtures.SUPPORT_EXPECTED["priority"]},
                    {"name": "Message", "value": fixtures.SUPPORT_EXPECTED["message"]},
                ],
            }},
        ),
        TaskDef(
            key="vision_ui_grounding", area="vision", kind="vision_image",
            title="UI grounding", hint="Find the Export CSV button and read the status card",
            prompt=GROUND_PROMPT, timeout_s=150, needs=("vision", "browser"),
            spec={"asset": "ui_grounding", "check": "ui_grounding"},
        ),
        TaskDef(
            key="vision_dense_table", area="vision", kind="vision_image",
            title="Invoice OCR", hint="Read a dense invoice: total and one line amount",
            prompt=TABLE_PROMPT, timeout_s=150, needs=("vision", "browser"),
            spec={"asset": "dense_table", "check": "dense_table"},
        ),
        TaskDef(
            key="vision_chart_reading", area="vision", kind="vision_image",
            title="Chart reading", hint="Which month is highest and by how much",
            prompt=CHART_PROMPT, timeout_s=150, needs=("vision", "browser"),
            spec={"asset": "chart", "check": "chart"},
        ),
        TaskDef(
            key="vision_count_relations", area="vision", kind="vision_image",
            title="Counting and occlusion", hint="How many red circles are hidden behind the blue rectangle",
            prompt=COUNT_PROMPT, timeout_s=120, needs=("vision", "browser"),
            spec={"asset": "count", "check": "count"},
        ),
        TaskDef(
            key="vision_frames_temporal", area="vision", kind="vision_frames",
            title="Video frames: when?", hint="Six frames, one per second: when does the crate reach the door",
            prompt=FRAMES_PROMPT, timeout_s=150, needs=("vision", "browser"),
            spec={"asset": "frames", "check": "frames"},
        ),
        TaskDef(
            key="vision_visual_defects", area="vision", kind="vision_image",
            title="Visual defects", hint="Find layout, clipping, overlap and contrast defects in a product page; judged by you",
            prompt=DEFECT_PROMPT, timeout_s=150, needs=("vision", "browser"),
            spec={"asset": "visual_defects", "check": "custom"},
        ),
        TaskDef(
            key="design_landing", area="design", kind="design_html",
            title="Landing page", hint="Single-file landing page, desktop and mobile screenshots",
            prompt=LANDING_PROMPT, timeout_s=300, needs=("browser",),
            spec={"checks": {"required_text": ["Lumen", "Privacy"], "min_buttons": 1, "min_headings": 2, "responsive": True,
                             "no_console_errors": True, "no_external_requests": True}},
        ),
        TaskDef(
            key="design_dashboard", area="design", kind="design_html_from_image",
            title="Dashboard from a screenshot", hint="Recreate a reference dashboard; needs a vision model",
            prompt=DASHBOARD_PROMPT, timeout_s=300, needs=("vision", "browser"),
            spec={"reference": "dashboard", "checks": {"required_text": ["Overview", "Orders", "Revenue"], "min_buttons": 1,
                                                        "responsive": True, "no_console_errors": True, "no_external_requests": True}},
        ),
        TaskDef(
            key="design_component", area="design", kind="design_html_interactive",
            title="Interactive pricing widget", hint="A working widget: slider and billing toggle update the total",
            prompt=COMPONENT_PROMPT, timeout_s=300, needs=("browser",),
            spec={"checks": {"interactive": True, "no_console_errors": True, "no_external_requests": True},
                  "expected": {"initial": "50", "seats_12": "120", "yearly": "1152", "monthly_again": "120"}},
        ),
        TaskDef(
            key="code_python_parser", area="design", kind="code_python",
            title="Python: log parser", hint="Run against hidden tests in a separate process",
            prompt=PYTHON_PROMPT, timeout_s=180, needs=("python",),
            spec={"check": "code_python"},
        ),
        TaskDef(
            key="code_js_orders", area="design", kind="code_js",
            title="JavaScript: order summary", hint="Run against hidden tests in Node",
            prompt=JS_PROMPT, timeout_s=180, needs=("node",),
            spec={"check": "code_js"},
        ),
    ]


ALL_TASKS: tuple[TaskDef, ...] = tuple(_tasks())


def tasks_by_key() -> dict[str, TaskDef]:
    return {t.key: t for t in ALL_TASKS}


def task_for(key: str) -> TaskDef | None:
    return tasks_by_key().get(key)


def task_catalog() -> list[dict[str, Any]]:
    """The suite as the interface lists it: no prompt text, just what a person chooses from."""
    return [
        {
            "key": t.key, "area": t.area, "kind": t.kind, "title": t.title, "hint": t.hint, "timeout_s": t.timeout_s,
            "needs": list(t.needs), "default": t.default,
        }
        for t in ALL_TASKS
    ]
