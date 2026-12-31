// How everything is drawn: one studio light, light from the whole sky, and the marks for guesses.

import {
  AlwaysStencilFunc, Color, DoubleSide, FrontSide, InvertStencilOp, Matrix4, NotEqualStencilFunc,
  ShaderMaterial, Vector3, Vector4, ZeroStencilOp,
} from "three";
import type { Data3DTexture, DepthTexture, IUniform, Side } from "three";
import { NIGHT_SCALE, SCALE } from "./stress.ts";
import type { Stressed } from "./stress.ts";

const u = <Type>(value: Type): IUniform<Type> => ({ value });

const vectors = (colors: readonly string[]) => colors.map((color) => new Vector3(...[1, 3, 5].map((k) => parseInt(color.slice(k, k + 2), 16) / 255)));
/** The light or the dark look. */
export function setNight(night: boolean) {
  light.night.value = night ? 1 : 0;
  light.scale.value = vectors(night ? NIGHT_SCALE : SCALE);
}

/** Shared by every material. */
export const light = {
  keyWay: u(new Vector3(0, 0, 1)),
  keyMap: u<DepthTexture | null>(null),
  keyMatrix: u(new Matrix4()),
  skyWay: u(new Vector3(0, 0, 1)),
  skyMap: u<DepthTexture | null>(null),
  skyMatrix: u(new Matrix4()),
  /** 0: even light from the sky, while moving. 1: one shadowed direction of many, while still. */
  still: u(0),
  texel: u(1 / 2048),
  /** One texel of the shadow picture in mm. */
  grain: u(0.3),
  side: u(new Vector3(0, 1, 0)), // the camera's right
  stage: u(new Color("#c9cfd0")),
  night: u(0),
  cuts: u([new Vector4(), new Vector4(), new Vector4()]),
  time: u(0),
  /** How strong ghosts are. */
  ghosts: u(1),
  /** The Stress tool: its colors, and which kinds of moments count. */
  scale: u(vectors(SCALE)),
  kinds: u(new Vector4(1, 1, 1, 1)),
};

/** What differs between parts. Set just before each one is drawn. */
const own = {
  stripes: u(0), // 1 for an estimate, 2 for a placeholder
  fade: u(1),
  glow: u(new Vector4()), // color and strength
  // In the Stress tool: 1 for a part with numbers, 2 for one in the mirror. And the space around it, in mm
  stressed: u(0),
  shares: u<Data3DTexture | null>(null),
  low: u(new Vector3()),
  wide: u(new Vector3(1, 1, 1)),
};

/** The color for how much of its strength a spot of the robot at rest uses. */
const stressing = /* glsl */ `
  uniform highp sampler3D shares;
  uniform vec3 low, wide;
  uniform float stressed;
  uniform vec4 kinds;
  uniform vec3 scale[${SCALE.length}];
  vec3 stressAt(vec3 at) {
    if (stressed > 1.5) at.y = -at.y;
    vec4 all = texture(shares, (at - low) / wide) * kinds;
    float share = max(max(all.x, all.y), max(all.z, all.w)) * ${(SCALE.length - 1).toFixed(1)};
    int k = min(int(share), ${SCALE.length - 2});
    vec3 color = mix(scale[k], scale[k + 1], share - float(k));
    return mix(color / 12.92, pow((color + 0.055) / 1.055, vec3(2.4)), step(0.04045, color));
  }
`;

const cutting = /* glsl */ `
  uniform vec4 cuts[3];
  bool cutAway(vec3 at) {
    return dot(cuts[0].xyz, at) > cuts[0].w || dot(cuts[1].xyz, at) > cuts[1].w || dot(cuts[2].xyz, at) > cuts[2].w;
  }
  uniform float fade;
  float speckle(vec2 at) { return fract(52.9829189 * fract(dot(at, vec2(0.06711056, 0.00583715)))); }
`;

const lighting = /* glsl */ `
  precision highp sampler2DShadow;
  uniform vec3 keyWay, skyWay, side, stage;
  uniform sampler2DShadow keyMap, skyMap;
  uniform mat4 keyMatrix, skyMatrix;
  uniform float still, texel, grain, night;
  const float KEY = 1.32, SKY = 0.56;

  float lit(sampler2DShadow map, mat4 matrix, vec3 at, vec3 normal, bool soft) {
    vec3 spot = (matrix * vec4(at + normal * grain * 1.6, 1.0)).xyz;
    if (any(lessThan(spot, vec3(0.0))) || any(greaterThan(spot, vec3(1.0)))) return 1.0;
    if (!soft) return textureLod(map, spot, 0.0);
    #define NEAR(x, y) textureLod(map, spot + vec3(x, y, 0.0) * texel * 1.6, 0.0)
    return (NEAR(-1.0, -1.0) + NEAR(0.0, -1.0) + NEAR(1.0, -1.0) + NEAR(-1.0, 0.0) + NEAR(0.0, 0.0) + NEAR(1.0, 0.0)
      + NEAR(-1.0, 1.0) + NEAR(0.0, 1.0) + NEAR(1.0, 1.0)) / 9.0;
  }
  float key(vec3 at, vec3 normal) {
    float facing = dot(normal, keyWay);
    return facing <= 0.0 ? 0.0 : facing * lit(keyMap, keyMatrix, at, normal, still < 0.5);
  }
  float open(vec3 at, vec3 normal) { return still < 0.5 ? 1.0 : lit(skyMap, skyMatrix, at, normal, false); }
  float sky(vec3 at, vec3 normal) {
    if (still < 0.5) return 0.5 + 0.5 * normal.z;
    float facing = dot(normal, skyWay);
    return facing <= 0.0 ? 0.0 : 2.0 * facing * lit(skyMap, skyMatrix, at, normal, false);
  }
`;

const partVertex = /* glsl */ `
  attribute vec4 paint; // color, and how much it glows
  attribute vec4 finish; // roughness, metal
  varying vec3 vAt, vRest, vNormal;
  varying vec4 vPaint;
  varying vec2 vFinish;
  void main() {
    vec4 at = modelMatrix * vec4(position, 1.0);
    vAt = at.xyz;
    vRest = position;
    vNormal = mat3(modelMatrix) * normal;
    vPaint = vec4(mix(paint.rgb / 12.92, pow((paint.rgb + 0.055) / 1.055, vec3(2.4)), step(0.04045, paint.rgb)), paint.a);
    vFinish = finish.xy;
    gl_Position = projectionMatrix * viewMatrix * at;
  }
`;

const partFragment = /* glsl */ `
  ${lighting}
  ${cutting}
  uniform float stripes;
  uniform vec4 glow;
  varying vec3 vAt, vRest, vNormal;
  varying vec4 vPaint;
  varying vec2 vFinish;

  // The room as a mirror would show it: pale above, darker below, one big lamp and a strip light
  vec3 room(vec3 way, float rough) {
    float blur = 0.08 + rough * 0.9;
    vec3 ahead = normalize(cross(vec3(0.0, 0.0, 1.0), side));
    float x = dot(way, side), y = dot(way, ahead);
    vec3 low = stage * mix(0.42, 0.9, night), high = mix(vec3(0.62, 0.66, 0.7), vec3(0.3, 0.33, 0.37), night);
    vec3 color = mix(low, high, smoothstep(-blur, blur * 1.2, way.z));
    float lamp = smoothstep(-blur, blur, 0.5 - abs(x + 0.35)) * smoothstep(-blur, blur, way.z - 0.45);
    float strip = smoothstep(-blur, blur, 0.12 - abs(x - 0.8)) * smoothstep(-blur, blur, 0.75 - abs(way.z - 0.2));
    return color + vec3(1.0, 0.98, 0.94) * (lamp * 2.4 + strip * 1.3) / (1.0 + rough * 1.5);
  }

  void main() {
    if (cutAway(vAt) || (fade < 1.0 && speckle(gl_FragCoord.xy) >= fade)) discard;
    vec3 toEye = normalize(cameraPosition - vAt);
    vec3 normal = normalize(vNormal) * (gl_FrontFacing ? 1.0 : -1.0);
    vec3 paint = vPaint.rgb;
    float rough = clamp(vFinish.x, 0.08, 1.0), metal = vFinish.y;

    if (stripes > 0.5) {
      float wide = stripes > 1.5 ? 9.0 : 5.0, part = stripes > 1.5 ? 0.5 : 0.24;
      float along = (vRest.x + vRest.y * 0.94 + vRest.z * 1.06) / wide;
      float soft = fwidth(along);
      float band = smoothstep(-soft, soft, part * 0.5 - abs(fract(along) - 0.5));
      band = mix(band, part, smoothstep(0.35, 0.8, soft));
      vec3 other = dot(paint, vec3(0.3, 0.6, 0.1)) > 0.16 ? paint * 0.3 : paint + 0.32;
      paint = mix(paint, other, band * (stripes > 1.5 ? 0.85 : 0.6));
    }

    float sun = key(vAt, normal), above = sky(vAt, normal);
    vec3 below = stage * 0.42 * (0.5 - 0.5 * normal.z);
    vec3 color = paint * (1.0 - metal) * (sun * KEY + above * SKY * vec3(0.95, 0.98, 1.0) + below + 0.05);

    // Shine
    vec3 straight = mix(vec3(0.04), paint, metal);
    float facing = clamp(dot(normal, toEye), 0.0, 1.0);
    vec3 edge = straight + (max(vec3(1.0 - rough), straight) - straight) * pow(1.0 - facing, 5.0);
    vec3 half_ = normalize(keyWay + toEye);
    float a = rough * rough, b = clamp(dot(normal, half_), 0.0, 1.0);
    float d = b * b * (a * a - 1.0) + 1.0;
    float shine = a * a / (3.14 * d * d) / (4.0 * mix(0.35, 1.0, facing));
    color += straight * min(shine, 12.0) * sun * KEY;
    color += edge * room(reflect(-toEye, normal), rough) * mix(0.35, 1.0, open(vAt, normal)) * mix(0.8, 1.0, metal);

    color += vPaint.rgb * vPaint.a * 1.6;
    color = mix(color, glow.rgb * (0.55 + 0.6 * facing), glow.a);
    gl_FragColor = vec4(color, 1.0);
  }
`;

/** Dull and evenly lit, so that the colors on the part are the ones of the scale. */
const stressFragment = /* glsl */ `
  ${lighting}
  ${cutting}
  ${stressing}
  uniform float stripes;
  varying vec3 vAt, vRest, vNormal;
  void main() {
    if (cutAway(vAt) || (fade < 1.0 && speckle(gl_FragCoord.xy) >= fade)) discard;
    vec3 normal = normalize(vNormal) * (gl_FrontFacing ? 1.0 : -1.0);
    vec3 paint = stressed > 0.5 ? stressAt(vRest) : mix(vec3(0.6), vec3(0.3), night);
    if (stripes > 0.5) {
      float along = (vRest.x + vRest.y * 0.94 + vRest.z * 1.06) / 6.0, soft = fwidth(along);
      float band = smoothstep(-soft, soft, 0.15 - abs(fract(along) - 0.5));
      paint = mix(paint, vec3(0.45), 0.75 * mix(band, 0.3, smoothstep(0.35, 0.8, soft)));
    }
    gl_FragColor = vec4(paint * (0.38 + 0.46 * key(vAt, normal) + 0.3 * sky(vAt, normal)), 1.0);
  }
`;

const ghostFragment = /* glsl */ `
  ${cutting}
  uniform float night, ghosts;
  uniform vec4 glow;
  varying vec3 vAt, vRest, vNormal;
  varying vec4 vPaint;
  void main() {
    if (cutAway(vAt)) discard;
    vec3 toEye = normalize(cameraPosition - vAt);
    float rim = pow(1.0 - abs(dot(normalize(vNormal), toEye)), 2.2);
    vec3 tone = mix(mix(vPaint.rgb, vec3(0.2, 0.23, 0.25), 0.7), vec3(0.62, 0.68, 0.72), night);
    gl_FragColor = vec4(mix(tone, glow.rgb, glow.a), mix(0.035 + 0.3 * rim, 0.014 + 0.15 * rim, night) * fade * ghosts);
  }
`;

const shared = { ...light, ...own };
const material = (vertexShader: string, fragmentShader: string, side: Side, more = {}) =>
  new ShaderMaterial({ uniforms: shared, vertexShader, fragmentShader, side, ...more });

export const solid = material(partVertex, partFragment, FrontSide);
/** For when the robot is cut open, and thin parts show their inside. */
export const solidCut = material(partVertex, partFragment, DoubleSide);
/** How much of its strength each spot uses. */
export const stress = material(partVertex, stressFragment, DoubleSide);
export const ghost = material(partVertex, ghostFragment, FrontSide, { transparent: true, depthWrite: false });

const flatVertex = /* glsl */ `
  varying vec3 vAt;
  void main() {
    vec4 at = modelMatrix * vec4(position, 1.0);
    vAt = at.xyz;
    gl_Position = projectionMatrix * viewMatrix * at;
  }
`;

/** Draws only depth, for shadows. */
export const shade = material(flatVertex, /* glsl */ `
  ${cutting}
  varying vec3 vAt;
  void main() {
    if (cutAway(vAt) || fade < 0.5) discard;
    gl_FragColor = vec4(1.0);
  }
`, DoubleSide);

export const ground = material(flatVertex, /* glsl */ `
  ${lighting}
  varying vec3 vAt;
  void main() {
    vec3 up = vec3(0.0, 0.0, 1.0);
    float full = keyWay.z * KEY + SKY * (still < 0.5 ? 1.0 : 2.0 * skyWay.z);
    float now = key(vAt, up) * KEY + sky(vAt, up) * SKY;
    // One direction of light alone may be brighter than average, so compare with the average
    float average = keyWay.z * KEY + SKY;
    gl_FragColor = vec4(stage * (1.0 + (now - full) / average * mix(0.9, 0.75, night)), 1.0);
  }
`, FrontSide);

/** Marks the parts to outline: red for the picked one, green for the one under the pointer. */
export const mark = material(flatVertex, /* glsl */ `
  ${cutting}
  uniform vec4 glow;
  varying vec3 vAt;
  void main() {
    if (cutAway(vAt)) discard;
    gl_FragColor = vec4(glow.rgb, 1.0);
  }
`, DoubleSide);

// --- Cut faces. Each solid piece flips a bit for every surface behind a pixel. Where an odd
// number is left, the cut goes through the piece, and its cut face is drawn there.

export const cutMask = (cut: IUniform<Vector4>) =>
  new ShaderMaterial({
    uniforms: { cut },
    vertexShader: flatVertex,
    fragmentShader: /* glsl */ `
      uniform vec4 cut;
      varying vec3 vAt;
      void main() {
        if (dot(cut.xyz, vAt) > cut.w) discard;
        gl_FragColor = vec4(0.0);
      }
    `,
    side: DoubleSide, colorWrite: false, depthWrite: false, depthTest: false,
    stencilWrite: true, stencilFunc: AlwaysStencilFunc,
    stencilFail: InvertStencilOp, stencilZFail: InvertStencilOp, stencilZPass: InvertStencilOp,
  });

/** `mine` is which of the three cuts this face belongs to: only the other two can cut it. */
export const cutFace = (mine: number) =>
  new ShaderMaterial({
    // The color is set just before each face is drawn, and in the Stress tool the way back to where the part is at rest
    uniforms: { ...shared, mine: u(mine), color: u(new Color()), back: u(new Matrix4()) },
    vertexShader: flatVertex,
    fragmentShader: /* glsl */ `
      uniform vec4 cuts[3];
      uniform int mine;
      uniform vec3 color;
      uniform float night;
      uniform mat4 back;
      ${stressing}
      varying vec3 vAt;
      void main() {
        for (int k = 0; k < 3; k++)
          if (k != mine && cuts[k].xyz != vec3(0.0) && dot(cuts[k].xyz, vAt) > cuts[k].w) discard;
        gl_FragColor = vec4(stressed > 0.5 ? stressAt((back * vec4(vAt, 1.0)).xyz) : color * mix(1.0, 0.85, night), 1.0);
      }
    `,
    side: DoubleSide,
    stencilWrite: true, stencilRef: 0, stencilFunc: NotEqualStencilFunc,
    stencilFail: ZeroStencilOp, stencilZFail: ZeroStencilOp, stencilZPass: ZeroStencilOp,
  });

/** Where two parts overlap: glows, and shows through everything. */
export const overlap = new ShaderMaterial({
  uniforms: light,
  vertexShader: partVertex.replace("attribute vec4 paint; // color, and how much it glows", "const vec4 paint = vec4(0.0);")
    .replace("attribute vec4 finish; // roughness, metal", "const vec4 finish = vec4(0.0);"),
  fragmentShader: /* glsl */ `
    uniform float time;
    varying vec3 vAt, vNormal;
    void main() {
      float rim = 1.0 - abs(dot(normalize(vNormal), normalize(cameraPosition - vAt)));
      float beat = 0.8 + 0.2 * cos(time * 4.0);
      gl_FragColor = vec4(vec3(1.0, 0.06, 0.03) * (0.9 + 1.6 * rim) * beat, 0.9);
    }
  `,
  side: DoubleSide, transparent: true, depthTest: false, depthWrite: false,
});

/** Call just before a part is drawn with `stress`, or its cut face. Without `one` it has no numbers. */
export function setStress(material: ShaderMaterial, one: Stressed | undefined, stripes = 0, fade = 1) {
  own.stressed.value = one ? (one.mirrored ? 2 : 1) : 0;
  own.stripes.value = stripes;
  own.fade.value = fade;
  if (one) {
    own.shares.value = one.shares;
    own.low.value.copy(one.low);
    own.wide.value.copy(one.wide);
  }
  material.uniformsNeedUpdate = true;
}

const last = new WeakMap<ShaderMaterial, number[]>();
/** Call just before a part is drawn with `material`. */
export function setOwn(material: ShaderMaterial, stripes: number, fade: number, glow?: Color, strength = 0) {
  const now = glow ? [stripes, fade, glow.r, glow.g, glow.b, strength] : [stripes, fade, 0, 0, 0, 0];
  own.stripes.value = stripes;
  own.fade.value = fade;
  own.glow.value.fromArray(now, 2);
  // Most parts look the same as the one before, and sending all values again takes most of the time.
  const before = last.get(material);
  if (before && now.every((value, k) => value === before[k])) return;
  last.set(material, now);
  material.uniformsNeedUpdate = true;
}

