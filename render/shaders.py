"""GLSL 1.30 shader shared by world, actors and viewmodel.

Lighting model: level geometry carries baked per-vertex light (from the simulation's light map);
the shader adds the player's flashlight (a cone fixed to the camera), muzzle-flash glow,
distance fog, a flicker multiplier and a smoke wash.
"""
from panda3d.core import Shader

VERT = """
#version 130
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelViewMatrix;
in vec4 p3d_Vertex;
in vec4 p3d_Color;
in vec2 p3d_MultiTexCoord0;
out vec4 vcol;
out vec2 uv;
out vec3 vpos;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    vcol = p3d_Color;
    uv = p3d_MultiTexCoord0;
    vpos = (p3d_ModelViewMatrix * p3d_Vertex).xyz;
}
"""

FRAG = """
#version 130
uniform sampler2D p3d_Texture0;
uniform vec4 p3d_ColorScale;
uniform vec4 u_light;     // x flashlight 0..1, y muzzle glow 0..1, z light multiplier, w smoke 0..1
uniform vec4 u_fog;       // rgb fog colour, a density
uniform vec4 u_misc;      // x emissive add (0 = none), y flash-blind white 0..1
in vec4 vcol;
in vec2 uv;
in vec3 vpos;
out vec4 fragColor;
void main() {
    vec4 t = texture(p3d_Texture0, uv);
    vec4 base = t * vcol * p3d_ColorScale;
    float d = length(vpos);
    vec3 dir = vpos / max(d, 0.001);
    float spot = smoothstep(0.84, 0.95, dir.y);               // camera looks along +Y in view space
    float att = 1.0 / (1.0 + 0.03 * d * d);
    vec3 albedo = t.rgb * max(vcol.rgb, vec3(0.62)) * max(p3d_ColorScale.rgb, vec3(0.75));
    vec3 lit = base.rgb * u_light.z;
    lit += albedo * (u_light.x * spot * att * 1.15);
    lit += albedo * (u_light.y * 1.1 / (1.0 + 0.2 * d * d));
    lit += base.rgb * u_misc.x;
    float f = 1.0 - exp(-d * u_fog.a);
    lit = mix(lit, u_fog.rgb, f);
    lit = mix(lit, vec3(0.52, 0.53, 0.55), u_light.w);
    lit = mix(lit, vec3(1.0), u_misc.y);
    fragColor = vec4(lit, base.a);
}
"""


def make_shader():
    return Shader.make(Shader.SL_GLSL, VERT, FRAG)
