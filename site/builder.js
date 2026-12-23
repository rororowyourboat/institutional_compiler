// Only the compiler supplies decision and check outcomes. Layout is local.
const builder = (() => {
  const storageKey = "ic.builder.v1";
  const schema = {
    team: { name: "Team", icon: "layers", parent: "" },
    role: { name: "Role", icon: "person", team: "", staffed: true },
    evidence: { name: "Evidence", icon: "file", value: 1 },
    rule: {
      name: "Rule",
      icon: "check",
      input: "",
      target: "",
      op: ">=",
      threshold: 1,
      effect: "Guard",
    },
    decision: {
      name: "Decision",
      icon: "decision",
      owner: "",
      requires: [],
      approve: true,
    },
  };
  const empty = () => ({ name: "Untitled institution", nodes: [] });
  const sample = () => ({
    name: "Expansion planning",
    nodes: [
      { id: "n1", type: "team", name: "Operations", parent: "" },
      { id: "n2", type: "role", name: "Director", team: "n1", staffed: true },
      { id: "n3", type: "evidence", name: "Demand growth (%)", value: 12 },
      {
        id: "n4",
        type: "rule",
        name: "Growth floor",
        input: "n3",
        target: "n5",
        op: ">=",
        threshold: 15,
        effect: "Guard",
      },
      {
        id: "n5",
        type: "decision",
        name: "Expand capacity",
        owner: "n2",
        approve: true,
        requires: [],
      },
      { id: "n6", type: "evidence", name: "Funded seats", value: 4 },
      {
        id: "n7",
        type: "rule",
        name: "Staffing budget",
        input: "n6",
        target: "n8",
        op: ">=",
        threshold: 3,
        effect: "Guard",
      },
      {
        id: "n8",
        type: "decision",
        name: "Open hiring",
        owner: "n2",
        approve: true,
        requires: ["n5"],
      },
    ],
  });
  let doc = empty(),
    serial = 0,
    chosen = "",
    connecting = "",
    result = null,
    baseline = null,
    changes = [],
    undo = [],
    redo = [],
    timer,
    requestId = 0,
    loaded = false,
    zoom = 1,
    filter = "all",
    saved = true;
  const byId = (id) => doc.nodes.find((n) => n.id === id);
  const ofType = (t) => doc.nodes.filter((n) => n.type === t);
  const title = (id) => byId(id)?.name || "Unnamed";
  const validId = (v) => typeof v === "string" && /^n[0-9]{1,9}$/.test(v);
  const copy = (obj) => JSON.parse(JSON.stringify(obj));
  function read(text) {
    const raw = JSON.parse(text);
    if (
      !raw ||
      typeof raw.name !== "string" ||
      raw.name.length > 60 ||
      !Array.isArray(raw.nodes) ||
      raw.nodes.length > 80
    )
      throw Error("Expected an institution with up to 80 nodes.");
    const ids = new Set();
    const nodes = raw.nodes.map((n) => {
      if (
        !n ||
        !validId(n.id) ||
        ids.has(n.id) ||
        !Object.hasOwn(schema, n.type) ||
        typeof n.name !== "string" ||
        n.name.length > 60
      )
        throw Error("Invalid node type, ID or name.");
      ids.add(n.id);
      const item = { id: n.id, type: n.type, name: n.name };
      for (const [k, v] of Object.entries(schema[n.type])) {
        if (k === "name" || k === "icon") continue;
        const x = n[k];
        if (
          k === "requires"
            ? !Array.isArray(x) || x.length > 80 || !x.every(validId)
            : typeof v === "number"
              ? x !== null && !Number.isSafeInteger(x)
              : typeof v === "boolean"
                ? typeof x !== "boolean"
                : k === "op"
                  ? ![">=", "<=", "==", "!=", ">", "<"].includes(x)
                  : k === "effect"
                    ? !["Guard", "Prohibition", "Convention"].includes(x)
                    : x !== "" && !validId(x)
        )
          throw Error("Invalid " + k + " in " + n.name);
        item[k] = x;
      }
      for (const k of ["x", "y"])
        if (Number.isFinite(n[k]))
          item[k] = Math.min(22000, Math.max(12, n[k]));
      return item;
    });
    return { name: raw.name, nodes };
  }
  function save() {
    try {
      localStorage.setItem(storageKey, JSON.stringify(doc));
      saved = true;
    } catch {
      saved = false;
    }
    $("#save-note").textContent = saved
      ? "Saved in this browser"
      : "Local save unavailable · export your draft";
    $("#undo").disabled = !undo.length;
    $("#redo").disabled = !redo.length;
  }
  function remember() {
    undo.push(copy(doc));
    if (undo.length > 50) undo.shift();
    redo = [];
  }
  function replace(next, reset = true) {
    doc = next;
    chosen = doc.nodes[0]?.id || "";
    connecting = "";
    filter = "all";
    zoom = 1;
    if (reset) baseline = null;
    serial = Math.max(serial, 0, ...doc.nodes.map((n) => +n.id.slice(1)));
    $("#org-name").value = doc.name;
    refresh();
  }
  function history(back) {
    const from = back ? undo : redo,
      to = back ? redo : undo;
    if (!from.length) return;
    to.push(copy(doc));
    replace(from.pop(), false);
  }
  function edges() {
    const lines = [];
    for (const n of doc.nodes) {
      for (const k of ["team", "parent", "input", "owner"])
        if (n[k]) lines.push([n[k], n.id]);
      if (n.target) lines.push([n.id, n.target]);
      for (const id of n.requires || []) lines.push([id, n.id]);
    }
    return lines.filter(([a, b]) => byId(a) && byId(b));
  }
  function add(type) {
    if (doc.nodes.length >= 80)
      return alert("This version supports 80 nodes per institution.");
    remember();
    const prior = byId(chosen),
      { icon, name, ...fields } = schema[type];
    do {
      serial = (serial % 999999999) + 1;
    } while (byId("n" + serial));
    const n = {
      ...copy(fields),
      type,
      id: "n" + serial,
      name: name + " " + (ofType(type).length + 1),
    };
    while (doc.nodes.some((x) => x.type === type && x.name === n.name))
      n.name += " copy";
    const preferred = (t) =>
      (prior?.type === t ? prior : ofType(t).at(-1))?.id || "";
    if (type === "role") n.team = preferred("team");
    if (type === "decision") n.owner = preferred("role");
    if (type === "rule") {
      n.input = preferred("evidence");
      n.target =
        prior?.type === "team"
          ? prior.id
          : preferred("decision") || preferred("team");
    }
    doc.nodes.push(n);
    chosen = n.id;
    connecting = "";
    filter = "all";
    refresh();
    reveal();
    $('#properties [name="name"]').select();
  }
  function remove() {
    const n = byId(chosen);
    if (!n) return;
    remember();
    doc.nodes = doc.nodes.filter((x) => x !== n);
    for (const x of doc.nodes) {
      for (const k of ["parent", "team", "owner", "input", "target"])
        if (x[k] === n.id) x[k] = "";
      if (x.requires) x.requires = x.requires.filter((id) => id !== n.id);
    }
    chosen = "";
    connecting = "";
    refresh();
  }
  function connect(a, b) {
    if (a === b) {
      connecting = "";
      draw();
      return;
    }
    const src = byId(a),
      dest = byId(b),
      pair = src.type + "-" + dest.type;
    const field = {
      "team-team": "parent",
      "team-role": "team",
      "role-decision": "owner",
      "evidence-rule": "input",
    }[pair];
    if (
      !(
        field ||
        pair === "decision-decision" ||
        pair === "rule-team" ||
        pair === "rule-decision"
      )
    ) {
      $("#link-help").textContent =
        "These types cannot be linked. Choose a compatible target or cancel.";
      return;
    }
    remember();
    if (field) dest[field] = a;
    else if (pair === "decision-decision") {
      if (!dest.requires.includes(a)) dest.requires.push(a);
    } else src.target = b;
    connecting = "";
    chosen = b;
    refresh();
  }
  function select(id) {
    if (connecting) return connect(connecting, id);
    chosen = id;
    draw();
    inspector();
    if (innerWidth <= 900)
      $("#properties").scrollIntoView({ block: "nearest" });
  }
  function reveal() {
    const node = $("#world [data-id='" + chosen + "']");
    if (node) node.scrollIntoView({ block: "nearest", inline: "nearest" });
  }
  function layout(nodes, links) {
    const memo = new Map();
    function depth(id, path) {
      if (path.has(id)) return 0;
      if (memo.has(id)) return memo.get(id);
      const value = Math.max(
        0,
        ...links
          .filter((e) => e[1] === id)
          .map(([from]) => 1 + depth(from, new Set([...path, id]))),
      );
      memo.set(id, value);
      return value;
    }
    const rows = {},
      pos = {};
    for (const n of nodes) {
      const col = depth(n.id, new Set());
      const row = rows[col] || 0;
      rows[col] = row + 1;
      pos[n.id] =
        filter === "all" && n.x != null && n.y != null
          ? [n.x, n.y]
          : [26 + col * 218, 32 + row * 126];
    }
    return pos;
  }
  const badges = {
    team: "Team",
    role: "Role",
    evidence: "Evidence",
    rule: "Rule",
    decision: "Decision",
  };
  function caption(n) {
    if (n.type === "team")
      return n.parent ? "Under " + title(n.parent) : "Root team";
    if (n.type === "role") return n.staffed ? title(n.team) : "Vacant";
    if (n.type === "evidence")
      return n.value == null ? "Missing" : String(n.value);
    if (n.type === "rule")
      return n.effect + " · " + n.op + " " + (n.threshold ?? "?");
    return n.owner ? title(n.owner) : "No owner";
  }
  function draw() {
    if (!$("#world")) return;
    const nodes = filter === "all" ? doc.nodes : ofType("decision");
    const ids = new Set(nodes.map((n) => n.id));
    const links = edges().filter(([a, b]) => ids.has(a) && ids.has(b));
    const pos = layout(nodes, links);
    const world = $("#world"),
      area = $("#board");
    $("#filter").textContent =
      filter === "all" ? "Decisions only" : "All nodes";
    $("#scale").textContent = Math.round(zoom * 100) + "%";
    $("#link").disabled = !chosen;
    $("#link").textContent = connecting ? "Cancel link" : "Connect";
    const tips = {
      team: "child team or role",
      role: "decision to own",
      decision: "dependent decision",
      evidence: "rule that uses this input",
      rule: "team or decision to govern",
    };
    $("#link-help").textContent = connecting
      ? "From " +
        title(connecting) +
        " · Select a " +
        tips[byId(connecting).type] +
        "."
      : "Drag to arrange · Select a node to edit or connect";
    world.style.width =
      Math.max(
        area.clientWidth / zoom,
        ...Object.values(pos).map(([x]) => x + 202),
      ) + "px";
    world.style.height =
      Math.max(
        area.clientHeight / zoom,
        ...Object.values(pos).map(([, y]) => y + 126),
      ) + "px";
    world.style.transform = "scale(" + zoom + ")";
    $("#surface").style.width = parseFloat(world.style.width) * zoom + "px";
    $("#surface").style.height = parseFloat(world.style.height) * zoom + "px";
    const status = (id) => result?.decisions?.[id]?.status;
    world.innerHTML =
      '<svg id="connections" aria-hidden="true"></svg>' +
      nodes
        .map((n) => {
          const [x, y] = pos[n.id],
            state = status(n.id),
            issue = result?.issues?.find((i) => i.id === n.id);
          const old = baseline?.states[n.id];
          const sub = state
            ? (old && old !== state ? label(old) + " → " : "") + label(state)
            : caption(n);
          return `<button class="block b-${n.type} ${n.id === chosen ? "picked" : ""} ${issue ? "flagged" : ""}" data-id="${n.id}" style="left:${x}px;top:${y}px" title="${html(n.name + " · " + sub)}"><span class="b-type">${icon(schema[n.type].icon, 14)}${badges[n.type]}${issue ? icon("alert", 15) : ""}</span><strong>${html(n.name || "Unnamed")}</strong><span class="sub ${statusClass(state)}">${html(sub)}</span></button>`;
        })
        .join("");
    function wires() {
      $("#connections").innerHTML =
        '<defs><marker id="head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path fill="#738ab0" d="M0 0L10 5 0 10Z"/></marker></defs>' +
        links
          .map(([a, b]) => {
            const [x, y] = pos[a],
              [u, v] = pos[b],
              forward = x + 176 < u;
            // Bypass intermediate columns through a gutter beside the target row.
            const d =
              u - x > 300 && y > v + 94
                ? `M${x + 176} ${y + 47} h21 q6 0 6 -6 V${v + 118} q0 -8 8 -8 H${u + 80} q8 0 8 -8 V${v + 96}`
                : u - x > 300
                  ? `M${x + 176} ${y + 39} h10 q6 0 6 -6 V${v - 8} q0 -8 8 -8 H${u + 80} q8 0 8 8 V${v - 2}`
                  : forward
                    ? `M${x + 176} ${y + 47} C${(x + 176 + u) / 2} ${y + 47},${(x + 176 + u) / 2} ${v + 47},${u - 3} ${v + 47}`
                    : `M${x + 88} ${y + 94} C${x + 88} ${y + 135},${u + 88} ${v - 42},${u + 88} ${v - 2}`;
            return `<path d="${d}" fill="none" stroke="${a === chosen || b === chosen ? "#3164df" : "#9cacc4"}" stroke-width="2" marker-end="url(#head)"/>`;
          })
          .join("");
    }
    wires();
    if (!nodes.length) {
      world.innerHTML = `<div class="blank"><span>${icon("map", 34)}</span><h2>${doc.nodes.length ? "No decisions yet" : "Build your institution"}</h2><p>Start with a team, give it a role, then add a decision and the rules that govern it.</p><div><button class="primary" id="first">+ ${doc.nodes.length ? "Add decision" : "Create team"}</button> <button id="demo">Use example</button></div></div>`;
      $("#first").onclick = () => add(doc.nodes.length ? "decision" : "team");
      $("#demo").onclick = () => loadExample();
    }
    world.querySelectorAll(".block").forEach((b) => {
      const id = b.dataset.id;
      let dragged = false;
      b.onclick = () => {
        if (!dragged) select(id);
        dragged = false;
      };
      b.onpointerdown = (e) => {
        dragged = false;
        if (filter !== "all" || connecting || e.button !== 0) return;
        const [x, y] = pos[id];
        b.setPointerCapture(e.pointerId);
        b.onpointermove = (m) => {
          const dx = (m.clientX - e.clientX) / zoom,
            dy = (m.clientY - e.clientY) / zoom;
          if (!dragged && Math.hypot(dx, dy) < 5) return;
          if (!dragged) remember();
          dragged = true;
          const n = byId(id);
          n.x = Math.min(22000, Math.max(12, x + dx));
          n.y = Math.min(22000, Math.max(12, y + dy));
          pos[id] = [n.x, n.y];
          b.style.left = n.x + "px";
          b.style.top = n.y + "px";
          wires();
        };
        b.onlostpointercapture = () => {
          b.onpointermove = null;
          if (dragged) {
            save();
            draw();
          }
        };
      };
    });
  }
  function inspector() {
    const n = byId(chosen);
    const pane = $("#properties");
    if (!n) {
      pane.innerHTML = `<h2>Inspector</h2><p>Choose a node on the map to edit it. Use Connect to link two nodes.</p><ol class="guide-list"><li>Team → role → decision</li><li>Evidence → rule → decision</li><li>Rule → team for inherited checks</li><li>Decision → dependent decision</li></ol><p>Each decision needs a role and at least one mandatory check. You can leave evidence blank to explore uncertainty.</p>`;
      return;
    }
    const options = (k, text, values, empty) =>
      `<label>${text}<select name="${k}">${empty ? `<option value="">${empty}</option>` : ""}${values.map(([v, t]) => `<option value="${html(v)}" ${n[k] === v ? "selected" : ""}>${html(t)}</option>`).join("")}</select></label>`;
    const refs = (k, text, types, empty = "Choose…") =>
      options(
        k,
        text,
        doc.nodes
          .filter((x) => types.includes(x.type) && x !== n)
          .map((x) => [
            x.id,
            (types.length > 1 ? badges[x.type] + " · " : "") + x.name,
          ]),
        empty,
      );
    const toggle = (k, text) =>
      `<label class="tick"><input type="checkbox" name="${k}" ${n[k] ? "checked" : ""}>${text}</label>`;
    const number = (k, text) =>
      `<label>${text}<input name="${k}" type="number" min="-1000000" max="1000000" value="${n[k] ?? ""}" placeholder="Missing"></label>`;
    let body = "";
    if (n.type === "team")
      body =
        refs("parent", "Reports to", ["team"], "No parent") +
        "<p>Rules on a parent apply to all its descendant teams.</p>";
    if (n.type === "role")
      body =
        refs("team", "Team", ["team"]) +
        toggle("staffed", "Role has a simulated member");
    if (n.type === "evidence")
      body =
        number("value", "Observed value · whole number") +
        "<p>Clear the value to mark it missing. Use 1 and 0 for yes and no.</p>";
    if (n.type === "rule")
      body =
        refs("target", "Applies to", ["decision", "team"]) +
        refs("input", "Evidence", ["evidence"]) +
        options("effect", "Effect", [
          ["Guard", "Require condition"],
          ["Prohibition", "Forbid condition"],
          ["Convention", "Recommend condition"],
        ]) +
        options(
          "op",
          "Comparison",
          [">=", "<=", "==", "!=", ">", "<"].map((v) => [v, v]),
        ) +
        number("threshold", "Threshold");
    if (n.type === "decision")
      body =
        refs("owner", "Accountable role", ["role"]) +
        toggle("approve", "Simulate approval when eligible") +
        "<h3>Requires approval of</h3>" +
        (ofType("decision")
          .filter((x) => x !== n)
          .map(
            (x) =>
              `<label class="tick"><input type="checkbox" name="requires" value="${x.id}" ${n.requires.includes(x.id) ? "checked" : ""}>${html(x.name)}</label>`,
          )
          .join("") || "<p>Add another decision to create a dependency.</p>");
    pane.innerHTML = `<div class="b-title"><h2>${badges[n.type]}</h2><button id="remove">Delete</button></div><label>Name<input name="name" maxlength="60" value="${html(n.name)}"></label>${body}<div id="node-info"></div>`;
    $("#remove").onclick = remove;
    pane.oninput = (e) => {
      const f = e.target,
        k = f.name;
      if (!k) return;
      remember();
      n[k] =
        k === "requires"
          ? Array.from(
              pane.querySelectorAll("[name=requires]:checked"),
              (x) => x.value,
            )
          : f.type === "checkbox"
            ? f.checked
            : f.type === "number"
              ? f.value === ""
                ? null
                : f.valueAsNumber
              : f.value;
      refresh(false);
    };
    info();
  }
  function info() {
    if (!$("#node-info")) return;
    const n = byId(chosen);
    const row = result?.decisions?.[chosen];
    const seen = new Set([chosen]);
    for (let more = true; more; ) {
      more = false;
      for (const [a, b] of edges())
        if (seen.has(a) && !seen.has(b)) {
          seen.add(b);
          more = true;
        }
    }
    const dependents = ofType("decision").filter(
      (x) => x.id !== chosen && seen.has(x.id),
    );
    const jump = (id) =>
      `<button data-jump="${id}">${html(title(id))}</button>`;
    $("#node-info").innerHTML =
      (row
        ? `<h3>Effective checks</h3>${[...row.checks, ...row.conventions].map((c) => `<div class="checkline">${jump(c.rule.split("::").at(-1))}${tag(c.outcome)}</div>`).join("")}`
        : "") +
      (dependents.length
        ? `<h3>Downstream decisions</h3>${dependents.map((x) => jump(x.id)).join("")}`
        : "") +
      (n?.type === "rule" && n.input
        ? `<h3>Input</h3>${jump(n.input)} · ${html(byId(n.input)?.value ?? "missing")}`
        : "");
  }
  function report() {
    const list = result?.issues || [];
    const errors = list.filter((i) => i.severity === "error").length;
    const rows = result?.decisions;
    const ids = Object.keys(rows || {});
    const changed =
      baseline && rows
        ? ids.filter((id) => baseline.states[id] !== rows[id].status)
        : [];
    const removed =
      baseline && rows
        ? Object.keys(baseline.states).filter((id) => !rows[id])
        : [];
    const summary = !doc.nodes.length
      ? "Ready to build"
      : !result
        ? "Compiling…"
        : errors
          ? errors + " validation error" + (errors === 1 ? "" : "s")
          : ids.filter((id) => rows[id].status === "CURRENT").length +
            " / " +
            ids.length +
            " decisions current";
    $("#b-status").textContent = summary;
    $("#b-status").className =
      "tag " + (errors ? "bad" : list.length ? "pending" : rows ? "good" : "");
    $("#pin-graph").disabled = !rows;
    $("#restore-graph").disabled = !baseline;
    $("#diagnostics").innerHTML =
      `<div class="b-title"><h2>Validation & alerts · ${list.length}</h2><span>${baseline && rows ? changed.length + " changed or new · " + removed.length + " removed" : ""}</span></div>` +
      (baseline && rows
        ? `<div class="diff">${changed.map((id) => `<button data-jump="${id}">${html(title(id))} · ${label(baseline.states[id] || "NEW")} → ${label(rows[id].status)}</button>`).join("")}${removed.map((id) => `<span>Removed · ${html(baseline.doc.nodes.find((x) => x.id === id).name)}</span>`).join("")}</div>`
        : "") +
      (list.length
        ? list
            .map(
              (i) =>
                `<button class="notice" data-jump="${i.id}" ${i.id ? "" : "disabled"}><span class="${["error", "blocker"].includes(i.severity) ? "bad" : "pending"}">${html(i.severity)}</span><span><b>${html(i.id ? title(i.id) : "Institution")}${i.decision && i.decision !== i.id ? " · " + html(title(i.decision)) : ""}</b> ${html(i.message)}</span>${i.id ? icon("right", 15) : ""}</button>`,
            )
            .join("")
        : `<p>${rows ? "No outstanding checks or reviews." : doc.nodes.length ? "Checking the current draft…" : "Model errors and review work will appear here."}</p>`);
    $("#generated").hidden = !rows;
    $("#generated pre").textContent = rows
      ? doc.nodes.map((n) => n.id + " · " + n.name).join("\n") +
        "\n\n" +
        result.source +
        "\n\n" +
        JSON.stringify(result.history, null, 2)
      : "";
    info();
  }
  function refresh(edit = true) {
    const token = ++requestId;
    clearTimeout(timer);
    result = null;
    save();
    draw();
    if (edit) inspector();
    report();
    if (!doc.nodes.length) return;
    timer = setTimeout(async () => {
      try {
        const response = await fetch("/api/build", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(doc.nodes),
        });
        if (!response.headers.get("content-type")?.includes("application/json"))
          throw Error("Run uv run just site for live validation.");
        const data = await response.json();
        if (token !== requestId || !$("#board")) return;
        if (!response.ok) throw Error(data.error);
        result = data;
      } catch (e) {
        if (token !== requestId || !$("#board")) return;
        result = {
          issues: [{ severity: "error", id: "", message: e.message }],
        };
      }
      draw();
      report();
    }, 270);
  }
  function loadExample() {
    if (
      doc.nodes.length &&
      !confirm("Replace this draft with the example? Undo restores this draft.")
    )
      return;
    remember();
    replace(sample());
  }
  function draft() {
    if (!loaded) {
      try {
        const text = localStorage.getItem(storageKey);
        if (text) doc = read(text);
      } catch {
        saved = false;
      }
      loaded = true;
    }
    return copy(doc);
  }
  function mount() {
    document.title = "Institution builder · Institutional Compiler";
    draft();
    $("#main").innerHTML = `<div class="builder">
    <div class="heading"><div><h1>Institution builder</h1><p>Model teams, connect decisions and test how changes travel.</p></div>
    <div class="file-tools"><a href="#sysml/builder">View SysML v2</a><button id="new-doc">New</button><button id="load-demo">Example</button><button id="import-doc">Import</button><input hidden type="file" id="file" accept=".json"><button class="primary" id="export-doc">Export JSON</button></div></div>
    <div class="b-title org"><input aria-label="Institution name" maxlength="60" id="org-name"><span id="save-note"></span><span id="b-status" role="status"></span></div>
    <div class="builder-grid"><div class="panel graph-panel">
    <div class="tools">${Object.entries(schema)
      .map(
        ([k, v]) =>
          `<button class="b-${k}" data-add="${k}">${icon(v.icon, 16)} + ${v.name}</button>`,
      )
      .join("")}<button id="link">Connect</button></div>
    <div id="board"><div id="surface"><div id="world"></div></div></div>
    <div class="graph-footer"><span id="link-help"></span><button id="filter"></button><button id="arrange">Arrange</button><button id="fit">Fit</button><button id="minus" aria-label="Zoom out">−</button><span id="scale"></span><button id="plus" aria-label="Zoom in">+</button></div></div>
    <aside class="panel" id="properties"></aside></div>
    <div class="history-tools"><button id="undo">Undo</button><button id="redo">Redo</button><button id="pin-graph">Set baseline</button><button id="restore-graph">Restore baseline</button></div>
    <div class="panel" id="diagnostics" aria-live="polite"></div>
    <p class="b-help">Simulated votes only · Drafts stay in this browser and are sent to the private compiler for evaluation. Export to keep a copy.</p>
    <details id="generated" class="panel source-code"><summary>Generated SysML and synthetic history</summary><div class="file-tools"><button id="model-file">Download policy.sysml</button><button id="history-file">Download history.json</button></div><pre></pre></details>
    </div>`;
    document
      .querySelectorAll("[data-add]")
      .forEach((b) => (b.onclick = () => add(b.dataset.add)));
    $(".builder").onclick = (e) => {
      const b = e.target.closest("[data-jump]");
      if (!b || !byId(b.dataset.jump)) return;
      connecting = "";
      filter = "all";
      select(b.dataset.jump);
      reveal();
    };
    $("#org-name").oninput = (e) => {
      remember();
      doc.name = e.target.value;
      save();
    };
    $("#undo").onclick = () => history(true);
    $("#redo").onclick = () => history(false);
    $("#filter").onclick = () => {
      filter = filter === "all" ? "decisions" : "all";
      connecting = "";
      draw();
    };
    $("#link").onclick = () => {
      connecting = connecting ? "" : chosen;
      filter = "all";
      draw();
    };
    $("#fit").onclick = () => {
      const blocks = Array.from(document.querySelectorAll("#world .block"));
      zoom = Math.max(
        0.15,
        Math.min(
          1,
          $("#board").clientWidth /
            Math.max(1, ...blocks.map((b) => b.offsetLeft + 202)),
          $("#board").clientHeight /
            Math.max(1, ...blocks.map((b) => b.offsetTop + 126)),
        ),
      );
      draw();
      $("#board").scrollTo(0, 0);
    };
    $("#arrange").onclick = () => {
      remember();
      for (const n of doc.nodes) {
        delete n.x;
        delete n.y;
      }
      save();
      draw();
    };
    $("#minus").onclick = () => {
      zoom = Math.max(0.15, zoom - 0.15);
      draw();
    };
    $("#plus").onclick = () => {
      zoom = Math.min(1.6, zoom + 0.15);
      draw();
    };
    $("#pin-graph").onclick = () => {
      baseline = {
        doc: copy(doc),
        states: Object.fromEntries(
          Object.entries(result.decisions).map(([k, v]) => [k, v.status]),
        ),
      };
      draw();
      report();
    };
    $("#restore-graph").onclick = () => {
      remember();
      replace(copy(baseline.doc), false);
    };
    $("#new-doc").onclick = () => {
      if (
        !doc.nodes.length ||
        confirm("Start over? Undo restores this draft.")
      ) {
        remember();
        replace(empty());
      }
    };
    $("#load-demo").onclick = loadExample;
    function download(name, data) {
      const a = document.createElement("a");
      const isJSON = name.endsWith(".json");
      a.href = URL.createObjectURL(
        new Blob([isJSON ? JSON.stringify(data, null, 2) : data], {
          type: isJSON ? "application/json" : "text/plain",
        }),
      );
      a.download = name;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    }
    $("#export-doc").onclick = () =>
      download((doc.name || "institution") + ".json", doc);
    $("#model-file").onclick = () => download("policy.sysml", result.source);
    $("#history-file").onclick = () => download("history.json", result.history);
    $("#import-doc").onclick = () => $("#file").click();
    $("#file").onchange = async (e) => {
      try {
        const f = e.target.files[0];
        if (!f) return;
        if (f.size > 65536) throw Error("Choose a draft below 64 KB.");
        const next = read(await f.text());
        remember();
        replace(next);
      } catch (err) {
        alert("Cannot import draft. " + err.message);
      } finally {
        e.target.value = "";
      }
    };
    replace(doc, false);
  }
  window.addEventListener("resize", () => {
    if ($("#board")) draw();
  });
  return { mount, draft };
})();
