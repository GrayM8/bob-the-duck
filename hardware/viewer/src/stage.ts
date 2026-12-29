// Draws the scene. While something moves: one quick picture at a time. Once it is still: many
// pictures with moved lights, averaged, which gives soft shadows and smooth edges.

import {
  Box3, Color, CustomBlending, DepthTexture, FloatType, HalfFloatType, LessEqualCompare, Matrix4, Mesh,
  OrthographicCamera, PerspectiveCamera, PlaneGeometry, Scene, ShaderMaterial, Sphere, UnsignedIntType,
  Vector2, Vector3, WebGLRenderer, WebGLRenderTarget, AddEquation, ConstantAlphaFactor,
  OneMinusConstantAlphaFactor, NearestFilter, NoBlending,
} from "three";
import type { Object3D } from "three";
import * as look from "./look.ts";

/** What each camera sees. Shadows and outlines draw only their own layer. */
export const SEEN = 0, CASTS = 1, PICKED = 2, POINTED = 3;

const screen = /* glsl */ `
  varying vec2 at;
  void main() { at = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }
`;

class Shadow {
  readonly target: WebGLRenderTarget;
  readonly camera = new OrthographicCamera();
  readonly matrix = new Matrix4();
  constructor(size: number) {
    const depth = new DepthTexture(size, size, UnsignedIntType);
    depth.compareFunction = LessEqualCompare;
    this.target = new WebGLRenderTarget(size, size, { depthTexture: depth });
    this.camera.layers.set(CASTS);
    this.camera.up.set(0, 1, 0.01);
  }
  aim(way: Vector3, around: Sphere) {
    const { camera } = this;
    const r = Math.max(around.radius, 1) * 1.02;
    camera.left = camera.bottom = -r;
    camera.right = camera.top = r;
    camera.near = 0;
    camera.far = r * 4;
    camera.position.copy(around.center).addScaledVector(way, r * 2);
    camera.lookAt(around.center);
    camera.updateMatrixWorld();
    camera.updateProjectionMatrix();
    this.matrix.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5 - 0.0004, 0, 0, 0, 1)
      .multiply(camera.projectionMatrix).multiply(camera.matrixWorldInverse);
  }
}

export class Stage {
  readonly renderer: WebGLRenderer;
  readonly scene = new Scene();
  readonly camera = new PerspectiveCamera(26, 1, 5, 20000);
  /** What must be in the light, and where the ground is. */
  readonly bounds = new Box3();
  readonly ground: Mesh;
  /** The light and sharp picture is ready. */
  done = false;
  /** Pictures averaged when still. */
  samples = 72;
  accent = new Color("#f28a00");
  hover = new Color("#f28a00");

  private readonly key: Shadow;
  private readonly sky: Shadow;
  private readonly main: WebGLRenderTarget;
  private readonly sum: WebGLRenderTarget;
  private readonly quick: WebGLRenderTarget;
  private readonly marks: WebGLRenderTarget;
  private readonly quad = new Mesh(new PlaneGeometry(2, 2));
  private readonly flat = new OrthographicCamera();
  private readonly copy: ShaderMaterial;
  private readonly finish: ShaderMaterial;
  private count = -1;
  private pace = 1;
  private marked = false;
  /** Fewer pixels, for a machine that can't keep up. */
  private share = 1;
  private late = 0;
  private shape: [number, number, number] = [1, 1, 1];
  private readonly size = new Vector2(1, 1);
  private readonly around = new Sphere();

  /** A phone: fewer pixels and coarser shadows. */
  readonly small: boolean;

  constructor(canvas: HTMLCanvasElement, small: boolean) {
    this.small = small;
    this.renderer = new WebGLRenderer({ canvas, antialias: false, alpha: false, stencil: false, powerPreference: "high-performance" });
    this.renderer.autoClear = false;
    this.renderer.info.autoReset = false;
    this.camera.up.set(0, 0, 1);
    this.key = new Shadow(small ? 1536 : 2560);
    this.sky = new Shadow(small ? 768 : 1280);
    const plain = { type: HalfFloatType, depthBuffer: false };
    this.main = new WebGLRenderTarget(1, 1, { type: HalfFloatType, samples: 4, stencilBuffer: true });
    // Averaging many pictures needs fine steps, or it goes blotchy
    const fine = this.renderer.extensions.has("EXT_float_blend") && this.renderer.extensions.has("EXT_color_buffer_float");
    this.sum = new WebGLRenderTarget(1, 1, {
      ...plain, type: fine ? FloatType : HalfFloatType, minFilter: NearestFilter, magFilter: NearestFilter,
    });
    this.quick = new WebGLRenderTarget(1, 1, plain);
    this.marks = new WebGLRenderTarget(1, 1, { depthBuffer: false });
    for (const { target } of [this.key, this.sky]) this.renderer.initRenderTarget(target);
    this.quad.frustumCulled = false;
    this.copy = new ShaderMaterial({
      uniforms: { from: { value: this.main.texture } },
      vertexShader: screen,
      fragmentShader: `uniform sampler2D from; varying vec2 at; void main() { gl_FragColor = vec4(min(texture2D(from, at).rgb, 24.0), 1.0); }`,
      blending: CustomBlending, blendEquation: AddEquation, blendSrc: ConstantAlphaFactor, blendDst: OneMinusConstantAlphaFactor,
      depthTest: false, depthWrite: false, transparent: true,
    });
    this.finish = new ShaderMaterial({
      uniforms: {
        quick: { value: this.quick.texture }, sum: { value: this.sum.texture }, marks: { value: this.marks.texture },
        ready: { value: 0 }, marked: { value: 0 }, step: { value: new Vector2() }, wide: { value: 2 },
        accent: { value: this.accent }, hover: { value: this.hover },
      },
      vertexShader: screen,
      fragmentShader: /* glsl */ `
        uniform sampler2D quick, sum, marks;
        uniform float ready, marked, wide;
        uniform vec2 step;
        uniform vec3 accent, hover;
        varying vec2 at;
        vec3 calm(vec3 c) { // leaves most colors alone and rolls off only what is too bright
          float top = max(c.r, max(c.g, c.b));
          if (top < 0.72) return c;
          float now = 1.0 - 0.0784 / (top - 0.72 + 0.28);
          return mix(c * now / top, vec3(now), 1.0 - 1.0 / (0.12 * (top - now) + 1.0));
        }
        void main() {
          vec3 color = calm(mix(texture2D(quick, at).rgb, texture2D(sum, at).rgb, ready));
          vec2 edge = at - 0.5;
          color *= 1.0 - 0.22 * dot(edge, edge);
          if (marked > 0.5) {
            vec2 here = texture2D(marks, at).rg, most = here;
            for (int k = 0; k < 16; k++) {
              float turn = float(k) * 0.3927;
              vec2 way = vec2(cos(turn), sin(turn)) * step * wide;
              most = max(most, max(textureLod(marks, at + way, 0.0).rg, textureLod(marks, at + way * 0.5, 0.0).rg));
            }
            color = mix(color, hover, 0.75 * clamp(most.g - here.g, 0.0, 1.0));
            color = mix(color, accent, clamp(most.r - here.r, 0.0, 1.0));
          }
          color = mix(color * 12.92, 1.055 * pow(max(color, vec3(0.0)), vec3(1.0 / 2.4)) - 0.055, step_(color));
          color += (fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) - 0.5) / 255.0;
          gl_FragColor = vec4(color, 1.0);
        }
      `.replace("void main", "vec3 step_(vec3 c) { return vec3(greaterThan(c, vec3(0.0031308))); }\nvoid main"),
      depthTest: false, depthWrite: false, blending: NoBlending,
    });
    this.ground = new Mesh(new PlaneGeometry(1, 1), look.ground);
    this.ground.renderOrder = -1;
    this.scene.add(this.ground);
    this.scene.matrixWorldAutoUpdate = false;
  }

  resize(width: number, height: number, density: number) {
    this.shape = [width, height, density];
    const most = this.small ? 1.6e6 : 4.2e6;
    const ratio = Math.min(density, 2, Math.sqrt(most / (width * height))) * this.share;
    this.renderer.setPixelRatio(ratio);
    this.renderer.setSize(width, height, false);
    this.renderer.getDrawingBufferSize(this.size);
    for (const target of [this.main, this.sum, this.quick, this.marks]) target.setSize(this.size.x, this.size.y);
    this.finish.uniforms.step!.value.set(1 / this.size.x, 1 / this.size.y);
    this.finish.uniforms.wide!.value = 2.4 * ratio;
    this.camera.aspect = width / height;
    this.changed();
  }

  /** Start again: something looks different now. */
  changed() {
    this.count = -1;
    this.done = false;
  }

  /** Draws the next picture. Call again until `done`. */
  draw(moving: boolean, elapsed: number) {
    this.renderer.info.reset();
    this.bounds.getBoundingSphere(this.around);
    this.ground.position.set(this.around.center.x, this.around.center.y, this.bounds.min.z - 0.3);
    this.ground.scale.setScalar(this.camera.position.distanceTo(this.around.center) * 30 + 20000);
    this.scene.updateMatrixWorld();
    look.light.side.value.setFromMatrixColumn(this.camera.matrixWorld, 0);
    if (moving || this.count < 0) {
      this.late = elapsed > 38 ? this.late + 1 : Math.max(0, this.late - 2);
      if (this.late > 24 && this.share > 0.5) {
        this.share *= 0.8;
        this.late = 0;
        this.resize(...this.shape);
      }
      this.count = 0;
      this.done = false;
      this.shoot(false, 0);
      this.average(this.quick, 1);
      this.outline();
      this.finish.uniforms.ready!.value = 0;
    } else {
      // As many as this machine can do without stuttering
      if (elapsed < 18) this.pace = Math.min(this.pace + 1, 8);
      else if (elapsed > 26) this.pace = Math.max(1, this.pace >> 1);
      for (let k = 0; k < this.pace && this.count < this.samples; k++) {
        this.shoot(true, this.count);
        this.count++;
        this.average(this.sum, 1 / this.count);
      }
      const t = Math.min(1, Math.max(0, (this.count - 8) / 28));
      this.finish.uniforms.ready!.value = t * t * (3 - 2 * t);
      this.done = this.count >= this.samples;
    }
    this.finish.uniforms.marked!.value = this.marked ? 1 : 0;
    this.pass(this.finish, null);
  }

  private shoot(still: boolean, k: number) {
    const { light } = look;
    const { renderer, camera } = this;
    // The lamp stands behind the viewer's left shoulder and goes along when you walk around.
    const az = Math.atan2(camera.position.y - this.around.center.y, camera.position.x - this.around.center.x);
    // Numbers that fill a square evenly
    const [a, b, c, d] = [0.7549, 0.5698, 0.8192, 0.671].map((step) => (0.5 + step * k) % 1) as [number, number, number, number];
    const spread = still ? 0.16 : 0;
    const turn = az - 0.75 + (a - 0.5) * spread * 2, lift = 0.92 + (b - 0.5) * spread * 2;
    light.keyWay.value.set(Math.cos(turn) * Math.cos(lift), Math.sin(turn) * Math.cos(lift), Math.sin(lift));
    this.key.aim(light.keyWay.value, this.around);
    light.still.value = still ? 1 : 0;
    light.texel.value = 1 / this.key.target.width;
    light.grain.value = (this.around.radius * 2) / this.key.target.width;
    this.cast(this.key);
    light.keyMatrix.value = this.key.matrix;
    if (still) {
      const around = c * Math.PI * 2, up = Math.max(0.03, d);
      const flat = Math.sqrt(1 - up * up);
      light.skyWay.value.set(Math.cos(around) * flat, Math.sin(around) * flat, up);
      this.sky.aim(light.skyWay.value, this.around);
      this.cast(this.sky);
      light.skyMatrix.value = this.sky.matrix;
    }
    light.keyMap.value = this.key.target.depthTexture;
    light.skyMap.value = this.sky.target.depthTexture;
    // Move the picture by part of a pixel, so edges come out smooth
    const { elements } = camera.projectionMatrix;
    const [x, y] = [elements[8]!, elements[9]!];
    if (still) {
      elements[8] = x + ((a * 7.31) % 1 - 0.5) * 2 / this.size.x;
      elements[9] = y + ((b * 5.17) % 1 - 0.5) * 2 / this.size.y;
    }
    renderer.setRenderTarget(this.main);
    renderer.setClearColor(light.stage.value, 1);
    renderer.clear(true, true, true);
    camera.layers.set(SEEN);
    renderer.render(this.scene, camera);
    elements[8] = x;
    elements[9] = y;
  }

  private cast(shadow: Shadow) {
    look.light.keyMap.value = null;
    look.light.skyMap.value = null;
    this.scene.overrideMaterial = look.shade;
    this.renderer.setRenderTarget(shadow.target);
    this.renderer.clear(true, true, false);
    this.renderer.render(this.scene, shadow.camera);
    this.scene.overrideMaterial = null;
  }

  private outline() {
    const { camera, renderer, scene } = this;
    renderer.setRenderTarget(this.marks);
    renderer.setClearColor(0, 1);
    renderer.clear(true, false, false);
    this.marked = false;
    scene.traverseVisible((one) => {
      if (one.layers.isEnabled(PICKED) || one.layers.isEnabled(POINTED)) this.marked = true;
    });
    if (!this.marked) return;
    camera.layers.set(PICKED);
    camera.layers.enable(POINTED);
    scene.overrideMaterial = look.mark;
    renderer.render(scene, camera);
    scene.overrideMaterial = null;
    camera.layers.set(SEEN);
  }

  /** Mixes the picture just drawn into `into`. */
  private average(into: WebGLRenderTarget, share: number) {
    this.copy.blendAlpha = share;
    this.pass(this.copy, into);
  }

  private pass(material: ShaderMaterial, into: WebGLRenderTarget | null) {
    this.quad.material = material;
    this.renderer.setRenderTarget(into);
    this.renderer.render(this.quad as Object3D, this.flat);
  }
}

