#version 300 es
in vec4 a_position;
in vec4 a_color;
in vec3 a_normal;

uniform mat4 u_worldViewProjection;
uniform mat4 u_world;
uniform mat4 u_worldInverseTransform;
uniform vec3 u_lightWorldPosition;
uniform vec3 u_viewWorldPosition;

out vec4 v_color;
out vec3 v_normal;
out vec3 v_surfaceToLight;
out vec3 v_surfaceToView;

void main() {
    // Reutilizado de solution_vs_phong.glsl: proyección, transformación de la normal y vectores hacia la luz y la cámara.
    gl_Position = u_worldViewProjection * a_position;
    vec3 surfacePosition = (u_world * a_position).xyz;
    v_normal = mat3(u_worldInverseTransform) * a_normal;
    v_surfaceToLight = u_lightWorldPosition - surfacePosition;
    v_surfaceToView = u_viewWorldPosition - surfacePosition;

    // Adaptación del proyecto: pasa al fragmento los colores del modelo OBJ o de la figura.
    v_color = a_color;
}
