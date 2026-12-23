// The compiler supplies the states. This file only projects the fictional fixtures.
const icons = {
  external: "M5 19 19 5 M6 5h13v13",
  map: "M4 4h6v6H4z M14 14h6v6h-6z M7 10v7h7 M10 7h7v7",
  file: "M5 3h9l5 5v13H5z M14 3v6h5 M9 13h6 M9 17h4",
  decision: "M12 2 22 12 12 22 2 12Z M8 12l3 3 5-6",
  duty: "M9 5H5v16h14V5h-4 M9 3h6v4H9z M9 14l2 2 4-5",
  layers: "m2 7 10-5 10 5-10 5z M2 12l10 5 10-5 M2 17l10 5 10-5",
  time: "M3 12a9 9 0 1 0 9-9 9 9 0 0 0-8 5 M3 3v6h6 M12 7v5l3 2",
  down: "m6 9 6 6 6-6",
  left: "m15 6-6 6 6 6",
  right: "m9 6 6 6-6 6",
  play: "M7 4v16l12-8z",
  pause: "M8 5v14M16 5v14",
  check: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M8 12l3 3 5-6",
  wait: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M12 7v5l3 2",
  alert: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M12 7v6 M12 16v.2",
  person: "M5 21v-2q0-5 7-5t7 5v2 M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0",
  code: "m7 7-5 5 5 5 M17 7l5 5-5 5 M14 4l-4 16",
};
const icon = (name, size = 18, cls = "") =>
  `<svg class="${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[name]}"/></svg>`;
const $ = (s) => document.querySelector(s);
const html = (v) =>
  String(v)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const label = (id) =>
  ({
    ci: "CI pipeline",
    RelyOnAgreement: "Use agreement",
    AcceptEstimate: "Accept estimate",
    CheckDelivery: "Check delivery",
    MatchOrder: "Invoice matches order",
  })[id] ||
  id
    .split("@")[0]
    .replace(/([a-z])([A-Z])/g, "$1 $2")
    .replaceAll("-", " ")
    .toLowerCase()
    .replace(/^./, (c) => c.toUpperCase());
const statusClass = (s) =>
  ["CURRENT", "FULFILLED", "PASS", "EXCEPTED"].includes(s)
    ? "good"
    : ["WAITING", "OPEN", "PENDING", "DEPARTURE"].includes(s)
      ? "pending"
      : ["FAIL", "BLOCKED", "OVERDUE", "LATE"].includes(s)
        ? "bad"
        : s === "REVIEW"
          ? "active"
          : "";
const tag = (s) => `<span class="tag ${statusClass(s)}">${label(s)}</span>`;
const tile = (type) =>
  `<span class="tile">${icon(type === "source" ? "file" : type, 19)}</span>`;
const repo =
  "https://github.com/rororowyourboat/institutional_compiler/blob/feature/visual-explorer/";
const catalog = {
  delivery: "Why does payment need a new receipt after the order changes?",
  teams: "What happens to a release approval when its owner changes teams?",
  agreement: "Is the signed document the effective version of the agreement?",
  lifecycle: "Can a rollout remain approved while verification is overdue?",
  procurement: "How long does an emergency exception last?",
  staffing: "Can one team staff two plans that each look feasible?",
  corroboration:
    "Do matching estimates actually come from independent sources?",
};
const guide = [
  [
    "Evidence",
    "What do we know?",
    "Look for missing documents, stale observations and reports that share a source.",
    "corroboration",
  ],
  [
    "Authority",
    "Who can decide?",
    "A team can inherit a rule. A person needs explicit membership and a grant to vote for that team.",
    "teams",
  ],
  [
    "Rules",
    "What must hold?",
    "A guard can block a decision. A narrow exception needs separate authority. Advice can remain unmet.",
    "procurement",
  ],
  [
    "Operations",
    "Can we deliver?",
    "A shared limit can block two plans even when each plan fits on its own.",
    "staffing",
  ],
  [
    "Time",
    "What remains due?",
    "An approval can expire while the duty it created stays open. Late completion stays visible.",
    "lifecycle",
  ],
  [
    "Memory",
    "What changed?",
    "Each receipt belongs to a specific order revision. Follow the amendment to see why the old receipt stays in history.",
    "delivery",
  ],
];
const titles = { source: "Evidence", decision: "Decision", duty: "Obligation" };
const mobile = matchMedia("(max-width:710px)");
let key = "delivery",
  step = 1,
  selected = "PayInvoice",
  timer = null,
  nodes,
  edges;
const scenario = () => examples[key],
  frame = () => scenario().frames[step];
function stop() {
  clearInterval(timer);
  timer = null;
}
function openScenario(k) {
  stop();
  key = k;
  step = k === "delivery" ? 1 : 0;
  selected = scenario().focus;
  if (location.hash !== "#explorer") location.hash = "explorer";
  else render();
}
function render() {
  const page = location.hash.slice(1) || "explorer";
  document
    .querySelectorAll("nav a")
    .forEach((a) =>
      a.hash === "#" + page
        ? a.setAttribute("aria-current", "page")
        : a.removeAttribute("aria-current"),
    );
  if (page === "builder") return builder.mount();
  if (page === "sandbox") return sandbox.mount();
  const overview = page === "guide" || page === "scenarios";
  const title =
    page === "guide"
      ? "Field guide"
      : overview
        ? "Scenarios"
        : "Decision explorer";
  document.title = title + " · Institutional Compiler";
  const intro =
    page === "guide"
      ? "Six questions to ask about any institutional decision."
      : overview
        ? "Choose a fictional case to inspect its rules and history."
        : "Trace how evidence, rules and approvals shape a decision.";
  $("#main").innerHTML =
    `<div class="heading"><div><h1>${title}</h1><p>${intro}</p></div>
 ${
   overview
     ? ""
     : `<label class="picker">${icon("layers", 20)}<select aria-label="Scenario">${Object.keys(
         catalog,
       )
         .map(
           (k) =>
             `<option value="${k}" ${key === k ? "selected" : ""}>${examples[k].title}</option>`,
         )
         .join("")}</select>${icon("down")}</label>`
 }</div>`;
  if (overview) {
    const items =
      page === "guide"
        ? guide
        : Object.keys(catalog).map((k, i) => [
            "Scenario 0" + (i + 1),
            examples[k].title,
            catalog[k],
            k,
          ]);
    $("#main").innerHTML +=
      `<div class="cards">${items.map(([type, name, text, k]) => `<button class="panel card decision" data-case="${k}" style="text-align:left"><span class="type">${type}</span><h2>${name}</h2><p>${text}</p><span class="link">Explore ${examples[k].title.toLowerCase()} ${icon("right", 14)}</span></button>`).join("")}</div>`;
    document
      .querySelectorAll("[data-case]")
      .forEach((b) => (b.onclick = () => openScenario(b.dataset.case)));
    return;
  }
  $("#main").innerHTML +=
    `<div class="layout"><div class="panel"><div class="toolbar"><h2 class="sectiontitle">${icon("map", 20)}Decision map</h2><div class="legend">${Object.entries(
      titles,
    )
      .map(([t, n]) => `<span><i class="${t}"></i>${n}</span>`)
      .join("")}</div></div>
 <div class="canvas" aria-label="Select a node to inspect it"></div><div class="timeline"></div></div>
 <aside class="panel" aria-live="polite"></aside></div>
 <div class="foot row"><span><a href="#sandbox">Edit a live purchasing model ${icon("right",14)}</a></span><a href="${repo}examples/${key}/history.json" target="_blank" rel="noopener">View event history ${icon("external", 14)}</a></div>`;
  $("select").onchange = (e) => openScenario(e.target.value);
  update();
}
function buildMap() {
  const { decisions, duties } = frame();
  nodes = {};
  edges = [];
  for (const [id, d] of Object.entries(decisions)) {
    for (const [field, fact] of Object.entries({
      ...d.evidence,
      ...d.advisory_evidence,
    })) {
      const s = fact.source;
      nodes[s] ??= {
        type: "source",
        fields: {},
        version: fact.version,
        origins: fact.origins,
        observed: fact.observed_on,
      };
      nodes[s].fields[field] = fact.value;
      if (!edges.some(([a, b]) => a === s && b === id)) edges.push([s, id]);
    }
    nodes[id] = { ...d, type: "decision" };
    for (const parent of d.requires) edges.push([parent, id]);
  }
  for (const [id, d] of Object.entries(duties)) {
    const historical = d.basis !== decisions[d.decision].basis;
    nodes[id] = { ...d, type: "duty", historical };
    if (!historical) edges.push([d.decision, id]);
    for (const [name, row] of Object.entries(decisions)) {
      if (
        row.waiting_for_obligations.includes(id) ||
        Object.values(row.completions).some((r) => r.instance === id)
      )
        edges.push([id, name]);
    }
  }
  if (!nodes[selected]) selected = scenario().focus;
}
function position() {
  const ids = Object.keys(nodes);
  const groups = ["source", "decision", "duty"]
    .map((t) => ids.filter((id) => nodes[id].type === t))
    .filter((a) => a.length);
  if (key === "delivery" && groups[2].length > 1) groups[2].reverse();
  if (key === "delivery")
    groups.splice(
      0,
      2,
      ["purchase-order", "invoice"],
      ["PlaceOrder", "PayInvoice"],
    );
  const coords = {};
  groups.forEach((g, i) =>
    g.forEach((id, j) => {
      let x = groups.length === 3 ? [18, 50, 82][i] : [28, 72][i];
      let y =
        g.length === 1 ? 50 : g.length === 2 ? [27, 73][j] : [17, 50, 83][j];
      if (key === "delivery" && g.length === 1) y = 27;
      if (mobile.matches) {
        x = g.length === 1 ? 50 : [26, 74][j];
        y = groups.length === 3 ? [17, 50, 83][i] : [27, 73][i];
        if (g.length === 3) {
          x = [26, 74, 50][j];
          y = j === 2 ? 46 : 15;
        }
        if (key === "teams" && i === 1) y = 82;
        if (key === "delivery") {
          x = [26, 74][j];
          y = [17, 50, 83][i];
        }
      }
      coords[id] = [x, y];
    }),
  );
  return coords;
}
function draw() {
  const coords = position();
  $(".canvas").innerHTML =
    `<svg class="wires" aria-hidden="true"></svg>` +
    Object.entries(nodes)
      .map(([id, n]) => {
        const [x, y] = coords[id];

        return `<button class="node ${n.type}" data-id="${id}" aria-pressed="${id === selected}" style="left:${x}%;top:${y}%"><span class="row">${tile(n.type)}${label(id)}${n.historical ? " (prior)" : ""}</span>${n.status ? tag(n.status) : `<span class="meta">Version ${html(n.version)}</span>`}</button>`;
      })
      .join("");
  document
    .querySelectorAll(".node")
    .forEach((b) => (b.onclick = () => choose(b.dataset.id)));
  wires();
}
function wires() {
  if (!$(".canvas")) return;
  const area = $(".canvas").getBoundingClientRect();
  const point = (id) => {
    const r = $(`[data-id="${id}"]`).getBoundingClientRect();
    return {
      x: r.left - area.left + r.width / 2,
      y: r.top - area.top + r.height / 2,
      w: r.width / 2,
      h: r.height / 2,
    };
  };
  $(".wires").innerHTML = edges
    .map(([a, b], i) => {
      const p = point(a),
        q = point(b),
        hot = a === selected || b === selected;
      const color = hot ? "#5980dd" : "#a0aec6";
      const dx = Math.sign(q.x - p.x),
        dy = Math.sign(q.y - p.y);
      const vertical =
        Math.abs(q.x - p.x) < 2 || (mobile.matches && Math.abs(q.y - p.y) > 2);
      let x = p.x,
        y = p.y,
        u = q.x,
        v = q.y,
        path;
      if (vertical) {
        y += dy * p.h;
        v -= dy * (q.h + 4);
        path = `M${x} ${y} V${(y + v) / 2} H${u} V${v}`;
      } else {
        x += dx * p.w;
        u -= dx * (q.w + 4);
        path = `M${x} ${y} H${(x + u) / 2} V${v} H${u}`;
      }
      if (
        key === "delivery" &&
        a.startsWith("CheckDelivery") &&
        b === "PayInvoice" &&
        Math.abs(q.y - p.y) > 2 &&
        Math.abs(q.x - p.x) > 2
      ) {
        x = p.x;
        y = p.y;
        u = q.x;
        v = q.y;
        if (mobile.matches) {
          x += dx * p.w;
          v -= dy * (q.h + 4);
          path = `M${x} ${y} H${u} V${v}`;
        } else {
          y += dy * p.h;
          u -= dx * (q.w + 4);
          path = `M${x} ${y} V${v} H${u}`;
        }
      }
      return `<defs><marker id="end${i}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path fill="${color}" d="M0 0L10 5L0 10Z"/></marker></defs><path d="${path}" fill="none" stroke="${color}" stroke-width="1.7" stroke-linejoin="round" ${nodes[a].type === "duty" && nodes[a].status === "OPEN" ? 'stroke-dasharray="5 4"' : ""} marker-end="url(#end${i})"/><circle cx="${x}" cy="${y}" r="3" fill="white" stroke="${color}" stroke-width="1.6"/>`;
    })
    .join("");
}
function choose(id) {
  selected = id;
  document
    .querySelectorAll(".node")
    .forEach((b) => b.setAttribute("aria-pressed", b.dataset.id === id));
  wires();
  inspect();
  if (innerWidth <= 990) $("aside").scrollIntoView({ block: "nearest" });
}
const section = (title, content) =>
  content
    ? `<section class="detail"><h3>${title}</h3>${content}</section>`
    : "";
const entry = (symbol, text, small = "", cls = "", id = "") => {
  const el = id ? "button" : "div";
  return `<${el} class="entry" ${id ? `data-target="${id}"` : ""}>${icon(symbol, 17, cls)}<span>${html(text)}</span><small>${html(small)}</small>${id ? icon("right", 14) : ""}</${el}>`;
};
const related = (id) =>
  entry(
    nodes[id].type === "source" ? "file" : nodes[id].type,
    label(id),
    nodes[id].status ? label(nodes[id].status) : "",
    "",
    id,
  );
function checkRow(c) {
  const ok = ["PASS", "EXCEPTED"].includes(c.outcome);
  return (
    entry(
      ok ? "check" : "alert",
      label(c.rule.split("::").at(-1)),
      label(c.outcome),
      statusClass(c.outcome),
    ) + (c.note ? `<p>${html(c.note)}</p>` : "")
  );
}
function inspect() {
  const n = nodes[selected],
    a = n.recorded_approval;
  let content = "",
    message = "",
    heading = "What happens next?";
  if (n.type === "decision") {
    content += section(
      "Responsible role",
      entry("person", n.role, n.team || ""),
    );
    const requirements =
      n.requires.map(related).join("") +
      n.checks.map(checkRow).join("") +
      [
        ...n.waiting_for_obligations,
        ...Object.values(n.completions).map((r) => r.instance),
      ]
        .filter((id) => nodes[id])
        .map(related)
        .join("");
    content += section("Requirements", requirements);
    if (n.note) content += `<p class="note">${html(n.note)}</p>`;
    if (n.waiting_for_obligations.length)
      message =
        "The warehouse must confirm full delivery before finance can approve payment.";
    else if (n.status === "WAITING")
      message =
        "Resolve " +
        n.waiting.map(label).join(", ") +
        " before this decision can proceed.";
    else if (n.status === "UNKNOWN")
      message = n.checks
        .filter((c) => c.outcome === "UNKNOWN")
        .map((c) => c.diagnostic)
        .join(". ");
    else if (n.status === "REVIEW")
      message = n.role + " must review the current evidence. " + n.reason;
    else if (n.status === "BLOCKED")
      message =
        n.reason +
        " Resolve the failed requirements before requesting approval.";
    else {
      heading = "Decision basis";
      message = n.reason;
    }
    if (n.conventions.length)
      content += section(
        "Conventions · advisory",
        n.conventions.map(checkRow).join(""),
      );
    if (a)
      content += section(
        "Approval history",
        a.votes
          .map(
            (v) =>
              entry("person", v.actor, v.at) +
              `<p>${html(v.rationale)}</p>` +
              Object.values(v.departures || {})
                .map((s) => `<p>${html(s)}</p>`)
                .join(""),
          )
          .join("") +
          a.excluded.map((v) => entry("alert", v.actor, v.reason)).join(""),
      );
  } else if (n.type === "duty") {
    content =
      section(
        "Responsibility",
        entry("person", n.responsible, n.assignment?.actor) +
          entry("time", "Due", n.due),
      ) +
      section(
        "Triggered by",
        n.historical
          ? entry("time", "Prior order", n.opened)
          : related(n.decision),
      ) +
      section(
        "Completion attempts",
        n.attempts
          .map(
            (t) =>
              entry("time", t.actor, t.at) + t.checks.map(checkRow).join(""),
          )
          .join(""),
      );
  } else {
    content =
      section(
        "Provenance",
        (n.observed ? entry("time", "Observed", n.observed) : "") +
          (n.origins ? entry("layers", "Origins", n.origins.join(", ")) : ""),
      ) +
      section(
        "Recorded values",
        Object.entries(n.fields)
          .map(([k, v]) => entry("file", label(k), v))
          .join(""),
      ) +
      section(
        "Used by",
        edges
          .filter(([a]) => a === selected)
          .map(([, b]) => related(b))
          .join(""),
      );
  }
  const file = key === "teams" ? "institution.toml" : "policy.sysml";
  $("aside").innerHTML =
    `<div class="type ${n.type}">${tile(n.type)}${titles[n.type]}</div>
 <div class="row title"><h2>${label(selected)}</h2>${n.status ? tag(n.status) : ""}</div>
 <p>${html(n.purpose || n.task || "Version " + n.version)}</p>${content}
 ${message ? `<div class="callout"><h3>${heading}</h3><p>${html(message)}</p></div>` : ""}
 <a class="link" href="${repo}examples/${key}/${file}" target="_blank" rel="noopener">${icon("code")}View ${key === "teams" ? "project" : "SysML model"} ${icon("external", 14)}</a>`;
  document.querySelectorAll("[data-target]").forEach(
    (b) =>
      (b.onclick = () => {
        choose(b.dataset.target);
        $(`[data-id="${selected}"]`).focus({ preventScroll: true });
      }),
  );
}
function timeline() {
  const frames = scenario().frames;
  const control = (action, name, disabled = false) =>
    `<button class="control ${action}" aria-label="${name}" title="${name}" ${disabled ? "disabled" : ""}>${icon(action, 16)}</button>`;
  $(".timeline").innerHTML =
    `<div class="stephead"><h2 class="sectiontitle">${icon("time", 19)}Timeline</h2>
 <div class="controls"><small>${step + 1} / ${frames.length}</small>${control("left", "Previous date", step === 0)}${control(timer ? "pause" : "play", timer ? "Pause" : "Play timeline")}${control("right", "Next date", step === frames.length - 1)}</div></div>
 <div class="track">${frames.map((f, i) => `<button class="step ${step === i ? "chosen" : step > i ? "done" : ""}" aria-pressed="${step === i}" aria-label="${f.date} · ${f.caption}"><i></i><b>${new Date(f.date).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" })}</b><span>${f.caption}</span></button>`).join("")}</div>`;
  const move = (i) => {
    stop();
    step = i;
    update();
    $(".chosen").focus({ preventScroll: true });
  };
  document
    .querySelectorAll(".step")
    .forEach((b, i) => (b.onclick = () => move(i)));
  $(".left").onclick = () => move(step - 1);
  $(".right").onclick = () => move(step + 1);
  $(".play, .pause").onclick = () => {
    if (timer) stop();
    else {
      if (step === frames.length - 1) step = 0;
      timer = setInterval(() => {
        step++;
        if (step === frames.length - 1) stop();
        update();
      }, 2300);
    }
    update();
    $(".play, .pause").focus({ preventScroll: true });
  };
}
function update() {
  buildMap();
  draw();
  timeline();
  inspect();
}
window.addEventListener("hashchange", () => {
  stop();
  render();
  window.scrollTo(0, 0);
});
window.addEventListener("resize", () => {
  if ($(".canvas")) draw();
});
render();
