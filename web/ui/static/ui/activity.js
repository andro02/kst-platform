// The mark next to "Runs" in the menu: something is running, or finished since the person looked.
// The server is asked only while something runs. A page that shows an unfinished run
// (data-live on the body) reloads when that run gets further; other pages get a short notice.
(function () {
  "use strict";
  const EVERY = 2000;
  const mark = document.getElementById("run-activity");
  if (!mark) return;
  const live = document.body.dataset.live || "";
  const title = document.title;
  let running = null;          // ids of unfinished runs at the last look

  function show(active, fresh) {
    mark.className = fresh ? "mark mark-new" : active ? "mark mark-active" : "";
    mark.textContent = fresh || "";
    const text = [active && `${active} running`, fresh && `${fresh} finished, not seen yet`].filter(Boolean).join(", ");
    mark.title = text;
    if (text) { mark.setAttribute("role", "img"); mark.setAttribute("aria-label", text); }
    else { mark.removeAttribute("role"); mark.removeAttribute("aria-label"); }
    document.title = fresh ? `(${fresh}) ${title}` : title;
  }

  function notice(run) {
    const box = document.createElement("div");
    box.className = `run-notice run-notice-${run.status}`;
    const link = document.createElement("a");
    link.href = `/runs/${run.id}`;
    link.textContent = run.status === "succeeded" ? "See the results" : "See what went wrong";
    const text = document.createElement("p");
    text.textContent = `${run.status === "succeeded" ? "Run finished" : "Run failed"}: ${run.steps}. `;
    text.append(link);
    const close = document.createElement("button");
    close.type = "button";
    close.className = "link";
    close.textContent = "Close";
    close.addEventListener("click", () => box.remove());
    box.append(text, close);
    document.getElementById("run-notices").append(box);
  }

  async function look() {
    let now;
    try {
      const response = await fetch(mark.dataset.url);
      if (response.status === 401) return;                 // signed out
      now = await response.json();
    } catch (error) {
      return void setTimeout(look, 5 * EVERY);             // the site is restarting
    }
    const unfinished = now.runs.filter((run) => run.unfinished);
    if (live) {
      const shown = live.split(" ").map((entry) => entry.split(":")[0]);
      const state = unfinished.filter((run) => shown.includes(run.id)).map((run) => `${run.id}:${run.status}:${run.done}`);
      if (state.slice().sort().join(" ") !== live.split(" ").sort().join(" ")) return void window.location.reload();
    }
    if (running) now.runs.filter((run) => !run.unfinished && running.includes(run.id)).forEach(notice);
    running = unfinished.map((run) => run.id);
    show(now.active, now.new);
    if (now.active) setTimeout(look, EVERY);
  }

  show(Number(mark.dataset.active), Number(mark.dataset.new));
  if (Number(mark.dataset.active)) look();

  // times that go on, and hints that are useful only after a while
  const opened = Date.now();
  const passed = () => Math.round((Date.now() - opened) / 1000);
  const duration = (s) => (s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${s % 60} s`);
  const times = document.querySelectorAll("[data-seconds]");
  const late = document.querySelectorAll("[data-show-after]");
  const tick = () => {
    times.forEach((node) => (node.textContent = duration(Number(node.dataset.seconds) + passed())));
    late.forEach((node) => (node.hidden = passed() < Number(node.dataset.showAfter)));
  };
  if (times.length || late.length) { tick(); setInterval(tick, 1000); }
})();
