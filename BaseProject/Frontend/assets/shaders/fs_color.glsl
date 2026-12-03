#version 300 es
precision highp float;

in vec4 v_color;
in vec3 v_normal;
in vec3 v_surfaceToLight;
in vec3 v_surfaceToView;

in vec3 v_surfaceWorldPosition; // World-space surface position received from the vertex shader.

uniform vec3 u_ambientLight;
uniform vec3 u_diffuseLight;
uniform vec3 u_specularLight;
uniform float u_specularStrength;
uniform float u_shininess;

const int NUM_TRAFFIC_LIGHTS = 100; 

uniform vec3 u_trafficLightPosition[NUM_TRAFFIC_LIGHTS]; // Traffic signal position array.
uniform vec3 u_trafficLightColor[NUM_TRAFFIC_LIGHTS]; // Traffic signal color array.

// attenuation values for the light (ref. TC2008B)
uniform float u_constant;
uniform float u_linear;
uniform float u_quadratic;

out vec4 outColor;

void main() {
    // Reused from solution_fs_phong.glsl: normalization, ambient light, and Lambertian diffuse lighting.
    vec3 normal = normalize(v_normal);
    vec3 towardLight = normalize(v_surfaceToLight);
    vec3 ambient = v_color.rgb * u_ambientLight;
    float facingLight = max(dot(normal, towardLight), 0.0);
    vec3 diffuse = v_color.rgb * u_diffuseLight * facingLight;

    // Accumulate light from each traffic signal. Signals closer to the surface contribute more.
    for (int i = 0; i < NUM_TRAFFIC_LIGHTS; i++) {

        // Vector from this surface point to traffic signal i.
        // For a point light, the direction to the light varies across the surface.
        vec3 toTrafficLight = u_trafficLightPosition[i] - v_surfaceWorldPosition;

        // Attenuation reduces the light intensity with distance.
        // Distance is the length of this vector.
        // att = 1 / (k_c + k_l * d + k_q * d^2)
        float distance = length(toTrafficLight);
        float attenuation = 1.0 / (u_constant + u_linear * distance + u_quadratic * (distance * distance));

        // Lambertian diffuse lighting gives more light to faces pointed toward the signal.
        float diffuseTrafficLight = max(dot(normal, normalize(toTrafficLight)), 0.0);

        // Add this contribution to the sun's diffuse light.
        diffuse += (diffuseTrafficLight * v_color.rgb * u_trafficLightColor[i]) * attenuation;

        // toon shading
        // float lightAmount = diffuseTrafficLight * attenuation;
        // float toonLight = floor(lightAmount * 1.5) / 1.5;
        // diffuse += v_color.rgb * u_trafficLightColor[i] * toonLight; // ref fs_phong_cell.glsl

    }
    // Reused from Phong: compare the reflected light vector with the view vector and raise the result to the shininess exponent.
    // Project adaptation: only cars receive specular highlights.
    vec3 specular = vec3(0.0);
    if (u_specularStrength > 0.0 && facingLight > 0.0) {
        vec3 towardView = normalize(v_surfaceToView);
        vec3 reflected = reflect(-towardLight, normal);
        float alignment = max(dot(towardView, reflected), 0.0);
        specular = u_specularLight * u_specularStrength * pow(alignment, u_shininess);
    }

    // Reused from Phong: combine the three lighting contributions and preserve the model's opacity.
    outColor = vec4(min(ambient + diffuse + specular, 1.0), v_color.a);
}
