// Pipeline builder: the user picks every step before anything runs.
// What can be added is asked from the API (/api/pipelines/options), so the page
// never offers a step that cannot run; the API checks the whole pipeline again
// before running it.
(function () {
  "use strict";

  const config = JSON.parse(document.getElementById("builder-config").textContent);
  const analyses = {};
  config.catalogue.forEach((group) => group.analyses.forEach((a) => (analyses[a.id] = a)));
  const datasetsById = Object.fromEntries(config.datasets.map((d) => [d.id, d]));

  const state = { data: {}, steps: [], selected: null };
  const csrfToken = document.querySelector("input[name=csrfmiddlewaretoken]")?.value || "";
  const kindOfDataInput = Object.fromEntries(Object.entries(config.data_input_names).map(([kind, name]) => [name, kind]));

  // Start with the most recent dataset of each kind that is responses; other kinds are opt-in.
  const latestResponses = config.datasets.find((d) => d.kind === "responses");
  if (latestResponses) state.data[config.data_input_names.responses] = latestResponses.id;
  else if (config.datasets.length) {
    const first = config.datasets[0];
    state.data[config.data_input_names[first.kind]] = first.id;
  }

  const el = (id) => document.getElementById(id);
  function h(tag, attrs, ...children) {
    const node = document.createElement(tag);
    Object.entries(attrs || {}).forEach(([key, value]) => {
      if (value === undefined || value === null || value === false) return;
      if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else if (key === "className") node.className = value;
      else node.setAttribute(key, value === true ? "" : value);
    });
    children.flat(Infinity).forEach((child) => {
      if (child === null || child === undefined || child === false) return;
      node.append(child instanceof Node ? child : document.createTextNode(String(child)));
    });
    return node;
  }
  // first sentence (or the part before a colon) of a description, as a one-line summary
  const summary = (text) => text.split(": ")[0].split(". ")[0].replace(/\.$/, "") + ".";
  const kindChip = (kind) =>
    h("span", { className: `kind kind-${kind}`, title: config.kinds[kind]?.description }, config.kinds[kind]?.label || kind);

  function sourceLabel(source) {
    if (source.startsWith("data.")) {
      const id = state.data[source.slice(5)];
      return `data: ${datasetsById[id]?.name || source.slice(5)}`;
    }
    const index = state.steps.findIndex((s) => s.id === source);
    return `step ${index + 1}: ${state.steps[index]?.analysis}`;
  }
  const specSteps = () => state.steps.map(({ id, analysis, params, inputs }) => ({ id, analysis, params, inputs }));

  async function api(url, body) {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken },
      credentials: "same-origin",
      body: JSON.stringify(body),
    });
    let payload = {};
    try { payload = await response.json(); } catch (_) { /* not JSON */ }
    return { ok: response.ok, status: response.status, payload };
  }

  function showMessage(kind, title, problems) {
    const box = el("messages");
    box.replaceChildren();
    if (!title) return;
    box.append(h("div", { className: kind === "ok" ? "notice" : "problem", role: kind === "ok" ? "status" : "alert" },
      h("p", {}, title),
      problems && problems.length ? h("ul", {}, problems.map((p) => h("li", {}, p))) : null));
  }

  // --- data -------------------------------------------------------------------------
  function renderData() {
    const box = el("data-inputs");
    box.replaceChildren(h("h3", {}, "Data"));
    Object.entries(config.data_input_names).forEach(([kind, name]) => {
      const choices = config.datasets.filter((d) => d.kind === kind);
      if (!choices.length) return;
      const select = h("select", {
        id: `data-${name}`,
        onchange: (event) => {
          const value = event.target.value;
          if (value) state.data[name] = value; else delete state.data[name];
          // drop steps that used this data input, and every step after the first of them
          const first = state.steps.findIndex((s) => Object.values(s.inputs).includes(`data.${name}`));
          if (first >= 0 && !value) state.steps = state.steps.slice(0, first);
          refresh();
        },
      }, h("option", { value: "" }, "Not used"),
         choices.map((d) => h("option", { value: d.id, selected: state.data[name] === d.id }, `${d.name} (${d.items.length} items)`)));
      box.append(h("div", { className: "data-row" }, kindChip(kind), h("label", { for: `data-${name}`, className: "visually-hidden" }, config.kinds[kind].label), select));
    });
  }

  // --- steps ------------------------------------------------------------------------
  function renderSteps() {
    const list = el("steps");
    list.replaceChildren();
    state.steps.forEach((step, index) => {
      const a = analyses[step.analysis];
      const last = index === state.steps.length - 1;
      const params = Object.entries(step.params);
      list.append(h("li", { className: "step" },
        h("div", { className: "step-main" },
          h("p", { className: "step-title" }, h("b", {}, a.function), ` in ${a.package}`),
          h("p", { className: "step-detail" },
            Object.entries(step.inputs).map(([input, source], i) => [i ? "; " : "", `${input} from ${sourceLabel(source)}`]),
            params.length ? `; with ${params.map(([k, v]) => `${k} = ${v}`).join(", ")}` : "")),
        h("div", { className: "step-side" },
          kindChip(a.output.kind),
          last ? h("button", { type: "button", className: "link", onclick: () => { state.steps.pop(); refresh(); } }, "Remove") : null)));
    });
    el("steps-empty").hidden = state.steps.length > 0;
    el("run").disabled = state.steps.length === 0;
    el("check").disabled = state.steps.length === 0;
  }

  // --- options ----------------------------------------------------------------------
  async function renderOptions() {
    const box = el("options");
    el("step-form").hidden = true;
    box.hidden = false;
    box.replaceChildren(h("p", { className: "small muted" }, "Looking up the steps that can come next…"));
    const { ok, payload } = await api("/api/pipelines/options", { steps: specSteps(), data: state.data });
    box.replaceChildren();
    if (!ok) {
      box.append(h("div", { className: "problem", role: "alert" }, h("p", {}, "The pipeline has problems:"),
        h("ul", {}, (payload.problems || [payload.error || "Unknown error"]).map((p) => h("li", {}, p)))));
      return;
    }
    if (!payload.options.length) {
      box.append(h("p", { className: "empty" }, "Choose some data on the left first."));
      return;
    }
    const byCategory = {};
    payload.options.forEach((o) => (byCategory[o.category] = byCategory[o.category] || []).push(o));
    Object.entries(config.categories).forEach(([category, question]) => {
      const options = byCategory[category];
      if (!options) return;
      box.append(h("div", { className: "question" },
        h("h3", {}, question),
        h("ul", { className: "choices" }, options.map((option) => {
          const a = analyses[option.analysis];
          return h("li", {},
            h("button", { type: "button", className: "choice", onclick: () => openForm(option) },
              h("span", { className: "choice-name" }, h("b", {}, a.function), h("span", { className: "package" }, a.package)),
              h("span", { className: "choice-text" }, summary(a.description)),
              h("span", { className: "flow" }, a.inputs.map((i) => kindChip(i.kind)), h("span", { "aria-hidden": "true" }, "→"), kindChip(a.output.kind))));
        }))));
    });
  }

  // --- step form ----------------------------------------------------------------------
  function parameterField(p) {
    const id = `param-${p.name}`;
    let control;
    if (p.choices.length) {
      control = h("select", { id, name: p.name }, p.choices.map((c) =>
        h("option", { value: JSON.stringify(c.value), selected: c.value === p.default }, `${c.value}: ${c.label}`)));
    } else if (p.type === "integer" || p.type === "number") {
      control = h("input", { id, name: p.name, type: "number", step: p.type === "integer" ? 1 : "any",
        min: p.minimum ?? undefined, max: p.maximum ?? undefined, value: p.default ?? "",
        placeholder: p.default === null ? "leave empty to let the method choose" : undefined });
    } else if (p.type === "boolean") {
      control = h("input", { id, name: p.name, type: "checkbox", checked: p.default === true });
    } else {
      control = h("input", { id, name: p.name, type: "text", value: p.default ?? "" });
    }
    return h("div", { className: "field" }, h("label", { for: id }, p.name), control, h("small", {}, p.description));
  }

  function readParameters(form, a) {
    const params = {};
    a.parameters.forEach((p) => {
      const control = form.querySelector(`[name="${p.name}"]`);
      if (p.choices.length) params[p.name] = JSON.parse(control.value);
      else if (p.type === "boolean") params[p.name] = control.checked;
      else if (control.value.trim() === "") return;
      else if (p.type === "integer") params[p.name] = parseInt(control.value, 10);
      else if (p.type === "number") params[p.name] = parseFloat(control.value);
      else params[p.name] = control.value;
    });
    return params;
  }

  function openForm(option) {
    const a = analyses[option.analysis];
    const form = h("form", {
      className: "step-form",
      onsubmit: (event) => {
        event.preventDefault();
        const inputs = {};
        Object.keys(option.sources).forEach((name) => (inputs[name] = form.querySelector(`[name="input-${name}"]`).value));
        let n = state.steps.length + 1;
        while (state.steps.some((s) => s.id === `step${n}`)) n += 1;
        state.steps.push({ id: `step${n}`, analysis: a.id, params: readParameters(form, a), inputs });
        showMessage();
        refresh();
      },
    },
      h("h3", {}, `${a.function} in ${a.package}`),
      h("p", {}, a.description),
      h("fieldset", {}, h("legend", {}, "Inputs"),
        Object.entries(option.sources).map(([name, sources]) => {
          const kind = a.inputs.find((i) => i.name === name).kind;
          return h("div", { className: "field" },
            h("label", { for: `input-${name}` }, name, " ", kindChip(kind)),
            h("select", { id: `input-${name}`, name: `input-${name}` }, sources.map((s) => h("option", { value: s }, sourceLabel(s)))));
        })),
      a.parameters.length ? h("fieldset", {}, h("legend", {}, "Parameters"), a.parameters.map(parameterField)) : null,
      h("p", { className: "small" }, "Gives ", kindChip(a.output.kind), " ", config.kinds[a.output.kind].description),
      h("div", { className: "actions" },
        h("button", { type: "submit", className: "primary" }, "Add step"),
        h("button", { type: "button", className: "secondary", onclick: () => renderOptions() }, "Cancel")));
    el("options").hidden = true;
    const holder = el("step-form");
    holder.replaceChildren(form);
    holder.hidden = false;
    form.querySelector("select, input, button").focus();
  }

  // --- check and run -------------------------------------------------------------------
  el("check").addEventListener("click", async () => {
    const { payload } = await api("/api/pipelines/check", { spec: { steps: specSteps() }, data: state.data });
    if (payload.ok) showMessage("ok", `Ready to run: ${state.steps.length} step${state.steps.length > 1 ? "s" : ""}.`, payload.warnings);
    else showMessage("problem", "The pipeline cannot run yet:", payload.problems || [payload.error]);
  });

  el("run").addEventListener("click", async () => {
    const button = el("run");
    button.disabled = true;
    button.textContent = "Running…";
    showMessage("ok", "Running the pipeline. This can take a few seconds per step, more with many items.");
    const started = Date.now();
    const clock = setInterval(() => {
      button.textContent = `Running… ${Math.round((Date.now() - started) / 1000)} s`;
    }, 1000);
    const { ok, payload } = await api("/api/runs", { spec: { steps: specSteps() }, data: state.data, background: true });
    clearInterval(clock);
    if (ok) {
      window.location.href = `/runs/${payload.id}`;
      return;
    }
    button.disabled = false;
    button.textContent = "Run pipeline";
    showMessage("problem", "The pipeline cannot run:", payload.problems || [payload.error || "Unknown error"]);
  });

  // A dataset chosen elsewhere (e.g. a structure taken from the knowledge graph) starts selected.
  if (config.preselect && datasetsById[config.preselect]) {
    const chosen = datasetsById[config.preselect];
    state.data[config.data_input_names[chosen.kind]] = chosen.id;
  }

  // --- saved pipelines ------------------------------------------------------------------
  // A saved pipeline brings its steps; its data inputs get the latest dataset of the right kind,
  // which the user can change before running.
  if (config.saved) {
    state.steps = config.saved.spec.steps.map((s) => ({ ...s, params: s.params || {} }));
    config.saved.data_inputs.forEach((name) => {
      const kind = kindOfDataInput[name];
      const latest = config.datasets.find((d) => d.kind === kind);
      if (latest && !state.data[name]) state.data[name] = latest.id;
    });
  }

  el("save-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!state.steps.length) {
      showMessage("problem", "Add at least one step before saving.");
      return;
    }
    const name = el("save-name").value.trim();
    const { ok, payload } = await api("/api/pipelines/saved", { name, spec: { steps: specSteps() } });
    if (ok) {
      showMessage("ok", `Saved as “${payload.name}”. It is in Saved pipelines, ready to run on other data.`);
      window.history.replaceState(null, "", `?saved=${payload.id}`);
    } else {
      showMessage("problem", "The pipeline could not be saved:", payload.problems || [payload.error || "Unknown error"]);
    }
  });

  function refresh() {
    renderData();
    renderSteps();
    renderOptions();
  }
  refresh();
})();
