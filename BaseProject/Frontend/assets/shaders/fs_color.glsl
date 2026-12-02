#version 300 es
precision highp float;

in vec4 v_color;
in vec3 v_normal;
in vec3 v_surfaceToLight;
in vec3 v_surfaceToView;

uniform vec3 u_ambientLight;
uniform vec3 u_diffuseLight;
uniform vec3 u_specularLight;
uniform float u_specularStrength;
uniform float u_shininess;

out vec4 outColor;

void main() {
    // Reutilizado de solution_fs_phong.glsl: normalización y términos ambiental y difuso de Lambert.
    vec3 normal = normalize(v_normal);
    vec3 towardLight = normalize(v_surfaceToLight);
    vec3 ambient = v_color.rgb * u_ambientLight;
    float facingLight = max(dot(normal, towardLight), 0.0);
    vec3 diffuse = v_color.rgb * u_diffuseLight * facingLight;

    // Reutilizado de Phong: compara el rayo reflejado con la vista y eleva el resultado a la potencia del brillo.
    // Adaptación del proyecto: la intensidad especular se activa solo en los autos.
    vec3 specular = vec3(0.0);
    if (u_specularStrength > 0.0 && facingLight > 0.0) {
        vec3 towardView = normalize(v_surfaceToView);
        vec3 reflected = reflect(-towardLight, normal);
        float alignment = max(dot(towardView, reflected), 0.0);
        specular = u_specularLight * u_specularStrength * pow(alignment, u_shininess);
    }

    // Reutilizado de Phong: suma las tres contribuciones. Se conserva la opacidad del modelo.
    outColor = vec4(min(ambient + diffuse + specular, 1.0), v_color.a);
}
