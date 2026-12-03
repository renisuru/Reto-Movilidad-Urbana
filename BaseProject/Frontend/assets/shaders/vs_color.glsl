#version 300 es
in vec4 a_position; // Vertex position in model space.
in vec4 a_color; // Model color.
in float a_paintWeight; // Zero for parts that keep their original color.
in vec3 a_normal; // Surface normal.

// UNIFORMS
uniform mat4 u_worldViewProjection; 
uniform mat4 u_world;
uniform mat4 u_worldInverseTransform;
uniform vec4 u_vehiclePaint;  // Random paint color assigned when the vehicle is created.
uniform vec3 u_lightWorldPosition; // Sun position.
uniform vec3 u_viewWorldPosition; // Camera position.

// SALIDAS (VARYINGS)
out vec4 v_color;
out vec3 v_normal;
out vec3 v_surfaceToLight;
out vec3 v_surfaceToView;
out vec3 v_surfaceWorldPosition; // World-space surface position passed to the fragment shader.

void main() {
    // Reused from solution_vs_phong.glsl: projection, normal transformation, and vectors toward the light and camera.
    gl_Position = u_worldViewProjection * a_position;
    vec3 surfacePosition = (u_world * a_position).xyz; // Vertex position in world space.
    v_normal = mat3(u_worldInverseTransform) * a_normal; // Transform the normal so it follows the surface as the object rotates.
    v_surfaceToLight = u_lightWorldPosition - surfacePosition; // Direction from the surface to the sun.
    v_surfaceToView = u_viewWorldPosition - surfacePosition; // Direction from the surface to the camera.

    // Project adaptation: pass the OBJ or primitive colors to the fragment shader.
    v_color = a_color;
    if (a_paintWeight > 0.0) {  // Recolors only faces marked as bodywork.
        // Preserve the lighter and darker shades of the bodywork.
        v_color.rgb = u_vehiclePaint.rgb * a_paintWeight;  // Uses the same paint color at different intensities.
    }

    // Pass the world-space position so the fragment shader can measure the distance to each traffic signal.
    v_surfaceWorldPosition = (u_world * a_position).xyz;
}
