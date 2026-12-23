// The server owns model validation, policy evaluation, votes and propagation.
const sandbox = (() => {
  const tabs = {
    Evidence: {
      rating: "Supplier rating · 0–100",
      order: "Order value · USD",
      invoice: "Invoice total · USD",
      peers: "Peer reviews recorded",
      receipt: "Warehouse receipt",
    },
    Rules: {
      minimum: "Minimum supplier rating",
      limit: "Spending limit · USD",
      reviews: "Reviews required by Controls",
      review_kind: "Peer review rule",
      days: "Delivery deadline · days",
    },
    Teams: {
      purchasing_parent: "Purchasing reports to",
      finance_parent: "Finance reports to",
      buyer_team: "Buyer role belongs to",
      buyer_member: "Lee’s team · buyer",
      payer_team: "Payer role belongs to",
      payer_member: "Alex’s team · payer",
    },
  };
  const hints = {
    Evidence:
      "Clear a number to simulate missing evidence. A missing receipt leaves delivery open.",
    Rules:
      "A guard blocks a decision. A convention warns the reviewer and allows a vote.",
    Teams:
      "Parent rules flow to child teams. A reviewer must belong to the exact team that holds the role.",
  };
  const presets = {
    "Tighten spending": { limit: 800 },
    "Transfer buyer": { buyer_member: "Finance" },
    "Partial delivery": { receipt: "Partial", days: 2 },
    "Extend controls": {
      finance_parent: "Controls",
      purchasing_parent: "Independent",
      peers: 0,
    },
  };
  const labels = Object.assign({ votes: "Voting" }, ...Object.values(tabs));
  const friendly = {
    Guard: "Mandatory guard",
    Convention: "Advisory convention",
  };
  let config,
    draft,
    base,
    reference,
    current,
    delay,
    version = 0,
    tab = "Evidence";
  const names = {
    ApproveSupplier: "Approve supplier",
    PlaceOrder: "Place order",
    CheckDelivery: "Check delivery",
    PayInvoice: "Pay invoice",
  };
  const display = (v) => (v === null ? "Missing" : (friendly[v] ?? v));
  async function request(url, options) {
    const res = await fetch(url, options);
    if (!res.headers.get("content-type")?.includes("application/json"))
      throw Error(
        "Live mode needs the compiler server. Run uv run just site and open localhost:3000/#sandbox.",
      );
    const data = await res.json();
    if (!res.ok) throw Error(data.error || "Could not run the simulation.");
    return data;
  }
  const run = (data) =>
    request("/api/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
  async function mount() {
    document.title = "Policy sandbox · Institutional Compiler";
    $("#main").innerHTML =
      `<div class="heading"><div><h1>Policy sandbox</h1><p>Change the purchasing model and follow the effects through payment.</p></div><div id="live" role="status">Starting compiler…</div></div><div id="lab"></div>`;
    const target = $("#lab");
    try {
      if (!config) {
        const settings = await request("/api/model");
        const original = await run(settings.defaults);
        config = settings;
        draft = { ...config.defaults };
        base = { ...draft };
        reference = current = original;
      }
      if (target !== $("#lab")) return;
      target.innerHTML = `<div class="lab-grid"><div class="panel edit">
        <div class="lab-tabs">${Object.keys(tabs)
          .map((t) => `<button data-tab="${t}">${t}</button>`)
          .join("")}</div>
        <div id="fields"></div><div class="lab-commands"><button id="pin">Set baseline</button><button id="revert">Undo edits</button><button id="reset">Reset all</button></div></div>
        <div class="panel result"><div class="toolbar"><h2 class="sectiontitle">${icon("map")}Decision flow</h2><span class="meta">4 June 2026</span></div>
        <div id="outcome"></div></div></div>
        <div class="panel presets"><b>Try a change</b>${Object.keys(presets)
          .map((s) => `<button>${s}</button>`)
          .join(
            "",
          )}<small>Each example starts from the original model.</small></div>
        <p class="lab-help">Fictional simulation · A policy change creates a new basis for all decisions. Each run starts on June 1 with fresh evidence and grants. Eligible reviewers cast simulated votes unless withheld. No historical approval is reused or edited.</p>
        <a class="link" href="#sysml/sandbox">View SysML v2</a><details class="panel source-code"><summary>Generated SysML v2 and compiler output</summary><pre id="sysml"></pre><pre id="packet"></pre></details>`;
      document.querySelectorAll("[data-tab]").forEach(
        (b) =>
          (b.onclick = () => {
            tab = b.dataset.tab;
            editor();
          }),
      );
      document.querySelectorAll(".presets button").forEach(
        (b) =>
          (b.onclick = () => {
            const patch = presets[b.textContent];
            tab = Object.keys(tabs).find(
              (t) => Object.keys(patch)[0] in tabs[t],
            );
            draft = { ...config.defaults, ...patch };
            editor();
            schedule(0);
          }),
      );
      $("#pin").onclick = () => {
        base = { ...draft };
        reference = current;
        editor();
        show();
      };
      $("#revert").onclick = () => {
        draft = { ...base };
        editor();
        schedule(0);
      };
      $("#reset").onclick = () => {
        base = { ...config.defaults };
        reference = originalResult;
        draft = { ...base };
        editor();
        schedule(0);
      };
      originalResult ??= reference;
      editor();
      schedule(0);
    } catch (error) {
      if (target === $("#lab")) {
        $("#live").textContent = "Offline";
        target.innerHTML = `<p class="panel edit">${html(error.message)} <button id="retry">Retry</button></p>`;
        $("#retry").onclick = mount;
      }
    }
  }
  let originalResult;
  function field(k) {
    const value = draft[k],
      choices = config.choices[k],
      dirty = value !== base[k];
    const input = choices
      ? `<select name="${k}">${choices.map((v) => `<option value="${v}" ${v === value ? "selected" : ""}>${display(v)}</option>`).join("")}</select>`
      : `<input type="number" name="${k}" min="${config.fields[k][1]}" max="${config.fields[k][2]}" value="${value ?? ""}" placeholder="Missing" ${config.optional.includes(k) ? "" : "required"}>`;
    return `<label class="lab-field ${dirty ? "edited" : ""}"><span>${labels[k]}</span>${input}</label>`;
  }
  function editor() {
    document
      .querySelectorAll("[data-tab]")
      .forEach((b) => b.setAttribute("aria-pressed", b.dataset.tab === tab));
    $("#fields").innerHTML =
      `<p>${hints[tab]}</p>${Object.keys(tabs[tab]).map(field).join("")}<div class="vote-mode">${field("votes")}</div>`;
    $("#fields").oninput = (e) => {
      const f = e.target,
        k = f.name;
      draft[k] =
        f.type === "number"
          ? f.value === ""
            ? null
            : f.valueAsNumber
          : f.value;
      f.closest("label").classList.toggle("edited", draft[k] !== base[k]);
      schedule(300);
    };
  }
  function stage(result, id) {
    const { packet, seats } = result;
    if (id === "CheckDelivery") {
      const duty = Object.values(packet.obligations)[0];
      return duty
        ? {
            status: duty.status,
            owner: "Warehouse · Pat",
            info:
              "Due " +
              duty.due +
              (duty.completed
                ? " · Full receipt recorded"
                : duty.attempts.length
                  ? " · Receipt is partial"
                  : " · No receipt submitted"),
            checks: duty.attempts[0]?.checks ?? [],
            basis: duty.basis,
          }
        : {
            status: "NOT OPENED",
            owner: "Warehouse",
            info: "An approved order opens this obligation.",
            checks: [],
          };
    }
    const d = packet.decisions[id],
      seat = seats[id];
    const checks = [...d.checks, ...d.conventions];
    const failed = checks.filter(
      (c) => ["FAIL", "UNKNOWN"].includes(c.outcome) && c.kind !== "Convention",
    );
    let info = d.reason;
    if (failed.length)
      info = failed
        .map((c) =>
          c.outcome === "UNKNOWN"
            ? c.diagnostic
            : label(c.rule.split("::")[1]) + " failed",
        )
        .join(" · ");
    else if (d.waiting.length)
      info =
        "Waiting for " +
        d.waiting
          .map((i) =>
            i === "PlaceOrder" ? "order approval" : "supplier approval",
          )
          .join(", ") +
        ".";
    else if (d.waiting_for_obligations.length)
      info = "Waiting for the warehouse to confirm delivery.";
    else if (!seat.eligible)
      info = seat.actor + " needs membership in " + d.team + " to vote.";
    else if (d.status === "CURRENT")
      info = seat.actor + " cast a simulated approval.";
    if (d.conventions.some((c) => c.outcome !== "PASS"))
      info += " Unmet or unknown advisory check.";
    return {
      status: d.status,
      owner: result.paths[id]?.join(" › ") ?? d.role,
      info,
      checks,
      basis: d.basis,
    };
  }
  function row(id) {
    const a = stage(reference, id),
      b = stage(current, id);
    const changed = a.status !== b.status;
    const newBasis = a.basis && b.basis && a.basis !== b.basis;
    const affected =
      changed ||
      newBasis ||
      a.owner !== b.owner ||
      a.info !== b.info ||
      JSON.stringify(a.checks) !== JSON.stringify(b.checks);
    return `<div class="stage ${affected ? "altered" : ""}"><span class="decision ${id === "CheckDelivery" ? "duty" : ""}">${tile(id === "CheckDelivery" ? "duty" : "decision")}</span>
    <div class="stage-body"><div class="stage-title"><b>${names[id]}</b><div class="row">${changed ? `<small>${label(a.status)}</small>${icon("right", 14)}` : ""}${tag(b.status)}</div></div>
    <div class="stage-info">${a.owner !== b.owner ? html(a.owner) + " → " : ""}${html(b.owner)} · ${html(b.info)}</div>
    <div class="rule-list">${b.checks.map((c) => `<span class="${statusClass(c.outcome)}">${html(c.rule.replace("::", " / "))} · ${c.kind === "Convention" ? "Advice · " : ""}${label(c.outcome)}</span>`).join("")}${newBasis ? "<span title='A new policy revision or changed inputs require fresh approval.'>New basis</span>" : ""}</div></div></div>`;
  }
  function show() {
    const changes = Object.keys(draft).filter((k) => draft[k] !== base[k]);
    const flips = Object.keys(names).filter(
      (k) => stage(reference, k).status !== stage(current, k).status,
    );
    $("#live").textContent = "Compiled · OpenSysML";
    $("#live").className = "tag good";
    $("#pin").disabled = $("#revert").disabled = !changes.length;
    $("#outcome").innerHTML =
      `<div class="delta"><b>${changes.length ? flips.length + " of 4 statuses changed" : "Baseline · no edits"}</b>${changes.map((k) => `<div>${labels[k]} · ${display(base[k])} → ${display(draft[k])}</div>`).join("")}</div>` +
      Object.keys(names).map(row).join("") +
      (current.queue.items.length
        ? `<div class="next"><b>Next actions</b>${current.queue.items.map((item) => `<p>${html(item.owners.join(", "))} · ${html(item.action)}</p>`).join("")}</div>`
        : "");

    $("#sysml").textContent = current.source;
    $("#packet").textContent = JSON.stringify(current.packet, null, 2);
    $(".source-code").hidden = false;
  }
  function schedule(ms) {
    const token = ++version,
      target = $("#lab");
    clearTimeout(delay);
    $("#pin").disabled = true;
    $("#revert").disabled = false;
    $("#live").textContent = "Compiling…";
    $("#live").className = "tag active";
    $(".source-code").hidden = true;
    $("#outcome").setAttribute("aria-busy", "true");
    delay = setTimeout(async () => {
      if (target !== $("#lab")) return;
      try {
        const invalid = $("#fields input:invalid");
        if (invalid)
          throw Error(labels[invalid.name] + " · " + invalid.validationMessage);
        const result = await run(draft);
        if (token !== version || target !== $("#lab")) return;
        current = result;
        show();
      } catch (e) {
        if (token !== version || target !== $("#lab")) return;
        $("#live").textContent = "Check edits";
        $("#live").className = "tag bad";
        $("#outcome").innerHTML = `<p class="delta bad">${html(e.message)}</p>`;
      } finally {
        if (token === version && target === $("#lab"))
          $("#outcome").removeAttribute("aria-busy");
      }
    }, ms);
  }
  return {
    mount,
    source: async () =>
      (await run(draft ?? (await request("/api/model")).defaults)).source,
  };
})();
