#version 300 es
in vec4 a_position; // donde esta el vertice en el modelo
in vec4 a_color; // el color del modelo
in float a_paintWeight; // Zero for parts that keep their original color.
in vec3 a_normal; // hacia donde mira la cara

// UNIFORMS
uniform mat4 u_worldViewProjection; 
uniform mat4 u_world;
uniform mat4 u_worldInverseTransform;
uniform vec4 u_vehiclePaint;  // Random paint color assigned when the vehicle is created.
uniform vec3 u_lightWorldPosition; // donde esta el sol
uniform vec3 u_viewWorldPosition; // donde esta la camara

// SALIDAS (VARYINGS)
out vec4 v_color;
out vec3 v_normal;
out vec3 v_surfaceToLight;
out vec3 v_surfaceToView;
out vec3 v_surfaceWorldPosition; // salida desde el vector de la superficie del mundo

void main() {
    // Reutilizado de solution_vs_phong.glsl: proyección, transformación de la normal y vectores hacia la luz y la cámara.
    gl_Position = u_worldViewProjection * a_position;
    vec3 surfacePosition = (u_world * a_position).xyz; // la posicion del vertice en el mundo
    v_normal = mat3(u_worldInverseTransform) * a_normal; // gira la normal con el objeto, si el modelo rota hacia donde mira cada cara, tambien cambia
    v_surfaceToLight = u_lightWorldPosition - surfacePosition; // direccion desde la superficie al sol
    v_surfaceToView = u_viewWorldPosition - surfacePosition; // direccion desde la superficie a la camara

    // Adaptación del proyecto: pasa al fragmento los colores del modelo OBJ o de la figura.
    v_color = a_color;
    if (a_paintWeight > 0.0) {  // Recolors only faces marked as bodywork.
        // Preserve the lighter and darker shades of the bodywork.
        v_color.rgb = u_vehiclePaint.rgb * a_paintWeight;  // Uses the same paint color at different intensities.
    }

    // manda la posicion en el mundo al fragment shader, la necesitamos para las luces de los semáforos, para cada semaforo el fs tiene que saber a que distancia esta cada pixel
    v_surfaceWorldPosition = (u_world * a_position).xyz;
}
