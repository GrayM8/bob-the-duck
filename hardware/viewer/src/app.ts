// The 3D tab. page.ts loads this the first time that somebody opens it.

import { at } from "./dom.ts";
import { load } from "./load.ts";
import * as look from "./look.ts";
import type { Model } from "./page.ts";
import { Panels } from "./panels.ts";
import { Viewer } from "./viewer.ts";

const say = (text: string) => (at("loading-text").textContent = text);

async function begin(): Promise<Model> {
  if (!document.createElement("canvas").getContext("webgl2")) throw new Error("This browser can't draw in 3D (it has no WebGL 2)");
  const loaded = await load((share) => (at("loading-bar").style.width = `${share * 100}%`));
  const viewer = new Viewer(at<HTMLCanvasElement>("stage"), loaded, window.sheet);
  const panels = new Panels(viewer);
  const paint = () => {
    const { color, backgroundColor } = getComputedStyle(at("stage"));
    look.light.stage.value.setStyle(backgroundColor);
    viewer.stage.accent.setStyle(color);
    viewer.stage.hover.setStyle(color);
    look.setNight(look.light.stage.value.g < 0.15);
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
  return {
    go: (goal) => viewer.go(goal),
    sleep: () => viewer.rests(),
    wake: () => {
      viewer.resize();
      panels.fit();
    },
  };
}

window.started = begin();
window.started.catch((error: Error) => {
  console.error(error);
  say(`Bob can't be shown. ${error.message}.`);
  at("loading").classList.add("failed");
});
