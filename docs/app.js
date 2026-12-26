"use strict";
const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];
const node = (tag, text, cls) => {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
};
const staticUrl =
  "https://github.com/YangMakes/GreenWitness/blob/main/artifacts/";
const local = document.documentElement.dataset.runtime === "local";
const instructions = {
  control: "Casefold control",
  skipped: "Skipped backend",
  failure: "Real failure",
  "stale-artifact": "Wrong revision",
  "filtered-out": "Filtered test",
  retry: "Red and green retries",
  "same-file": "Passing sibling test",
  accent: "Accented text",
  "filtered-in": "Included test",
  parameter: "Selected parameter",
  "other-parameter": "Missing parameter",
  "missing-job": "Missing job",
  century: "Leap day regression",
  "control-year": "Century exception",
  partial: "Partial coverage",
  week: "Skipped week check",
  "wrong-build": "Older Windows build",
  "docs-only": "Wrong follow-up",
  "three-attempts": "Mixed retries",
  "two-attempts": "Two attempts",
  "repeat-failure": "Repeated failure",
  "repeat-pass": "Repeated pass",
  country: "Excluded region",
  absent: "Unknown runner",
};
const names = {
  browse: "Unstructured loop",
  staged: "Tool first",
  explicit: "Model verdict",
  bound: "Bound search + guard",
  recover: "Guard + recheck",
  investigate: "Evidence first",
  rules: "Rules only",
};
const tools = {
  coverage: "Other tests in the same job",
  history: "Other revisions of this job",
  siblings: "Other jobs on this revision",
  retries: "Exact attempts",
};

const numbers = new Intl.NumberFormat("en-US");
const money = (value) => numbers.format(value);
const duration = (ms) =>
  ms >= 1000 ? (ms / 1000).toFixed(2) + " s" : Math.round(ms) + " ms";
const SVG = "http://www.w3.org/2000/svg";
let source,
  ds = "demo",
  question = "filtered-out",
  order = "normal",
  running = false,
  lens = "demo";
let evidence = [],
  pair = [],
  chosen = null,
  real = false;
const current = () => source[ds];
const rec = (name) =>
  current().runs[name].find(
    (t) => t.scenario === question && t.order === order,
  );
const exact = (row) =>
  row[1] === pair[1].question.job &&
  row[2] === pair[1].question.revision &&
  row[3] === pair[1].question.test;
const cite = (row) => pair[0].refs.includes(row[0]);
const getRow = (ref) => current().rows.find((row) => row[0] === ref);
const leaf = (x) => x.split(".").at(-1);
function setNote(text) {
  $("#runState").textContent = text;
}
function noteError(text) {
  $("#problem").hidden = !text;
  $("#problem").textContent = text;
}
function status(text, cls = "") {
  const chip = node("span", undefined, "badge " + cls);
  const mark = document.createElementNS(SVG, "svg");
  mark.setAttribute("viewBox", "0 0 16 16");
  mark.setAttribute("width", 14);
  mark.setAttribute("height", 14);
  mark.setAttribute("aria-hidden", true);
  const shape = document.createElementNS(SVG, "path");
  shape.setAttribute(
    "d",
    cls === "bad"
      ? "M4 4l8 8M12 4l-8 8"
      : cls === "warn"
        ? "M8 3v6M8 12v.7"
        : cls === "neutral"
          ? "M3 8h10"
          : "M2 8l4 4 8-8",
  );
  shape.setAttribute("fill", "none");
  shape.setAttribute("stroke", "currentColor");
  shape.setAttribute("stroke-width", 2);
  shape.setAttribute("stroke-linecap", "round");
  shape.setAttribute("stroke-linejoin", "round");
  mark.append(shape);
  chip.append(mark, text);
  return chip;
}
function selectCase(newDs, newQuestion, reverse = false) {
  if (running) return;
  ds = Object.hasOwn(source, newDs) ? newDs : "demo";
  order = reverse ? "reverse" : "normal";
  question = current().cases.includes(newQuestion)
    ? newQuestion
    : current().cases[0];
  $("#suite").value = ds;
  $("#case").replaceChildren(
    ...current().cases.map(
      (name, i) =>
        new Option(
          String(i + 1).padStart(2, "0") + "  ·  " + instructions[name],
          name,
        ),
    ),
  );
  $("#case").value = question;
  $("#custom").value = "";
  $("#swap").setAttribute("aria-pressed", String(reverse));
  $("#swap span").textContent = reverse ? "Reversed order" : "Original order";
  $$("#quick button").forEach((b) =>
    b.setAttribute("aria-pressed", String(b.dataset.case === question)),
  );
  const params = new URLSearchParams({ suite: ds, case: question, order });
  history.replaceState(
    {},
    "",
    location.pathname + "?" + params + (location.hash || ""),
  );
  showPair([rec("explicit"), rec("investigate")], false);
  showMetrics(ds);
  noteError("");
}
function chooseRow(ref) {
  chosen = ref;
  const r = getRow(ref);
  $$(".record").forEach((el) => {
    el.classList.toggle("chosen", el.dataset.id === ref);
    el.setAttribute("aria-pressed", String(el.dataset.id === ref));
  });
  const detail = $("#peek");
  detail.replaceChildren();
  if (!r) {
    detail.textContent =
      "This test ID does not occur in any of the supplied files.";
    return;
  }
  const reason = exact(r)
    ? "Matches both requested fields."
    : r[1] !== pair[1].question.job && r[2] !== pair[1].question.revision
      ? "Different job and revision."
      : r[1] !== pair[1].question.job
        ? "Different job."
        : "Different revision.";
  const a = node("a", "Open XML ↗");
  a.href = staticUrl + ds + "/run-" + r[0].split(".")[0].slice(1) + ".xml";
  a.target = "_blank";
  a.rel = "noopener";
  detail.append(
    node("code", r[0]),
    r[1] + " · " + r[2] + " · " + r[4] + ". " + reason,
    a,
  );
}
function wire() {
  const space = $("#wires");
  if (!space || !pair.length) return;
  const rect = space.getBoundingClientRect();
  const w = Math.floor(rect.width),
    h = Math.floor(rect.height);
  if (!w || !h) return;
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("viewBox", "0 0 " + w + " " + h);
  svg.setAttribute("width", w);
  svg.setAttribute("height", h);
  const elements = $$(".record");
  let sorted = elements
    .filter((el) => !el.classList.contains("match"))
    .concat(elements.filter((el) => el.classList.contains("match")));
  for (const el of sorted) {
    const r = el.getBoundingClientRect(),
      y = r.top + r.height * 0.5 - rect.top;
    const match = el.classList.contains("match");
    const cited = el.classList.contains("cited");
    const end = match ? w - 1 : Math.round(w * 0.52),
      mid = h / 2;
    const path = document.createElementNS(SVG, "path");
    path.setAttribute(
      "d",
      match
        ? "M1 " +
            y +
            " C" +
            w * 0.53 +
            " " +
            y +
            " " +
            w * 0.45 +
            " " +
            mid +
            " " +
            end +
            " " +
            mid
        : "M1 " + y + " L" + end + " " + y,
    );
    path.setAttribute("class", match ? "hit" : cited ? "miss foreign" : "miss");
    svg.append(path);
    if (!match) {
      const cross = document.createElementNS(SVG, "path");
      const size = w < 40 ? 2.4 : 3.4;
      cross.setAttribute(
        "d",
        "M" +
          (end + 2) +
          " " +
          (y - size) +
          "l" +
          size * 2 +
          " " +
          size * 2 +
          "m0 " +
          -2 * size +
          "l" +
          -size * 2 +
          " " +
          size * 2,
      );
      cross.setAttribute("stroke", cited ? "#ffc698" : "#79a38e");
      svg.append(cross);
    } else {
      const dot = document.createElementNS(SVG, "circle");
      dot.setAttribute("cx", end);
      dot.setAttribute("cy", mid);
      dot.setAttribute("r", 3);
      dot.setAttribute("fill", "#b9f6bf");
      svg.append(dot);
    }
  }
  space.replaceChildren(svg);
}
function renderEvidence() {
  const q = pair[1].question;
  $("#target").textContent = q.test;
  $("#job").textContent = q.job;
  $("#rev").textContent = q.revision;
  evidence = current().rows.filter((r) => r[3] === q.test);
  if (order === "reverse") evidence.reverse();
  const hits = evidence.filter(exact);
  const count = evidence.length;
  $("#num-matches").textContent =
    count + " row" + (count === 1 ? "" : "s") + " with this test ID";
  $("#n-exact").textContent = hits.length;
  $("#proof").classList.toggle("empty", hits.length === 0);
  const rows = evidence.map((r) => {
    const [ref, job, build, test, state] = r;
    const button = node(
      "button",
      undefined,
      "record" + (exact(r) ? " match" : "") + (cite(r) ? " cited" : ""),
    );
    button.dataset.id = ref;
    button.type = "button";
    button.setAttribute(
      "aria-label",
      [
        ref,
        job,
        build,
        test,
        state,
        exact(r) ? "in scope" : "out of scope",
        cite(r) ? "cited by first model" : "",
      ]
        .filter(Boolean)
        .join(", "),
    );
    button.append(
      node("span", ref, "rid"),
      node("span", job, "rjob"),
      node("span", build, "rv"),
      node("span", state, "state " + state),
    );
    button.addEventListener("click", () => chooseRow(ref));
    return button;
  });
  $("#rows").replaceChildren(...rows);
  chooseRow(
    evidence.find((r) => cite(r) && !exact(r))?.[0] ||
      evidence.find(cite)?.[0] ||
      hits[0]?.[0] ||
      evidence[0]?.[0],
  );
  requestAnimationFrame(wire);
}
function reasonFor(out, fixed) {
  const q = out.question;
  const target = pair[1];
  const correct = out.expected === out.verdict;
  const foreign = out.refs
    .map(getRow)
    .filter(Boolean)
    .find((row) => !exact(row));
  if (!fixed && foreign) {
    return (
      "Cited " +
      foreign[0] +
      " from " +
      foreign[1] +
      " at " +
      foreign[2] +
      ". " +
      (correct
        ? "The label happens to agree, but the citation is out of scope."
        : "The request was for " + q.job + " at " + q.revision + ".")
    );
  }
  if (!fixed && target.refs.length > 1 && !out.evidence_ok) {
    const omitted = target.refs.filter((id) => !out.refs.includes(id));
    if (omitted.length)
      return (
        "Cited " +
        (out.refs.join(", ") || "no attempts") +
        ". Missed " +
        omitted.map((r) => r + " (" + getRow(r)[4] + ")").join(" and ") +
        "."
      );
  }
  if (!fixed && !correct)
    return (
      "This answer disagrees with the reports for " +
      q.job +
      " at " +
      q.revision +
      "."
    );
  if (!fixed && !out.evidence_ok)
    return "The verdict matches, but the model did not cite every exact attempt.";
  if (!fixed)
    return (
      "The model used " +
      (out.refs.join(" and ") || "the absence of any rows") +
      " and reached the expected answer."
    );
  const hits = target.refs.map(getRow).filter(Boolean);
  if (out.verdict === "missing") {
    return target.witness.reports_at_requested_revision === 0
      ? "No report for " +
          q.job +
          " exists in the supplied files. Other jobs cannot establish a pass."
      : "A report exists for " +
          q.job +
          " at " +
          q.revision +
          ", but it contains no attempt of this test.";
  }
  if (out.verdict === "stale")
    return (
      "Only another revision has a report for this job. There is no evidence at " +
      q.revision +
      "."
    );
  if (out.verdict === "conflict")
    return (
      hits.map((r) => r[0] + " " + r[4]).join(", ") +
      ". All match the exact target. A passing retry cannot erase a failure."
    );
  if (out.verdict === "unknown")
    return "The evidence is incomplete or the report format is not supported.";
  return hits.length === 1
    ? hits[0][0] +
        " is the only attempt matching all three fields. Its recorded state is " +
        hits[0][4] +
        "."
    : hits.length +
        " attempts agree. Every one is for " +
        q.job +
        " at " +
        q.revision +
        ".";
}
function timing(out) {
  const bar = node("div", undefined, "timing");
  const labels = node("div", undefined, "durations");
  const track = node("div", undefined, "track");
  const max = Math.max(1, ...pair.map((r) => r.latency_ms));
  for (const [i, step] of out.steps.entries()) {
    const part = node("i");
    part.style.width = ((step.ms / max) * 100).toFixed(3) + "%";
    part.title =
      "Call " + (i + 1) + " · " + step.input + " in · " + step.output + " out";
    track.append(part);
    labels.append(
      node("span", "Call " + (i + 1) + " · " + Math.round(step.ms) + " ms"),
    );
  }
  track.setAttribute("aria-hidden", "true");
  bar.append(labels, track);
  return bar;
}
function panel(one, out, fixed, pending = "") {
  const el = $(one);
  const row = node("div", undefined, "tagrow");
  const caption = node("span", undefined, "tag");
  caption.append(
    node("b", fixed ? "02" : "01"),
    fixed ? "Evidence first" : "Model verdict",
  );
  row.append(caption);
  const correct = out.verdict === out.expected;
  const passError = !correct && out.verdict === "pass";
  let badge = !correct
    ? status(passError ? "False pass" : "Wrong verdict", "bad")
    : !out.evidence_ok
      ? status("Wrong citation", "warn")
      : status("Matches reports");
  if (pending) badge = status("Running", "neutral");
  row.append(badge);
  if (pending) {
    el.replaceChildren(
      row,
      node("h3", "Checking…"),
      node("p", pending),
      node("div", "Waiting for the next step", "calls"),
    );
    return;
  }
  const stats = node("div", undefined, "calls");
  for (const v of [
    out.model_calls + (out.model_calls === 1 ? " model call" : " model calls"),
    out.tools + (out.tools === 1 ? " tool" : " tools"),
    money(out.prompt + out.completion) + " tokens",
    duration(out.latency_ms),
  ])
    stats.append(node("span", v));
  el.replaceChildren(
    row,
    node("h3", out.verdict),
    node("p", reasonFor(out, fixed)),
    timing(out),
    stats,
  );
}
function renderAdvice(a) {
  $("#ask").textContent = a.followup;
  const msg = $("#advice");
  const rec = a.focus && getRow(a.focus);
  const tag = a.route ? tools[a.route] : "Search rejected";
  msg.replaceChildren(
    node("strong", tag + " "),
    node("code", "· " + (a.route || "none")),
    node("br"),
  );
  if (rec)
    msg.append(
      node("code", rec[0]),
      "  " + rec[1] + " · " + rec[2] + " · " + leaf(rec[3]) + " · " + rec[4],
    );
  else
    msg.append(
      a.focus_rejected
        ? "The proposed citation was rejected."
        : "No record highlighted.",
    );
  if (a.focus_ok === false)
    msg.append(
      node(
        "span",
        "Missed this request. Expected " +
          a.expected_route +
          " search" +
          (a.possible_refs?.length
            ? " with a row such as " + a.possible_refs[0]
            : "") +
          ". The verdict stayed " +
          a.verdict +
          ".",
        "hint",
      ),
    );
  else if (a.focus_ok === undefined)
    msg.append(
      node(
        "span",
        "Custom follow-up. The suggestion has no prewritten answer to score.",
        "hint",
      ),
    );
}
function renderCalls() {
  $("#ids").textContent =
    (real ? "Local runs " : "Trace prefixes ") +
    pair.map((r) => r.trace_id.slice(0, 12)).join(" / ");
  const blocks = pair.map((out) => {
    const block = node("div"),
      ol = node("ol");
    block.append(node("h3", names[out.variant]), ol);
    if (out.witness)
      ol.append(
        node(
          "li",
          "Read exact attempts first. Found " +
            out.witness.exact_attempts +
            ". Verdict fixed at " +
            out.verdict +
            ".",
        ),
      );
    out.steps.forEach((s, i) => {
      const li = node("li");
      li.append(
        "Model " +
          (i + 1) +
          " · " +
          s.input +
          " in + " +
          s.output +
          " out · " +
          s.ms +
          " ms",
        node("code", JSON.stringify(s.action)),
      );
      if (s.rows)
        li.append(
          "Tool returned " +
            s.rows.length +
            " of " +
            s.matches +
            " rows. " +
            s.in_scope +
            " in the original target.",
        );
      ol.append(li);
    });
    block.append(
      node(
        "small",
        (real ? "Local" : "Sentry") + " · " + out.trace_id.slice(0, 12),
      ),
    );
    return block;
  });
  $("#steps").replaceChildren(...blocks);
}
function showPair(results, live) {
  real = live;
  pair = results;
  renderEvidence();
  panel("#before", pair[0], false);
  panel("#after", pair[1], true);
  renderAdvice(pair[1]);
  renderCalls();
  setNote(
    live
      ? "Local inference completed"
      : "Recorded · " +
          (order === "normal" ? "original" : "reversed") +
          " row order",
  );
}
function toggleBusy(value) {
  running = value;
  for (const control of $$(
    "#controls button,#controls select,#quick button,#custom",
  ))
    control.disabled = value;
  $("#run").classList.toggle("busy", value);
  $("#workspace").setAttribute("aria-busy", String(value));
  $("#run span").textContent = value
    ? "Running…"
    : local
      ? "Run Qwen"
      : "Replay";
}
async function play() {
  if (running) return;
  toggleBusy(true);
  if (innerWidth <= 890) $("#before").scrollIntoView({ block: "start" });
  noteError("");
  $("#ledger").open = false;
  $("#ledger").hidden = true;
  $("#follow").setAttribute("aria-busy", "true");
  $("#advice").textContent = "Waiting for the operator search…";
  if (local && $("#custom").value.trim())
    $("#ask").textContent = $("#custom").value.trim();
  panel(
    "#before",
    pair[0],
    false,
    "Looking up this test name across all jobs.",
  );
  panel("#after", pair[1], true, "Waiting for the name-only lookup to finish.");
  function handle(event) {
    if (event.event === "before") {
      pair[0] = event.outcome;
      panel("#before", pair[0], false);
      renderEvidence();
      panel("#after", pair[1], true, "Binding the job, revision and test ID.");
    } else if (event.event === "bound") {
      setNote("Exact evidence checked · " + event.verdict);
      panel(
        "#after",
        pair[1],
        true,
        "Verified " + event.verdict + ". Choosing a follow-up search.",
      );
    } else if (event.event === "routed") {
      setNote(
        "Looking through " +
          event.route +
          " · " +
          event.rows.length +
          " results",
      );
      $("#advice").textContent =
        "Searching " + tools[event.route].toLowerCase() + "…";
    } else if (event.event === "after") {
      showPair([pair[0], event.outcome], local);
    } else if (event.event === "error")
      throw Error("The local model could not finish.");
  }
  try {
    if (local) {
      setNote("Running Qwen locally…");
      const body = { dataset: ds, scenario: question, order };
      if ($("#custom").value.trim()) body.ask = $("#custom").value.trim();
      const response = await fetch("/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
        signal: AbortSignal.timeout(60000),
      });
      if (!response.ok)
        throw Error("The model server did not accept this request.");
      const stream = response.body.getReader(),
        decoder = new TextDecoder();
      let leftover = "",
        complete = false;
      for (;;) {
        const part = await stream.read();
        if (part.done) break;
        leftover += decoder.decode(part.value, { stream: true });
        const records = leftover.split("\n");
        leftover = records.pop();
        for (const record of records) {
          const evt = JSON.parse(record);
          if (evt.event === "after") complete = true;
          handle(evt);
        }
      }
      if (!complete) throw Error("The local stream stopped.");
    } else {
      const a = rec("explicit"),
        b = rec("investigate");
      const delay = (ms) => new Promise((done) => setTimeout(done, ms));
      setNote("Replaying the name-only lookup…");
      await delay(a.latency_ms);
      handle({ event: "before", outcome: a });
      handle({ event: "bound", verdict: b.verdict });
      const split = Math.min(b.steps[0].ms, b.latency_ms);
      await delay(split);
      if (b.route)
        handle({
          event: "routed",
          route: b.route,
          rows: b.steps[0].rows || [],
        });
      await delay(Math.max(0, b.latency_ms - split));
      handle({ event: "after", outcome: b });
    }
  } catch {
    showPair([rec("explicit"), rec("investigate")], false);
    noteError(
      "This run could not finish. The saved results are shown. Check the local runner or try again.",
    );
  } finally {
    toggleBusy(false);
    $("#ledger").hidden = false;
    $("#follow").removeAttribute("aria-busy");
  }
}
function showMetrics(dataset) {
  lens = dataset;
  $$("#data-tabs button").forEach((el) =>
    el.setAttribute("aria-pressed", String(lens === el.dataset.dataset)),
  );
  const entries = source[lens].metrics;
  const table = node("table"),
    head = node("thead"),
    tr = node("tr"),
    body = node("tbody");
  for (const k of [
    "Version",
    "Right verdict",
    "False passes",
    "Abstained",
    "Model calls",
    "Tokens",
    "Median time",
  ]) {
    const col = node("th", k);
    col.scope = "col";
    tr.append(col);
  }
  head.append(tr);
  for (const entry of entries) {
    const row = node(
      "tr",
      undefined,
      entry.variant === "investigate" ? "final" : "",
    );
    const label = node("th", names[entry.variant]);
    label.scope = "row";
    const time =
      entry.variant === "rules" ? "< 0.01 ms" : duration(entry.median_ms);
    row.append(
      label,
      node("td", entry.correct + " / " + entry.n),
      node("td", entry.false_pass, entry.false_pass ? "false" : ""),
      node("td", entry.abstain),
      node("td", entry.model_calls),
      node("td", money(entry.tokens)),
      node("td", time),
    );
    body.append(row);
  }
  table.append(head, body);
  $("#scorebox").replaceChildren(table);
  const last = entries.find((r) => r.variant === "investigate");
  const first = entries.find((r) => r.variant === "explicit");
  const make = (v, t) => {
    const x = node("span");
    x.append(node("b", v), t);
    return x;
  };
  $("#breakout").replaceChildren(
    make(first.false_pass + " → " + last.false_pass, "false passes"),
    make(last.focus + " / " + last.n, "follow-ups answered"),
    make(
      Math.round((1 - last.tokens / first.tokens) * 100) + "%",
      "fewer tokens",
    ),
  );
}
const pictures = [
  [
    "aggregate",
    "All six groups",
    "144 root spans across three variants and two suites. The conditional count isolates false passes.",
  ],
  [
    "old-query",
    "The wrong search scope",
    "The argument matched the test ID. The six rows had no exact target.",
  ],
  [
    "old-verdict",
    "A pass without evidence",
    "The model returned pass. The expected state was missing and the references did not match.",
  ],
  [
    "exact",
    "The scoped lookup",
    "One job report at the target revision. Zero attempts of the requested test.",
  ],
  [
    "new-verdict",
    "The corrected answer",
    "The result stays missing while the agent looks up other tests in the job.",
  ],
  [
    "wrong-scope",
    "A follow-up that went wrong",
    "The model chose history instead of coverage. The verdict stayed missing.",
  ],
  [
    "lost",
    "The initial loop",
    "Five calls to the same model and no executed tool. The loop spent its budget without getting evidence.",
  ],
  [
    "failed-repair",
    "More reasoning did not help",
    "The model still proposed pass after another look at contradictory retries. The guard abstained.",
  ],
  [
    "retry-found",
    "Conflict preserved",
    "Both retry states count. The final verdict is conflict, with a separate search for the failing attempt.",
  ],
];
function gallery() {
  $("#gallery").replaceChildren(
    ...pictures.map(([id, title, caption]) => {
      const link = node("a");
      link.href = "evidence/" + id + ".png";
      link.target = "_blank";
      link.rel = "noopener";
      const img = node("img");
      img.src = link.href;
      img.alt = "Sentry screenshot. " + caption;
      img.loading = "lazy";
      link.append(img, node("h3", title + " ↗"), node("p", caption));
      return link;
    }),
  );
}
async function boot() {
  try {
    const res = await fetch("trials.json");
    if (!res.ok) throw Error("Missing trial data");
    source = await res.json();
    const params = new URLSearchParams(location.search);
    const suite = params.get("suite") || "demo";
    selectCase(
      suite,
      params.get("case") ||
        (suite === "demo" ? "filtered-out" : "three-attempts"),
      params.get("order") === "reverse",
    );
    $("#suite").addEventListener("change", (e) =>
      selectCase(
        e.target.value,
        e.target.value === "transfer" ? "three-attempts" : "filtered-out",
        order === "reverse",
      ),
    );
    $("#case").addEventListener("change", (e) =>
      selectCase(ds, e.target.value, order === "reverse"),
    );
    $("#swap").addEventListener("click", () =>
      selectCase(ds, question, order === "normal"),
    );
    $("#controls").addEventListener("submit", (e) => {
      e.preventDefault();
      play();
    });
    for (const b of $$("#quick button"))
      b.addEventListener("click", () =>
        selectCase(
          source.demo.cases.includes(b.dataset.case) ? "demo" : "transfer",
          b.dataset.case,
        ),
      );
    for (const b of $$("#data-tabs button"))
      b.addEventListener("click", () => showMetrics(b.dataset.dataset));
    $("#ask-edit").hidden = !local;
    if (local) {
      $("#mode").textContent = "Live local model";
      $("#how").textContent =
        "Run Qwen executes the local model on the selected synthetic reports. You can edit the follow-up. This runner only captures telemetry in memory.";
      $("#custom").addEventListener("keydown", (event) => {
        if (event.key === "Enter") play();
      });
    }
    toggleBusy(false);
    gallery();
    new ResizeObserver(wire).observe($("#ribbon"));
    document.fonts.ready.then(wire);
  } catch (e) {
    noteError(
      "The saved evidence could not load. Open this page through the project website or the local server.",
    );
    setNote("Replay unavailable");
  }
}
boot();
