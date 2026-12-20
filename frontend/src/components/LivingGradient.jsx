import { useEffect, useRef } from "react";

/**
 * A slowly moving green gradient behind the Market banner (after the "Velaris" idea: simplex noise that blends a few
 * colours, a soft glow at the edges and fine film grain). Plain WebGL, no library.
 * Kind to the computer: drawn at half size, about 30 frames a second, and only while it is on screen and the tab is
 * open. People who ask for less motion get one still frame. Without WebGL the banner keeps its plain green.
 */
const VERTEX = `attribute vec2 p; void main() { gl_Position = vec4(p, 0.0, 1.0); }`;

const FRAGMENT = `
precision mediump float;
uniform vec2 size;
uniform float time;

// 2D simplex noise (Ian McEwan, Ashima Arts, MIT licence)
vec3 permute(vec3 x) { return mod(((x * 34.0) + 1.0) * x, 289.0); }
float snoise(vec2 v) {
  const vec4 C = vec4(0.211324865405187, 0.366025403784439, -0.577350269189626, 0.024390243902439);
  vec2 i = floor(v + dot(v, C.yy));
  vec2 x0 = v - i + dot(i, C.xx);
  vec2 i1 = (x0.x > x0.y) ? vec2(1.0, 0.0) : vec2(0.0, 1.0);
  vec4 x12 = x0.xyxy + C.xxzz;
  x12.xy -= i1;
  i = mod(i, 289.0);
  vec3 p = permute(permute(i.y + vec3(0.0, i1.y, 1.0)) + i.x + vec3(0.0, i1.x, 1.0));
  vec3 m = max(0.5 - vec3(dot(x0, x0), dot(x12.xy, x12.xy), dot(x12.zw, x12.zw)), 0.0);
  m = m * m * m * m;
  vec3 x = 2.0 * fract(p * C.www) - 1.0;
  vec3 h = abs(x) - 0.5;
  vec3 a0 = x - floor(x + 0.5);
  m *= 1.79284291400159 - 0.85373472095314 * (a0 * a0 + h * h);
  vec3 g;
  g.x = a0.x * x0.x + h.x * x0.y;
  g.yz = a0.yz * x12.xz + h.yz * x12.yw;
  return 130.0 * dot(m, g);
}

void main() {
  vec2 uv = gl_FragCoord.xy / size;
  vec2 q = vec2(uv.x * size.x / size.y, uv.y) * 0.9;
  float t = time * 0.045;

  // two layers of noise, the second bent by the first, so the colours flow like ink in water
  float n1 = snoise(q * 0.9 + vec2(t, -t * 0.6));
  float n2 = snoise(q * 1.6 + vec2(n1 * 0.6) - vec2(t * 0.8, t * 0.3));
  float n3 = snoise(q * 0.5 - vec2(t * 0.4, -t * 0.7) + n2 * 0.3);

  vec3 deep = vec3(0.078, 0.220, 0.184);   // #14382f, the brand green
  vec3 green = vec3(0.137, 0.349, 0.290);  // #23594a
  vec3 mid = vec3(0.196, 0.463, 0.388);    // #327663
  vec3 sea = vec3(0.275, 0.573, 0.478);    // #46927a, a light green, used sparingly
  vec3 gold = vec3(0.933, 0.690, 0.267);   // #eeb044

  vec3 col = mix(deep, green, smoothstep(-0.8, 0.4, n1));
  col = mix(col, mid, smoothstep(0.0, 0.9, n2) * 0.75);
  col = mix(col, sea, smoothstep(0.45, 1.0, n2 * n3 + n1 * 0.3) * 0.45);
  // a warm hint of gold that drifts around the right side, behind the mascot
  float warm = smoothstep(0.35, 1.0, n3) * smoothstep(0.35, 1.0, uv.x);
  col = mix(col, gold, warm * 0.2);

  // soft glow from the middle, darker edges (vignette)
  vec2 c = uv - vec2(0.55, 0.5);
  col *= 1.0 - dot(c, c) * 0.3;
  // the left side, where the text is, stays a little darker so it reads easily
  col *= 0.9 + 0.1 * smoothstep(0.0, 0.6, uv.x);

  // fine film grain
  float grain = fract(sin(dot(gl_FragCoord.xy + fract(time) * 91.7, vec2(12.9898, 78.233))) * 43758.5453);
  col += (grain - 0.5) * 0.015;

  gl_FragColor = vec4(col, 1.0);
}
`;

function compile(gl, type, source) {
  const shader = gl.createShader(type);
  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  return gl.getShaderParameter(shader, gl.COMPILE_STATUS) ? shader : null;
}

export default function LivingGradient({ className = "" }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const gl = canvas?.getContext("webgl", { antialias: false, alpha: false, powerPreference: "low-power" });
    if (!gl) return undefined;
    const vs = compile(gl, gl.VERTEX_SHADER, VERTEX);
    const fs = compile(gl, gl.FRAGMENT_SHADER, FRAGMENT);
    if (!vs || !fs) return undefined;
    const program = gl.createProgram();
    gl.attachShader(program, vs);
    gl.attachShader(program, fs);
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return undefined;
    gl.useProgram(program);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const where = gl.getAttribLocation(program, "p");
    gl.enableVertexAttribArray(where);
    gl.vertexAttribPointer(where, 2, gl.FLOAT, false, 0, 0);
    const sizeAt = gl.getUniformLocation(program, "size");
    const timeAt = gl.getUniformLocation(program, "time");

    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const start = performance.now() - 40000; // start mid-flow, not from a uniform first frame
    let frame = 0;
    let last = 0;
    let visible = true;

    const fit = () => {
      const scale = Math.min(window.devicePixelRatio || 1, 2) * 0.5;
      const w = Math.max(1, Math.round(canvas.clientWidth * scale));
      const h = Math.max(1, Math.round(canvas.clientHeight * scale));
      if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w;
        canvas.height = h;
        gl.viewport(0, 0, w, h);
      }
    };
    const draw = (now) => {
      fit();
      gl.uniform2f(sizeAt, canvas.width, canvas.height);
      gl.uniform1f(timeAt, (now - start) / 1000);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      canvas.classList.add("ready");
    };
    const loop = (now) => {
      frame = 0;
      if (!visible || document.hidden) return;
      if (now - last > 33) {
        last = now;
        draw(now);
      }
      frame = requestAnimationFrame(loop);
    };
    const run = () => {
      if (still) draw(start + 52000);
      else if (!frame) frame = requestAnimationFrame(loop);
    };

    const seen = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      if (visible) run();
    });
    seen.observe(canvas);
    const onTab = () => !document.hidden && run();
    document.addEventListener("visibilitychange", onTab);
    const resized = new ResizeObserver(() => still && draw(start + 52000));
    resized.observe(canvas);
    run();

    return () => {
      cancelAnimationFrame(frame);
      seen.disconnect();
      resized.disconnect();
      document.removeEventListener("visibilitychange", onTab);
    };
  }, []);

  return <canvas ref={canvasRef} className={`living-gradient ${className}`} aria-hidden="true" />;
}
