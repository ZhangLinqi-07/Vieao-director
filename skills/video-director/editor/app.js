"use strict";
const $ = (id) => document.getElementById(id);
const icons = {
  folder: "M3 19V5h7l2 3h9v11zM3 12h18",
  plus: "M5 12h14M12 5v14",
  minus: "M5 12h14",
  left: "M19 12H5l6-6M5 12l6 6",
  right: "M5 12h14l-6-6M19 12l-6 6",
  save: "M4 3h13l4 4v14H4zM8 3v6h8V3M8 21v-7h9v7",
  export: "M4 14v6h16v-6M12 15V3l-5 5M12 3l5 5",
  layers: "M2 8l10-5 10 5-10 5zM2 12l10 5 10-5M2 16l10 5 10-5",
  video: "M3 6h12v12H3zM15 10l6-3v10l-6-3",
  cc: "M3 5h18v14H3zM10 10H7v4h3M17 10h-3v4h3",
  prev: "M6 5v14M18 5v14L8 12z",
  next: "M18 5v14M6 5v14l10-7z",
  play: "M6 4v16l13-8z",
  pause: "M8 5v14M16 5v14",
  full: "M3 9V4h6M15 4h6v5M21 15v5h-6M9 20H3v-5",
  undo: "M8 5l-5 5 5 5M3 10h11a6 6 0 016 6v3",
  redo: "M16 5l5 5-5 5M21 10H10a6 6 0 00-6 6v3",
  fit: "M4 5v14M20 5v14M7 12h10M10 9l-3 3 3 3M14 9l3 3-3 3",
  remove: "M6 6l12 12M18 6L6 18",
};
function icon(el, key) {
  el.querySelector("svg")?.remove();
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(svg.namespaceURI, "path");
  path.setAttribute("d", icons[key]);
  svg.append(path);
  el.prepend(svg);
  if (el.title) el.setAttribute("aria-label", el.title);
}
document.querySelectorAll("[data-icon]").forEach((el) => icon(el, el.dataset.icon));
function node(tag, cls, text) {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  if (text !== undefined) el.textContent = text;
  return el;
}
function status(message, error = false) {
  $("status").textContent = message;
  $("status").title = message;
  $("status").classList.toggle("error", error);
}
async function api(action, body = {}) {
  const res = await fetch("api/" + action, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Video-Director": "1",
    },
    body: JSON.stringify(body),
  });
  const reply = await res.json();
  if (!res.ok) throw Error(reply.error || "本地服务未响应");
  return reply;
}
function modal(title, message, button = "", options = false, files = []) {
  $("dialogTitle").textContent = title;
  $("message").textContent = message;
  $("options").hidden = !options;
  $("ok").hidden = !button;
  $("ok").textContent = button;
  $("downloads").replaceChildren();
  for (const [url, text, filename] of files) {
    if (!url) continue;
    const a = node("a", "", text);
    a.href = url;
    a.download = filename;
    $("downloads").append(a);
  }
  const d = $("dialog");
  d.returnValue = "";
  d.showModal();
  return new Promise((resolve) => {
    d.onclose = () => resolve(d.returnValue === "ok");
  });
}
const video = $("viewer");
let project,
  shots = [],
  current = 0,
  position = 0,
  history = [],
  future = [],
  saved = "",
  trusted = false;
let busy = 0,
  working = false,
  playing = false,
  showCC = true,
  dragId = "",
  resizing = false;
let previews = new Map(),
  failures = new Map(),
  pending = new Set(),
  lastEdit = "",
  lastTime = 0;
const selected = () => shots[current];
const total = () => shots.reduce((t, s) => t + s.frames, 0);
const offset = (i) => shots.slice(0, i).reduce((t, s) => t + s.frames, 0);
const key = (s) => JSON.stringify([s.id, s.frames]);
const dirty = () => JSON.stringify(shots) !== saved;
const label = (s) => s.title || s.id;
const cleanRows = () => shots.map(({ id, frames, caption, cues }) => ({ id, frames, caption, cues }));
const body = () => ({ version: project.version, shots: cleanRows() });
const pad = (n) => String(n).padStart(2, "0");
const duration = (n) => Number((n / project.fps).toFixed(3)) + " s";
function clock(n) {
  const f = project.fps,
    t = Math.floor(n / f);
  return (
    pad(Math.floor(t / 60)) + ":" + pad(t % 60) + ":" + String(n % f).padStart(f > 100 ? 3 : 2, "0")
  );
}
function remember(group = "") {
  if (!group || group !== lastEdit || Date.now() - lastTime > 650) {
    history.push({ shots: structuredClone(shots), current });
    if (history.length > 100) history.shift();
  }
  lastEdit = group;
  lastTime = Date.now();
  future = [];
}
function restore(from, to) {
  if (!from.length || working) return;
  to.push({ shots: structuredClone(shots), current });
  const snap = from.pop();
  shots = snap.shots;
  current = snap.current;
  lastEdit = "";
  refresh();
  select(current);
}
function controls() {
  const empty = !shots.length,
    waiting = working || busy > 0;
  $("undo").disabled = !history.length || working;
  $("redo").disabled = !future.length || working;
  $("save").disabled = !dirty() || working;
  $("state").textContent = dirty() ? "有未保存的修改" : "已保存";
  $("state").classList.toggle("dirty", dirty());
  for (const id of ["new", "open", "add", "render", "all"]) $(id).disabled = waiting;
  $("render").disabled = waiting || empty;
  $("all").disabled = waiting || empty;
  $("prev").disabled = $("left").disabled = current <= 0;
  $("next").disabled = $("right").disabled = current >= shots.length - 1;
  $("fields").disabled = working || empty;
  $("play").disabled = empty || working || pending.has(selected() && key(selected()));
  $("count").textContent = shots.length;
  $("all").setAttribute("aria-busy", String(!!busy));
  $("end").textContent = "/ " + clock(total());
}
function setProject(p) {
  stop();
  project = p;
  shots = p.shots;
  saved = JSON.stringify(shots);
  current = position = 0;
  history = [];
  future = [];
  trusted = p.fresh;
  lastEdit = "";
  previews.clear();
  failures.clear();
  pending.clear();
  $("title").textContent = p.title;
  $("title").title = p.folder;
  document.title = p.title + " · Video Director";
  $("format").textContent = p.size.join(" × ") + "  /  " + p.fps + " fps";
  $("frame").style.setProperty("--ratio", p.size[0] / p.size[1]);
  $("zoom").value = 1;
  $("viewport").scrollLeft = 0;
  $("audio").textContent = p.audio ? "预览静音 · 导出含工程音轨" : "静音工程";
  refresh();
  select(0);
  status(p.folder);
  if (trusted) void previewAll();
  else if (shots.length) void previewAll(true);
}
function issue(err) {
  status(err.message, true);
  if (!$("dialog").open) void modal("操作未完成", err.message);
}
async function save() {
  if (working) return false;
  document.activeElement?.blur();
  if (!dirty()) return true;
  working = true;
  controls();
  try {
    const data = await api("save", body());
    project.version = data.version;
    shots = data.shots;
    saved = JSON.stringify(shots);
    status("已保存 · 上一版位于 backups/" + data.backup);
    refresh();
    inspect();
    return true;
  } catch (err) {
    issue(err);
    return false;
  } finally {
    working = false;
    controls();
  }
}
async function choose(kind) {
  if (working || busy) return;
  if (
    dirty() &&
    (!(await modal("保存当前工程？", "继续前会保存当前修改并备份原文件。", "保存并继续")) ||
      !(await save()))
  )
    return;
  working = true;
  controls();
  status("请在系统窗口中选择…");
  try {
    const next = await api(kind, { version: project.version });
    if (next) setProject(next);
    else status("已取消");
  } catch (err) {
    issue(err);
  } finally {
    working = false;
    controls();
  }
}
async function exportMovie() {
  if (working || busy) return;
  const hasSubs = shots.some((s) => s.caption || s.cues?.length);
  $("burn").disabled = !hasSubs;
  if (!hasSubs) $("burn").checked = false;
  if (
    !(await modal(
      "导出视频",
      project.size.join(" × ") +
        "   ·   " +
        project.fps +
        " fps   ·   " +
        duration(total()) +
        "\n将先保存修改，在 out 文件夹创建新 MP4。" +
        (hasSubs ? " 同步输出 SRT。" : "") +
        "\n渲染会执行本地场景代码，请确认工程来源可信。",
      "保存并导出",
      true,
    ))
  )
    return;
  if (!(await save())) return;
  working = true;
  stop();
  controls();
  status("正在按工程分辨率渲染，请保留本窗口…");
  let poll = setInterval(async () => {
    try {
      const p = await api("progress", { version: project.version });
      if (poll && p) {
        const stage = p.done === p.total ? "合成与校验" : "渲染镜头";
        status(
          stage +
            "  " +
            p.done +
            " / " +
            p.total +
            "   ·   并发上限 " +
            p.workers +
            "   ·   " +
            p.codec.toUpperCase(),
        );
      }
    } catch {
      /* The export request reports any failure. */
    }
  }, 1500);
  try {
    const result = await api("render", {
      version: project.version,
      burn: $("burn").checked,
      cpu: $("cpu").checked,
    });
    clearInterval(poll);
    poll = null;
    const h = result.hardware;
    status("已导出至 " + result.file);
    await modal(
      "导出完成",
      result.file + "\n母版编码  " + h.encoder.toUpperCase() + "   ·   并发镜头上限  " + h.workers,
      "",
      false,
      [
        [result.movie, "下载 MP4", project.title + ".mp4"],
        [result.subtitle, "下载字幕", project.title + ".srt"],
      ],
    );
  } catch (err) {
    issue(err);
  } finally {
    clearInterval(poll);
    poll = null;
    working = false;
    controls();
  }
}
async function trust() {
  if (!trusted)
    trusted = await modal(
      "预览本地场景",
      "预览会执行工程中的 Python、JavaScript、Sculta 或 Blender 场景。请仅运行可信工程。",
      "信任并预览",
    );
  return trusted;
}
async function preview(s, force = false, cached = false) {
  const k = key(s);
  if (working || pending.has(k) || (!force && previews.has(k))) return;
  pending.add(k);
  busy++;
  failures.delete(k);
  controls();
  if (s === selected()) show();
  status("正在生成预览 · " + label(s));
  try {
    const data = await api("preview", { ...body(), id: s.id, cached });
    if (!data) return;
    previews.set(k, data);
    failures.delete(k);
  } catch (err) {
    failures.set(k, err.message);
    status(err.message, true);
  } finally {
    pending.delete(k);
    busy--;
    controls();
    paintPosters();
    if (selected() && key(selected()) === k) show();
    if (!busy) {
      const failed = shots.some((item) => failures.has(key(item)));
      const ready = shots.every((item) => previews.has(key(item)));
      status(
        failed
          ? "部分镜头预览失败，选择对应镜头查看详情"
          : ready
            ? "预览就绪 · 空格播放或暂停"
            : "点击生成预览，或按空格播放当前镜头",
        failed,
      );
    }
  }
}
async function previewAll(cached = false) {
  if (working || busy || !shots.length || (!cached && !(await trust()))) return;
  const queue = [selected(), ...shots.filter((s) => s !== selected())];
  async function worker() {
    while (queue.length) await preview(queue.shift(), true, cached);
  }
  await Promise.all([worker(), worker()]);
}
function stop() {
  playing = false;
  video.pause();
  icon($("play"), "play");
}
function captionAt(s, f) {
  return s?.caption || s?.cues?.find((c) => f >= c.start && f < c.end)?.text || "";
}
function cursor() {
  const absolute = offset(current) + position;
  $("now").textContent = clock(absolute);
  $("head").style.left = (100 * absolute) / Math.max(1, total()) + "%";
  $("subtitle").textContent = showCC ? captionAt(selected(), position) : "";
  if (playing) {
    const rect = $("head").getBoundingClientRect(),
      vp = $("viewport"),
      bounds = vp.getBoundingClientRect();
    if (rect.right > bounds.right - 10 || rect.left < bounds.left)
      vp.scrollLeft += rect.left - bounds.left - 30;
  }
}
function show() {
  const s = selected(),
    k = s && key(s),
    data = previews.get(k);
  $("blank").hidden = !!data;
  $("frame").hidden = !data;
  $("preview").hidden = !s || pending.has(k);
  if (!data) {
    video.pause();
    video.removeAttribute("src");
    video.load();
    $("hint").textContent = !s
      ? "添加图片或视频开始剪辑"
      : pending.has(k)
        ? "正在生成「" + label(s) + "」…"
        : failures.get(k) || "「" + label(s) + "」还没有预览";
  } else {
    if (video.getAttribute("src") !== data.src) video.src = data.src;
    video.currentTime = position / project.fps;
  }
  cursor();
}
function select(i, frame = 0, keep = false) {
  if (!keep) stop();
  current = Math.max(0, Math.min(i, shots.length - 1));
  position = Math.max(0, Math.min(frame, (selected()?.frames || 1) - 1));
  for (const container of ["shots", "clips"]) {
    Array.from($(container).children).forEach((el, j) =>
      el.setAttribute("aria-current", String(j === current)),
    );
  }
  const shot = $("shots").children[current];
  if (shot && innerWidth > 850) shot.scrollIntoView({ block: "nearest" });
  inspect();
  controls();
  show();
}
async function start() {
  const s = selected();
  if (!s || working) return;
  if (!previews.has(key(s))) {
    if (!(await trust())) return;
    playing = true;
    if (pending.has(key(s))) {
      while (pending.has(key(s)) && playing) await new Promise((resolve) => setTimeout(resolve, 100));
    }
    if (!playing) return;
    if (!previews.has(key(s))) await preview(s);
    if (!playing || s !== selected() || !previews.has(key(s))) {
      stop();
      return;
    }
  }
  playing = true;
  icon($("play"), "pause");
  try {
    await video.play();
    requestAnimationFrame(tick);
  } catch (e) {
    if (e.name !== "AbortError") {
      stop();
      status("无法播放，请在支持 H.264 的浏览器中打开。", true);
    }
  }
}
function tick() {
  if (!playing || video.paused) return;
  position = Math.min(selected().frames - 1, Math.floor(video.currentTime * project.fps));
  cursor();
  requestAnimationFrame(tick);
}
function toggle() {
  if (playing) stop();
  else void start();
}
video.onended = () => {
  if (!playing) return;
  if (current + 1 < shots.length) {
    select(current + 1, 0, true);
    void start();
  } else {
    stop();
    select(0);
  }
};
function seek(frame) {
  let n = Math.min(total() - 1, Math.max(frame, 0));
  for (let i = 0; i < shots.length; i++) {
    if (n < shots[i].frames) {
      select(i, n);
      return;
    }
    n -= shots[i].frames;
  }
}
function move(from, to) {
  if (working || from === to || from < 0 || to < 0 || to >= shots.length) return;
  remember();
  shots.splice(to, 0, shots.splice(from, 1)[0]);
  refresh();
  select(to);
  status("已移动到第 " + (to + 1) + " 个镜头");
}
function resize(n) {
  const s = selected();
  if (working || !s || n === s.frames) return;
  if (!Number.isSafeInteger(n) || n < 1 || n > project.fps * 86400) {
    inspect();
    status("时长需要在 1 帧到 24 小时之间", true);
    return;
  }
  const cues = s.cues?.map((c) => ({
    ...c,
    start: Math.round((c.start * n) / s.frames),
    end: Math.round((c.end * n) / s.frames),
  }));
  if (cues?.some((c) => c.start >= c.end)) {
    inspect();
    status("时长过短，无法容纳所有分段字幕", true);
    return;
  }
  remember();
  s.frames = n;
  if (cues) s.cues = cues;
  refresh();
  select(current);
  status("时长已修改 · " + n + " 帧");
  if (trusted) void preview(s);
}
function inspect() {
  const s = selected();
  $("index").textContent = s ? pad(current + 1) + " / " + pad(shots.length) : "";
  $("name").textContent = s ? label(s) : "暂无镜头";
  $("engine").textContent = s?.engine || "";
  $("filename").textContent = s?.file || "";
  $("timing").textContent = s ? clock(offset(current)) : "";
  $("frames").value = s?.frames || "";
  $("seconds").value = s ? Number((s.frames / project.fps).toFixed(4)) : "";
  $("caption").hidden = !!s?.cues?.length;
  $("caption").value = s?.caption || "";
  $("cues").replaceChildren();
  $("captionInfo").textContent = s?.cues?.length
    ? "按镜头内帧号编辑。含起始帧，不含结束帧。"
    : "字幕随镜头移动，默认导出为 SRT。";
  s?.cues?.forEach((cue, i) => {
    const box = node("div", "cue"),
      row = node("div", "row"),
      pair = node("div", "pair");
    for (const field of ["start", "end"]) {
      const input = node("input");
      input.type = "number";
      input.value = cue[field];
      input.min = 0;
      input.max = s.frames;
      const desc = field === "start" ? "起" : "止";
      input.setAttribute("aria-label", "字幕 " + (i + 1) + " " + desc + "始边界");
      input.onchange = () => {
        const value = input.valueAsNumber;
        if (
          !Number.isInteger(value) ||
          value < (field === "start" ? s.cues[i - 1]?.end || 0 : cue.start + 1) ||
          value > (field === "start" ? cue.end - 1 : (s.cues[i + 1]?.start ?? s.frames))
        ) {
          input.value = cue[field];
          status("字幕不能倒置、重叠或超出镜头", true);
          return;
        }
        remember();
        cue[field] = value;
        captions();
        cursor();
        controls();
      };
      const l = node("label");
      l.append(input, desc);
      pair.append(l);
    }
    const del = node("button");
    del.title = "删除此条字幕";
    icon(del, "remove");
    del.onclick = () => {
      remember();
      s.cues.splice(i, 1);
      if (!s.cues.length) delete s.cues;
      inspect();
      refresh();
    };
    const area = node("textarea");
    area.rows = 2;
    area.value = cue.text;
    area.setAttribute("aria-label", "字幕 " + (i + 1));
    area.oninput = () => {
      remember(s.id + "-cue-" + i);
      cue.text = area.value;
      captions();
      cursor();
      controls();
    };
    row.append(pair, del);
    box.append(row, area);
    $("cues").append(box);
  });
}
function split() {
  const s = selected();
  if (!s) return;
  const cues = structuredClone(s.cues || [{ start: 0, end: s.frames, text: s.caption || "" }]);
  const i = cues.findIndex((c) => position > c.start && position < c.end);
  let end = 0;
  const gap = cues.findIndex((c) => {
    if (c.start > end) return true;
    end = c.end;
    return false;
  });
  if (gap >= 0) cues.splice(gap, 0, { start: end, end: cues[gap].start, text: "" });
  else if (end < s.frames) cues.push({ start: end, end: s.frames, text: "" });
  else {
    const c = i < 0 ? cues.at(-1) : cues[i];
    if (c.end - c.start < 2) {
      status("没有可拆分的帧", true);
      return;
    }
    const at = i < 0 ? Math.floor((c.start + c.end) / 2) : position;
    cues.splice(cues.indexOf(c) + 1, 0, { start: at, end: c.end, text: "" });
    c.end = at;
  }
  remember();
  delete s.caption;
  s.cues = cues;
  inspect();
  refresh();
  [...$("cues").querySelectorAll("textarea")].find((t) => !t.value)?.focus();
}

function draggable(el, i) {
  el.draggable = true;
  el.setAttribute("aria-current", String(i === current));
  el.ondragstart = (e) => {
    if (resizing || working) {
      e.preventDefault();
      return;
    }
    stop();
    dragId = shots[i].id;
    e.dataTransfer.effectAllowed = "move";
    e.dataTransfer.setData("text/plain", dragId);
    el.classList.add("drag");
  };
  el.ondragend = () => {
    el.classList.remove("drag");
    dragId = "";
    document.querySelectorAll(".target").forEach((x) => x.classList.remove("target"));
  };
  el.ondragover = (e) => {
    if (dragId) {
      e.preventDefault();
      e.dataTransfer.dropEffect = "move";
      el.classList.add("target");
    }
  };
  el.ondragleave = (e) => {
    if (!el.contains(e.relatedTarget)) el.classList.remove("target");
  };
  el.ondrop = (e) => {
    e.preventDefault();
    el.classList.remove("target");
    move(
      shots.findIndex((s) => s.id === dragId),
      i,
    );
    dragId = "";
  };
  el.onclick = () => select(i);
  el.onkeydown = (e) => {
    if (e.altKey && ["ArrowLeft", "ArrowRight"].includes(e.key)) {
      e.preventDefault();
      move(i, i + (e.key === "ArrowLeft" ? -1 : 1));
      $("clips").children[current]?.focus();
    }
  };
}
function trim(handle, i, event) {
  if (event.button !== 0 || working) return;
  event.preventDefault();
  event.stopPropagation();
  select(i);
  resizing = true;
  const s = selected(),
    px = $("strip").clientWidth / total(),
    start = event.clientX;
  const parent = handle.parentNode;
  parent.draggable = false;
  handle.setPointerCapture(event.pointerId);
  let n = s.frames;
  handle.onpointermove = (e) => {
    n = Math.max(1, s.frames + Math.round((e.clientX - start) / px));
    parent.style.width = n * px + "px";
    parent.querySelector(".duration").textContent = duration(n);
    status("时长 · " + n + " 帧 / " + duration(n));
  };
  function done(cancel) {
    resizing = false;
    handle.onpointermove = handle.onpointerup = handle.onpointercancel = null;
    parent.draggable = true;
    if (!cancel) resize(n);
    refresh();
  }
  handle.onpointerup = () => done(false);
  handle.onpointercancel = () => done(true);
}
function paintPosters() {
  shots.forEach((s, i) => {
    const poster = $("shots").children[i]?.querySelector(".poster");
    const film = $("clips").children[i]?.querySelector(".film");
    const url = previews.get(key(s))?.thumb;
    if (!poster || !film) return;
    poster.textContent = url ? "" : pending.has(key(s)) ? "…" : pad(i + 1);
    poster.style.backgroundImage = film.style.backgroundImage = url ? 'url("' + url + '")' : "none";
  });
}
function refresh() {
  $("shots").replaceChildren();
  $("clips").replaceChildren();
  const sum = total();
  shots.forEach((s, i) => {
    const b = node("button", "shot"),
      desc = node("div");
    desc.append(
      node("strong", "", pad(i + 1) + "  " + label(s)),
      node("small", "", duration(s.frames) + " · " + s.engine),
    );
    b.title = label(s) + " · " + s.file;
    b.append(node("span", "poster"), desc);
    draggable(b, i);
    $("shots").append(b);
    const clip = node("button", "clip");
    clip.style.width = (100 * s.frames) / sum + "%";
    clip.title = pad(i + 1) + " " + label(s) + " · " + s.frames + " 帧";
    const line = node("span", "topline"),
      handle = node("i", "handle");
    line.append(
      node("span", "file", pad(i + 1) + "  " + label(s)),
      node("span", "duration", duration(s.frames)),
    );
    handle.title = "拖动调整时长";
    handle.onpointerdown = (e) => trim(handle, i, e);
    clip.append(line, node("span", "film"), handle);
    draggable(clip, i);
    $("clips").append(clip);
  });
  ruler();
  captions();
  paintPosters();
  cursor();
  controls();
}
function ruler() {
  $("strip").style.width = 100 * Number($("zoom").value) + "%";
  const secs = total() / project.fps;
  const px = $("strip").clientWidth / (secs || 1);
  const spacing =
    [0.1, 0.2, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1800, 3600].find(
      (step) => step * px >= 62,
    ) || Math.ceil(64 / px);
  $("ruler").replaceChildren();
  for (let j = 0; (j * spacing) / 5 < secs; j++) {
    const t = (j * spacing) / 5,
      major = j % 5 === 0;
    const mark = node(
      "span",
      "rulermark" + (major ? "" : " minor"),
      major
        ? t < 60
          ? Number(t.toFixed(2)) + "s"
          : Math.floor(t / 60) + ":" + pad(Math.floor(t % 60))
        : "",
    );
    mark.style.left = (100 * t) / secs + "%";
    if ((secs - t) * px > (major ? 38 : 2)) $("ruler").append(mark);
  }
}
function captions() {
  $("captions").replaceChildren();
  const sum = total();
  shots.forEach((s, i) => {
    const box = node("div", "sub");
    box.style.width = (100 * s.frames) / sum + "%";
    const cues = s.cues?.length
      ? s.cues
      : s.caption
        ? [{ start: 0, end: s.frames, text: s.caption }]
        : [];
    for (const c of cues) {
      const b = node("button", "", c.text || "待填写");
      b.title = c.text;
      b.style.left = (c.start * 100) / s.frames + "%";
      b.style.width = ((c.end - c.start) * 100) / s.frames + "%";
      b.onclick = () => {
        select(i, c.start);
        ($("caption").hidden
          ? $("cues").querySelectorAll("textarea")[cues.indexOf(c)]
          : $("caption")
        ).focus();
      };
      box.append(b);
    }
    $("captions").append(box);
  });
}
$("ruler").onpointerdown = (e) => {
  if (!shots.length) return;
  $("ruler").setPointerCapture(e.pointerId);
  const rect = $("ruler").getBoundingClientRect();
  const update = (ev) => seek(Math.floor(((ev.clientX - rect.left) * total()) / rect.width));
  $("ruler").onpointermove = update;
  update(e);
  $("ruler").onlostpointercapture = () => ($("ruler").onpointermove = null);
};
$("caption").oninput = () => {
  const s = selected();
  remember(s.id + "-caption");
  s.caption = $("caption").value;
  captions();
  cursor();
  controls();
};
$("seconds").onchange = () => resize(Math.round($("seconds").valueAsNumber * project.fps));
$("frames").onchange = () => resize($("frames").valueAsNumber);
$("left").onclick = () => move(current, current - 1);
$("right").onclick = () => move(current, current + 1);
$("prev").onclick = () => select(current - 1);
$("next").onclick = () => select(current + 1);
$("all").onclick = () => previewAll();
$("preview").onclick = async () => {
  if (await trust()) await preview(selected(), true);
};
$("viewer").onclick = $("play").onclick = toggle;
$("cc").onclick = () => {
  showCC = !showCC;
  $("cc").setAttribute("aria-pressed", String(showCC));
  cursor();
};
$("fullscreen").onclick = () =>
  document.fullscreenElement
    ? document.exitFullscreen()
    : document.querySelector(".screen").requestFullscreen();
$("split").onclick = split;
$("undo").onclick = () => restore(history, future);
$("redo").onclick = () => restore(future, history);
$("zoom").oninput = ruler;
for (const [name, change] of [
  ["minus", -0.3],
  ["plus", 0.3],
  ["fit", 0],
]) {
  $(name).onclick = () => {
    $("zoom").value = change ? Number($("zoom").value) + change : 1;
    ruler();
  };
}
for (const id of ["open", "new", "add"]) $(id).onclick = () => choose(id);
$("save").onclick = save;
$("render").onclick = exportMovie;
document.addEventListener("keydown", (e) => {
  if (!project || $("dialog").open || working || e.isComposing) return;
  const mod = e.ctrlKey || e.metaKey;
  if (mod && e.key.toLowerCase() === "s") {
    e.preventDefault();
    void save();
    return;
  }
  if (["INPUT", "TEXTAREA"].includes(e.target.tagName)) return;
  if (mod && e.key.toLowerCase() === "z") {
    e.preventDefault();
    $(e.shiftKey ? "redo" : "undo").click();
  }
  if (e.code === "Space" && !e.repeat) {
    e.preventDefault();
    toggle();
  }
  if (!e.altKey && !mod && shots.length && ["ArrowLeft", "ArrowRight"].includes(e.key)) {
    e.preventDefault();
    seek(offset(current) + position + (e.key === "ArrowLeft" ? -1 : 1));
  }
});
window.addEventListener("beforeunload", (e) => {
  if (project && (dirty() || working)) {
    e.preventDefault();
    e.returnValue = "";
  }
});
window.addEventListener("resize", () => {
  if (project) ruler();
});
api("project").then(setProject).catch(issue);
