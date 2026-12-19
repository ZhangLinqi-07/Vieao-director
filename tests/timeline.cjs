// Use a disposable demo project. This test modifies and exports it.
const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
(async () => {
  const url = process.argv[2],
    shotsDir = process.argv[3];
  assert.match(url, /^http:\/\/127\.0\.0\.1:\d+\/[\w-]+\/$/);
  const browser = await chromium.launch({ channel: "msedge", headless: true });
  const errors = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, locale: "zh-CN" });
    page.on("pageerror", (e) => {
      errors.push(e.message);
      console.log(e.message);
    });
    page.on("console", (msg) => {
      if (msg.type() === "error") console.log(msg.text());
    });
    page.on("response", async (res) => {
      if (res.status() >= 400)
        console.log(res.status(), res.url().split("/").at(-1), (await res.text()).slice(-600));
    });
    await page.goto(url);
    await page.waitForSelector(".clip", { timeout: 10000 });
    if ((await page.locator("#all").isEnabled()) && !(await page.locator("video").isVisible())) {
      await page.click("#all");
      if (await page.locator("#dialog").isVisible()) await page.click("#ok");
    }
    await page.waitForFunction(
      () => document.querySelector("#all").getAttribute("aria-busy") === "false",
      null,
      { timeout: 120000 },
    );
    await page.locator(".shot").first().click();
    await page.waitForFunction(() => document.querySelector("video").readyState >= 2, null, {
      timeout: 15000,
    });
    await page.waitForTimeout(200);
    for (const [width, height] of [
      [1440, 900],
      [1280, 720],
      [960, 720],
      [390, 844],
    ]) {
      await page.setViewportSize({ width, height });
      if (shotsDir)
        await page.screenshot({
          path: path.join(shotsDir, "screen-" + width + ".png"),
          fullPage: true,
        });
      assert(
        await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),
        "horizontal overflow " + width,
      );
      assert(
        await page.evaluate(() => document.getElementById("viewport").clientWidth > 250),
        "timeline collapsed " + width,
      );
    }
    if (process.argv[4] === "inspect") return;
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.click("#play");
    await page.waitForFunction(() => document.querySelector("video").currentTime > 0.2);
    await page.click("#play");
    await page.click("#next");
    assert.match(await page.locator("#name").textContent(), /远山/);
    const clips = page.locator(".clip");
    await clips.nth(1).dragTo(clips.nth(3));
    assert.match(await clips.nth(3).textContent(), /远山/);
    await page.click("#undo");
    assert.match(await clips.nth(1).textContent(), /远山/);
    await page.click("#redo");
    assert.match(await clips.nth(3).textContent(), /远山/);
    await page.fill("#frames", "65");
    await page.press("#frames", "Tab");
    assert.equal(await page.inputValue("#frames"), "65");
    await page.fill("#caption", "在远山之上");
    await page.click("#split");
    assert.equal(await page.locator(".cue").count(), 2);
    await page.locator(".cue textarea").nth(1).fill("第二段字幕");
    await page.click("#save");
    await page.waitForFunction(() => document.getElementById("state").textContent === "已保存");
    await page.reload();
    await page.waitForSelector(".clip");
    await clips.nth(3).click();
    assert.equal(await page.inputValue("#frames"), "65");
    assert.equal(await page.locator(".cue textarea").nth(1).inputValue(), "第二段字幕");
    const handle = await page.locator(".handle").nth(2).boundingBox();
    await page.mouse.move(handle.x + 4, handle.y + 8);
    await page.mouse.down();
    await page.mouse.move(handle.x + 45, handle.y + 8, { steps: 8 });
    await page.mouse.up();
    assert(Number(await page.inputValue("#frames")) > 78);
    await page.click("#render");
    await page.check("#burn");
    await page.click("#ok");
    await page.waitForFunction(() => document.querySelector("#dialog[open]") !== null, null, {
      timeout: 120000,
    });
    assert.equal(
      await page.locator("#dialogTitle").textContent(),
      "导出完成",
      await page.locator("#message").textContent(),
    );
    assert.equal(await page.locator("#downloads a").count(), 2);
    const srt = await page.evaluate(
      async () => await (await fetch(document.querySelector("#downloads a:last-child").href)).text(),
    );
    assert(srt.includes("第二段字幕"));
    console.log(
      "PASS playback / drag reorder / undo+redo / frames / split subtitles / disk save / trim / export",
    );
  } finally {
    await browser.close();
    assert.deepEqual(errors, []);
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
