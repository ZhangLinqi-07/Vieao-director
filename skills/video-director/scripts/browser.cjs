// Local frame renderers. Every output sample is evaluated at frame/fps.
const fs = require("node:fs"),
  path = require("node:path"),
  { createRequire } = require("node:module");
const web = path.join(process.env.VD_HOME, "web"),
  modules = path.join(web, "node_modules");
const use = createRequire(path.join(web, "package.json"));
const [jobfile, out] = process.argv.slice(2),
  job = JSON.parse(fs.readFileSync(jobfile, "utf8"));
const { width, height, frames, fps, file, engine } = job;
const browserExecutable = process.env.VD_BROWSER;
const isModel = ["sculta", "glb"].includes(engine);
const useGpu = job._device === "auto";
const report = (kind) => fs.writeFileSync(path.join(path.dirname(jobfile), "device.txt"), kind);
async function motion() {
  const { bundle } = use("@remotion/bundler"),
    { selectComposition, renderMedia } = use("@remotion/renderer");
  const serveUrl = await bundle({
    entryPoint: file,
    rootDir: web,
    publicDir: job.publicDir || null,
    outDir: path.join(path.dirname(jobfile), "bundle"),
    webpackOverride: (config) => ({
      ...config,
      resolve: {
        ...config.resolve,
        modules: [modules, ...(config.resolve?.modules || ["node_modules"])],
      },
    }),
  });
  const opts = {
    serveUrl,
    browserExecutable,
    inputProps: job,
    chromiumOptions: { gl: useGpu ? "angle" : "swangle" },
  };
  const composition = await selectComposition({ ...opts, id: job.composition || "Film" });
  report(useGpu ? "ANGLE (auto)" : "SwiftShader");
  await renderMedia({
    ...opts,
    composition: { ...composition, width, height, fps, durationInFrames: frames },
    codec: "h264",
    muted: true,
    crf: 14,
    concurrency: 2,
    outputLocation: out,
  });
}
async function canvas() {
  const { chromium } = use("playwright-core");
  const source = await use("esbuild").build({
    entryPoints: [isModel ? job._entry : file],
    nodePaths: [modules],
    write: false,
    bundle: true,
    platform: "browser",
    format: "iife",
    globalName: "DirectorScene",
    loader: { ".svg": "dataurl", ".png": "dataurl", ".jpg": "dataurl", ".woff2": "dataurl" },
  });
  const browser = await chromium.launch({
    executablePath: browserExecutable,
    headless: true,
    args: useGpu
      ? ["--use-gl=angle", "--use-angle=d3d11", "--enable-gpu"]
      : ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
  });
  try {
    const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
    page.on("pageerror", (err) => console.error(err.message));
    await page.route(/^https?:/, (route) => route.abort());
    await page.setContent(
      '<style>html,body{margin:0;overflow:hidden}canvas{display:block}</style><canvas id="scene"></canvas>',
    );
    await page.addScriptTag({ content: source.outputFiles[0].text });
    if (isModel) job._model = fs.readFileSync(job._mesh).toString("base64");
    await page.evaluate(async (job) => {
      const canvas = document.querySelector("#scene");
      canvas.width = job.width;
      canvas.height = job.height;
      window.paint = await window.DirectorScene.create(canvas, job);
      await document.fonts.ready;
    }, job);
    report(
      await page.evaluate(() => {
        const c = document.querySelector("#scene");
        const gl = c.getContext("webgl2") || c.getContext("webgl");
        if (!gl) return "Canvas 2D";
        const ext = gl.getExtension("WEBGL_debug_renderer_info");
        return ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
      }),
    );
    for (let frame = 0; frame < frames; frame++) {
      const bmp = await page.evaluate(
        async ({ frame, fps }) => {
          await window.paint(frame / fps, frame);
          return document.querySelector("#scene").toDataURL("image/png").split(",")[1];
        },
        { frame, fps },
      );
      if (!bmp) throw Error("Canvas did not return pixels");
      fs.writeFileSync(
        path.join(out, String(frame).padStart(6, "0") + ".png"),
        Buffer.from(bmp, "base64"),
      );
    }
  } finally {
    await browser.close();
  }
}
(engine === "web" || isModel ? canvas() : motion())
  .then(() => process.exit(0))
  .catch((err) => {
    console.error(err);
    process.exit(1);
  });
