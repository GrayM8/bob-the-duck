import { at } from "./dom.ts";
import * as look from "./look.ts";
import { load } from "./load.ts";
import { Panels } from "./panels.ts";
import { Viewer } from "./viewer.ts";

const say = (text: string) => (at("loading-text").textContent = text);

async function begin() {
  if (!document.createElement("canvas").getContext("webgl2")) throw new Error("This browser can't draw in 3D (it has no WebGL 2)");
  const loaded = await load((share) => (at("loading-bar").style.width = `${share * 100}%`));
  const viewer = new Viewer(at<HTMLCanvasElement>("stage"), loaded);
  const panels = new Panels(viewer);
  const paint = () => {
    const { color, backgroundColor } = getComputedStyle(at("stage"));
    look.light.stage.value.setStyle(backgroundColor);
    viewer.stage.accent.setStyle(color);
    viewer.stage.hover.setStyle(color);
    look.light.night.value = look.light.stage.value.g < 0.15 ? 1 : 0;
    viewer.wake();
  };
  paint();
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", paint);
  new MutationObserver(paint).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  panels.fit();
  viewer.look("start");
  viewer.view.cutTo();
  document.body.classList.add("ready");
  Object.assign(window, { bob: viewer }); // for the tests, and for the curious
}

begin().catch((error: Error) => {
  console.error(error);
  say(`Bob can't be shown. ${error.message}.`);
  at("loading").classList.add("failed");
});
