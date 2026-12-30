"""Render layers and optical effects, all inside Blender's compositor."""

from core import *


def compose(s):
    s.view_layers[0].use_pass_mist = True
    s.world.mist_settings.use_mist = True
    s.world.mist_settings.start = 3.0
    s.world.mist_settings.depth = 354.0
    s.world.mist_settings.falloff = "LINEAR"
    s.render.use_compositing = True
    t = D.node_groups.new("Зимняя оптика • " + s.name, "CompositorNodeTree")
    s.compositing_node_group = t
    t.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    layers = N(t, "CompositorNodeRLayers", (-1090, 196))
    layers.scene = s

    def cmix(f, a, b, mode="MIX", x=0, y=250):
        n = N(t, "ShaderNodeMix", (x, y))
        n.data_type = "RGBA"
        n.blend_type = mode
        n.clamp_factor = True
        val(n.inputs[0], f)
        val(n.inputs[6], a)
        val(n.inputs[7], b)
        return n.outputs[2]

    # Capped distance veil. Distant windows remain individually legible.
    fac = mathnode(t, "MULTIPLY", layers.outputs["Mist"], 0.443, (-666, -90))
    img = cmix(fac, layers.outputs["Image"], color("625d59"), x=-337)

    def glare(inp, style, th, st, sz, x, lab):
        n = N(t, "CompositorNodeGlare", (x, 260), lab)
        val(n.inputs[0], inp)
        for a, b in [
            ("Type", style),
            ("Quality", "High"),
            ("Threshold", th),
            ("Smoothness", 0.28),
            ("Strength", st),
            ("Size", sz),
            ("Saturation", 1.12),
        ]:
            val(n.inputs[a], b)
        return n.outputs[0]

    gl = glare(img, "Fog Glow", 1.12, 0.54, 0.44, -100, "Ореолы вывесок")
    gl = glare(gl, "Bloom", 1.94, 0.21, 0.788, 132, "Свет в зимнем воздухе")
    hue = N(t, "CompositorNodeHueSat", (348, 253))
    val(hue.inputs["Image"], gl)
    val(hue.inputs["Saturation"], 1.042)
    lens = N(t, "CompositorNodeLensdist", (561, 248), "Оптика телефона")
    val(lens.inputs["Image"], hue.outputs[0])
    val(lens.inputs["Dispersion"], 0.0018)
    val(lens.inputs["Fit"], True)
    out = N(t, "NodeGroupOutput", (806, 233))
    val(out.inputs[0], lens.outputs["Image"])


def periodic(t):
    """Compute the luminance veil at two rotations, interpolating away from edges.
    Width comes from the render itself so changes of panorama resolution also work."""
    sparks = [i for i in t.nodes if i.type == "GLARE"]
    first = next(i for i in sparks if i.inputs["Type"].default_value == "Fog Glow")
    last = next(i for i in sparks if i.inputs["Type"].default_value == "Bloom")
    hue = next(n for n in t.nodes if n.bl_idname == "CompositorNodeHueSat")
    src = first.inputs[0].links[0].from_socket
    info = N(t, "CompositorNodeImageInfo", (-410, -530), "Ширина сферы")
    val(info.inputs["Image"], src)
    wh = N(t, "ShaderNodeSeparateXYZ", (-199, -512))
    val(wh.inputs[0], info.outputs["Dimensions"])
    half = mathnode(t, "MULTIPLY", wh.outputs[0], 0.5, (6, -528))
    neg = mathnode(t, "MULTIPLY", half, -1, (201, -572))
    co = N(t, "CompositorNodeImageCoordinates", (-407, -884), "Долгота")
    val(co.inputs[0], src)
    px = N(t, "ShaderNodeSeparateXYZ", (-170, -882))
    val(px.inputs[0], co.outputs["Pixel"])
    unit = mathnode(t, "DIVIDE", px.outputs[0], wh.outputs[0], (41, -830))

    def shift(inp, off, x):
        n = N(t, "CompositorNodeTranslate", (x, -122), "Сдвиг на 180°")
        val(n.inputs["Image"], inp)
        val(n.inputs["X"], off)
        val(n.inputs["Interpolation"], "Nearest")
        val(n.inputs["Extension X"], "Repeat")
        # Realise on the original canvas before filtering.
        r = N(t, "ShaderNodeMix", (x + 187, -101))
        r.data_type = "RGBA"
        val(r.inputs[0], 1)
        val(r.inputs[6], src)
        val(r.inputs[7], n.outputs[0])
        return r.outputs[2]

    alt = shift(src, half, 227)
    for v, k in [(first, 626), (last, 814)]:
        n = N(t, "CompositorNodeGlare", (k, -110), v.label + " • 180°")
        val(n.inputs[0], alt)
        for a in ["Type", "Quality", "Threshold", "Smoothness", "Strength", "Size", "Saturation"]:
            val(n.inputs[a], v.inputs[a].default_value)
        alt = n.outputs[0]
    alt = shift(alt, neg, 1006)
    # sin² and cos² weights add to one, with vanishing derivative on the seam.
    theta = mathnode(t, "MULTIPLY", unit, math.pi, (285, -844))
    co = mathnode(t, "COSINE", theta, None, (522, -840))
    alpha = mathnode(t, "MULTIPLY", co, co, (763, -866))
    mix = N(t, "ShaderNodeMix", (1444, 285), "Бесшовная сфера")
    mix.data_type = "RGBA"
    val(mix.inputs[0], alpha)
    val(mix.inputs[6], last.outputs[0])
    val(mix.inputs[7], alt)
    val(hue.inputs["Image"], mix.outputs[2])
    for n in t.nodes:
        if n.type in ("LENSDIST", "GROUP_OUTPUT") or n == hue:
            n.location.x += 1343
