// Read-only view. The text copied and downloaded is the unmodified compiler input.
async function sourcePage(requested) {
  const draft = builder.draft();
  const options = new Map([
    ["builder", "Builder · " + (draft.name || "Untitled institution")],
    ["sandbox", "Sandbox · Purchasing"],
    ...Object.keys(catalog).map((id) => [id, examples[id].title]),
  ]);
  const id = options.has(requested)
    ? requested
    : draft.nodes.length
      ? "builder"
      : key;
  const origin = id === "builder" || id === "sandbox" ? id : "explorer";
  document.title = "SysML v2 · Institutional Compiler";
  $("#main").innerHTML =
    `<div class="heading"><div><h1>SysML v2</h1><p>Read the model used by the compiler.</p></div>
    <label class="picker model-picker">${icon("code", 20)}<select aria-label="Model">${[...options].map(([k, name]) => `<option value="${k}" ${id === k ? "selected" : ""}>${html(name)}</option>`).join("")}</select>${icon("down")}</label></div>
    <div id="source-view" class="panel"><p class="source-message" role="status">Loading model…</p></div>`;
  $(".model-picker select").onchange = (e) =>
    (location.hash = "sysml/" + e.target.value);
  const view = $("#source-view");
  const names = new Map();
  let source;
  try {
    if (id === "builder") {
      if (!draft.nodes.length)
        throw Error(
          "Your builder is empty. Add a decision and its rules or choose an example above.",
        );
      for (const n of draft.nodes) names.set(n.id, n.name);
      const response = await fetch("/api/build", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(draft.nodes),
      });
      if (!response.headers.get("content-type")?.includes("application/json"))
        throw Error("Run uv run just site to compile a draft.");
      const data = await response.json();
      if (!data.source)
        throw Error(
          data.error ||
            data.issues
              .map(
                (i) =>
                  (names.has(i.id) ? names.get(i.id) + " · " : "") + i.message,
              )
              .join("\n"),
        );
      source = data.source;
    } else if (id === "sandbox") source = await sandbox.source();
    else source = examples[id].source;
    if (typeof source !== "string") throw Error("No model source available.");
  } catch (error) {
    view.innerHTML = `<div class="source-message"><h2>Source unavailable</h2><p>${html(error.message)}</p><a href="#${origin}">Return to ${origin} →</a></div>`;
    return;
  }
  if (view !== $("#source-view")) return;
  const lines = source.split("\n");
  const outline = [];
  lines.forEach((line, index) => {
    const match = line.match(
      /^\s*(?:part|constraint)\s+def\s+(\w+)\s+:>\s+(\w+)/,
    );
    if (!match) return;
    const [, symbol, type] = match;
    const name =
      names.get(symbol) ||
      (type === "Mandate" && names.has(symbol.slice(4))
        ? names.get(symbol.slice(4)) + " approval"
        : symbol);
    outline.push({ index, symbol, type, name });
  });
  const paint = (line) =>
    line
      .split(
        /("[^"]*"|\/\*.*?\*\/|\b(?:private|import|part|def|ref|attribute|in|constraint|doc|and|or|true|false)\b|\b\d+\b)/g,
      )
      .map((s, i) =>
        i % 2
          ? `<span class="${s.startsWith('"') ? "literal" : s.startsWith("/*") ? "comment" : /^\d/.test(s) ? "number" : "keyword"}">${html(s)}</span>`
          : html(s),
      )
      .join("");
  view.innerHTML = `<div class="source-bar"><b>${icon("code", 17)}policy.sysml</b><span>${lines.length} lines · Read only</span><div><button id="copy-source">Copy</button><button id="download-source">Download</button></div></div>
  <div class="source-layout"><div class="outline"><h2>Outline</h2><input type="search" placeholder="Find a declaration" aria-label="Find a declaration">
  <div class="declarations">${outline.map(({ index, symbol, type, name }) => `<button data-line="${index}"><b>${html(name)}</b><small>${html(type)}${name !== symbol ? " · " + html(symbol) : ""}</small></button>`).join("")}</div></div>
  <pre tabindex="0" aria-label="SysML v2 source"><code>${lines.map((line, i) => `<span class="source-line" data-num="${i + 1}">${paint(line)}</span>`).join("\n")}</code></pre></div>`;
  const buttons = view.querySelectorAll(".declarations button");
  const rows = view.querySelectorAll(".source-line");
  view.querySelector("input").oninput = (e) =>
    buttons.forEach(
      (b) =>
        (b.hidden = !b.textContent
          .toLowerCase()
          .includes(e.target.value.trim().toLowerCase())),
    );
  buttons.forEach(
    (button) =>
      (button.onclick = () => {
        buttons.forEach((b) => b.setAttribute("aria-pressed", b === button));
        view.querySelector(".highlight")?.classList.remove("highlight");
        const line = rows[button.dataset.line];
        line.classList.add("highlight");
        const pre = view.querySelector("pre");
        pre.scrollTop = line.offsetTop - 35;
        pre.scrollLeft = 0;
        if (innerWidth <= 740) pre.scrollIntoView({ block: "nearest" });
      }),
  );
  $("#copy-source").onclick = async (e) => {
    const button = e.currentTarget;
    try {
      await navigator.clipboard.writeText(source);
      button.textContent = "Copied";
    } catch {
      getSelection().selectAllChildren(view.querySelector("code"));
      button.textContent = "Selected · copy manually";
    }
    setTimeout(() => (button.textContent = "Copy"), 2500);
  };
  $("#download-source").onclick = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([source], { type: "text/plain;charset=utf-8" }),
    );
    a.download = "policy.sysml";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1500);
  };
}
