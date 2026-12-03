#version 300 es
precision highp float;

in vec4 v_color;
in vec3 v_normal;
in vec3 v_surfaceToLight;
in vec3 v_surfaceToView;

in vec3 v_surfaceWorldPosition; // la entrada que recibe lo que se manda en el vs, la posicion en el mundo

uniform vec3 u_ambientLight;
uniform vec3 u_diffuseLight;
uniform vec3 u_specularLight;
uniform float u_specularStrength;
uniform float u_shininess;

const int NUM_TRAFFIC_LIGHTS = 100; 

uniform vec3 u_trafficLightPosition[NUM_TRAFFIC_LIGHTS]; // arreglo de posiciones
uniform vec3 u_trafficLightColor[NUM_TRAFFIC_LIGHTS]; // arreglo de colores

// attenuation values for the light (ref. TC2008B)
uniform float u_constant;
uniform float u_linear;
uniform float u_quadratic;

out vec4 outColor;

void main() {
    // Reutilizado de solution_fs_phong.glsl: normalización y términos ambiental y difuso de Lambert.
    vec3 normal = normalize(v_normal);
    vec3 towardLight = normalize(v_surfaceToLight);
    vec3 ambient = v_color.rgb * u_ambientLight;
    float facingLight = max(dot(normal, towardLight), 0.0);
    vec3 diffuse = v_color.rgb * u_diffuseLight * facingLight;

    // for loop que suma la luz de cada semáforo, la luz es más fuerte entre mas cerca este
    for (int i = 0; i < NUM_TRAFFIC_LIGHTS; i++) {

        // flecha de la superficie hacia el semaforo i, donde esta el semaforo - donde esta este pixel
        // fuente de luz puntual: la direccion hacia la luz varia desde cada punto de la superficie
        vec3 toTrafficLight = u_trafficLightPosition[i] - v_surfaceWorldPosition;

        // attenuacion: entre más lejos menos luz
        // distance = largo de la flecha
        // att = 1 / (k_c + k_l * d + k_q * d^2)
        float distance = length(toTrafficLight);
        float attenuation = 1.0 / (u_constant + u_linear * distance + u_quadratic * (distance * distance));

        // difusa de lambert: que tanto mira la cara hacia el semaforo, esto hace que las caras que miran hacia el semaforo reciben más luz que las que le dan la espalda
        float diffuseTrafficLight = max(dot(normal, normalize(toTrafficLight)), 0.0);

        // se suma a la difusa del sol
        diffuse += (diffuseTrafficLight * v_color.rgb * u_trafficLightColor[i]) * attenuation;

        // toon shading
        // float lightAmount = diffuseTrafficLight * attenuation;
        // float toonLight = floor(lightAmount * 1.5) / 1.5;
        // diffuse += v_color.rgb * u_trafficLightColor[i] * toonLight; // ref fs_phong_cell.glsl

    }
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
