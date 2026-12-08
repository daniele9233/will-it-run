"""Creative directions for Blender Chat, independent of the subject of the scene."""

from typing import Literal

BlenderPreset = Literal["archviz", "drovex"]

PRESETS: dict[BlenderPreset, str] = {
    "archviz": """
Work in the order used by Blender Skills' Archviz workflow: scale and blockout, composition and camera, detailed
geometry, physically plausible materials, then light. Apply this to any subject, including products and abstract
motion. Set camera, scale and distinctive silhouettes first. Build the actual rooms, openings and separate parts
when the shot reveals them. Use edge bevels, specific material roughness, layered textures, depth and motivated light.
Use restrained color, plausible glass IOR, and adjustable camera focus and timing. For architectural views check
verticals and visible interior depth. Use collections for assemblies and for separate materials or moving groups.
""",
    "drovex": """
Use Drovex's procedural build-up as a production method for any subject: shape, base colors, textures, shading,
motivated lighting, atmosphere, an environmental effect when appropriate, and final grade. Write reusable bpy
builders and make a decisive lighting change legible. Use practical lights, contact shadows, reflection breakup,
roughness variation and subtle atmosphere to make scale readable. Adapt the effects to the subject and brief.
Keep the staged production method internal unless the person explicitly asks to see a build-up in the final shot.
An animation should tell the requested story and keep the requested camera motion.
""",
}

VISUAL_REVIEW = """
Build the scene and its camera, then use Blender's automatic camera preview that follows each successful
blender_execute. For animation, explicitly set the requested duration, fps, frame range and active camera,
add keyframes, and check the start, midpoint and end. Keep every requested continuous shot on one camera and
use a deliberate movement or occluder to motivate transitions. Use the simplest controllable technique for the
requested action: named pieces and eased keyframes for assembly, parameterized clusters for scale reveals,
editable occluders for sectional and portal effects, or sampled trajectories for fluid-like objects.

Blender preloads these Python functions for this workflow. Use them to keep the first script compact:
- wir_material(name, rgb, roughness=.45, metallic=0, transmission=0, emission=0) -> material, RGB is a triple.
- wir_box(name, location, size, material=None, bevel=.015) -> object, size is three full dimensions.
- wir_cylinder(name, location, radius, depth, material=None) -> object.
- wir_tube(name, points, radius, material=None) -> a bevelled polyline curve.
- wir_light(name, location, target, power, size, color=(1,1,1)) -> area light.
- wir_world(rgb, strength=.35) -> set current scene world.
- wir_camera(name, poses, lens=35) -> active camera. Each pose is (frame, (x,y,z), (target_x,target_y,target_z)).
  It keys the actual location and quaternion at each pose. A still camera can have a single pose.
- wir_orbit(name, target, radius, height, start_angle, end_angle, start_frame, end_frame, lens=35) -> active camera.
  Angles are in degrees and height is an offset above the target. Use this for a real circular orbit that cannot
  interpolate straight through the center of the subject.
- wir_assembly_motion(object, offset, start_frame, end_frame) -> key the object from its current location plus
  offset to its current assembled location. Create each part in its assembled position first, then call this.
Assign the frame range and FPS through bpy.context.scene.frame_start, frame_end and render.fps.
Simple filled meshes or these helpers are preferable to hand-writing shader node trees for standard surfaces.

The next message after the tool result contains the actual rendered camera view. Compare it with the request and
any original attachments. Inspect each sampled shot, especially the middle. If a panel is nearly black, framed
against empty space or filled by an unintended obstruction, prioritize the lighting, aim or trajectory before
adding decoration. Consider the measured distance along the camera's central ray in context: a close hit is
expected for a macro shot and suspicious for an overview. Revise using blender_execute when useful. Preview
again after changing the scene. The app allows three saved passes per turn. Build something coherent on the first
pass and use later passes for targeted improvements, preserving good objects and motion. Do not start a long render
or save files yourself. State which outcomes you verified and any quality limits. For a question that does not ask
for a scene change, a direct answer is sufficient.
"""
