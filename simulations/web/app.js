"use strict";

const $ = (id) => document.getElementById(id);
const protocol = $("protocol");
const nodes = $("nodes");
const diagram = $("diagram");
const chart = $("chart");
const runs = [];
let current = null;
let running = false;
const number = (value) => value.toLocaleString("en-US");
const percent = (probability) => `${(100 * probability).toFixed(3)}%`;
const protocolName = (value) => protocol.querySelector(`[value="${value}"]`).textContent;
const setting = (run) => run.width ? `W = ${run.width}` : `r = ${run.factor.toFixed(2)}`;

function matchesControls() {
  return current && current.nodes === nodes.valueAsNumber && current.protocol === protocol.value;
}

function updateControls() {
  const n = nodes.valueAsNumber;
  const fraction = (n - Number(nodes.min)) / (Number(nodes.max) - Number(nodes.min));
  nodes.style.setProperty("--position", `${100 * fraction}%`);
  $("node-count").value = n;
  $("legend-count").textContent = `${n} nodes`;
  $("decrease").disabled = running || n === Number(nodes.min);
  $("increase").disabled = running || n === Number(nodes.max);
  for (const tick of document.querySelectorAll(".ticks span")) {
    tick.classList.toggle("selected", Number(tick.textContent) === n);
  }
  $("results-title").textContent = current && !matchesControls() ? "Previous results" : "Simulation results";
  drawNetwork();
}

function setNodes(n) {
  if (running) return;
  nodes.value = n;
  updateControls();
}

for (let n = Number(nodes.min); n <= Number(nodes.max); n++) {
  const tick = document.createElement("span");
  tick.textContent = n;
  tick.onclick = () => setNodes(n);
  document.querySelector(".ticks").append(tick);
}
nodes.oninput = protocol.onchange = updateControls;
$("decrease").onclick = () => setNodes(nodes.valueAsNumber - 1);
$("increase").onclick = () => setNodes(nodes.valueAsNumber + 1);
$("reset-config").onclick = () => {
  $("configuration").reset();
  updateControls();
};

function showTip(tip, text, x, y) {
  tip.textContent = text;
  tip.hidden = false;
  const margin = tip.offsetWidth / 2;
  tip.style.left = `${Math.max(margin, Math.min(x, tip.parentElement.clientWidth - margin))}px`;
  tip.style.top = `${y}px`;
}

// The diagram illustrates connectivity. Only the per-node delivery totals
// come from the trial. Packet motion is independent of simulated slot times.
function drawNetwork() {
  const { clientWidth: w, clientHeight: h } = diagram;
  if (!w || !h) return;
  const tip = $("node-tip");
  tip.hidden = true;
  const n = nodes.valueAsNumber;
  const size = parseFloat(getComputedStyle(diagram).getPropertyValue("--size"));
  const rx = Math.min(w * .39, h * .9);
  const ry = Math.min((h - size) / 2, w * .46);
  const stations = $("stations");
  stations.replaceChildren();
  for (let i = 0; i < n; i++) {
    const angle = 2 * Math.PI * i / n - (n === 2 ? 0 : Math.PI / 2);
    const dx = rx * Math.cos(angle);
    const dy = ry * Math.sin(angle);
    const x = w / 2 + dx;
    const y = h / 2 + dy;
    const link = document.createElement("div");
    link.className = "link";
    link.style.width = `${Math.hypot(dx, dy)}px`;
    link.style.transform = `rotate(${Math.atan2(dy, dx)}rad)`;
    const packet = document.createElement("div");
    packet.className = "packet";
    const offset = .24 + (i * .37) % .52;
    packet.style.animationDelay = `-${offset * 5}s`;
    packet.style.setProperty("--offset", `${offset * 100}%`);
    link.append(packet);

    const station = document.createElement("button");
    station.type = "button";
    station.className = "station";
    station.style.left = `${x}px`;
    station.style.top = `${y}px`;
    station.innerHTML = '<svg class="icon" aria-hidden="true"><use href="#laptop"/></svg>';
    const detail = matchesControls() ? ` · ${number(current.station_successes[i])} successes` : "";
    const label = `Node ${i + 1}${detail}`;
    station.setAttribute("aria-label", label);
    station.onmouseenter = station.onfocus = station.onclick = () => {
      showTip(tip, label, x, y < 52 ? y + size / 2 + 40 : y - size / 2 - 7);
    };
    station.onmouseleave = station.onblur = () => { tip.hidden = true; };
    stations.append(link, station);
  }
}
new ResizeObserver(drawNetwork).observe(diagram);

$("expand").onclick = () => {
  if ($("zoom").open) {
    $("zoom").close();
  } else {
    $("zoom").append($("topology"));
    $("zoom").showModal();
    $("expand").setAttribute("aria-label", "Close expanded topology");
    $("expand").querySelector("use").setAttribute("href", "#close");
  }
};
$("zoom").onclose = () => {
  $("topology-container").append($("topology"));
  $("expand").setAttribute("aria-label", "Expand network topology");
  $("expand").querySelector("use").setAttribute("href", "#expand-icon");
  $("expand").focus();
};

// Both grids have uniform spacing. Draw every prediction, including endpoints.
const xAt = (i) => 300 * i / (current.curve.length - 1);
let chartMax;
const yAt = (mbps) => 88 - 76 * mbps / chartMax;

function drawCurve() {
  const standard = current.protocol === "standard";
  chartMax = Math.max(...current.curve.map(([, rate]) => rate));
  const points = current.curve.map(([, rate], i) => `${xAt(i)},${yAt(rate)}`);
  const path = "M" + points.join("L");
  $("curve").setAttribute("d", path);
  $("fill").setAttribute("d", path + "L300,88H0Z");
  const axis = chart.querySelector(".axis");
  axis.replaceChildren();
  const divisions = standard ? 5 : 4;
  for (let i = 0; i <= divisions; i++) {
    const tick = document.createElement("span");
    const [value] = current.curve[Math.round(i * (points.length - 1) / divisions)];
    tick.textContent = current.width || standard ? value : value.toFixed(1);
    axis.append(tick);
  }
  const quantity = standard ? "Nodes" : current.width ? "Window width (W)" : "Backoff factor (r)";
  $("axis-title").textContent = quantity;
  chart.setAttribute("aria-label", "Throughput by " + quantity.toLowerCase());
  chart.setAttribute("aria-valuemin", 0);
  chart.setAttribute("aria-valuemax", points.length - 1);
  highlight();
}

function highlight(index) {
  const inspect = index !== undefined;
  if (!inspect) index = current.curve.findIndex(([, rate]) => rate === current.peak_mbps);
  const [parameter, rate] = current.curve[index];
  const x = xAt(index);
  const y = yAt(rate);
  $("marker").setAttribute("d", `M${x},${y}V88`);
  const point = chart.querySelector(".point");
  point.hidden = false;
  point.style.left = `${x / 3}%`;
  point.style.top = `${100 * y / 92}%`;
  const value = current.protocol === "standard" ? `${parameter} nodes`
    : current.width ? `W = ${parameter}` : `r = ${parameter.toFixed(2)}`;
  const label = `${value} · ${rate.toFixed(2)} Mbps`;
  chart.setAttribute("aria-valuenow", index);
  chart.setAttribute("aria-valuetext", label);
  if (inspect) showTip($("curve-tip"), label, x * chart.clientWidth / 300, -4);
  else $("curve-tip").hidden = true;
}

chart.onpointermove = (event) => {
  if (!current) return;
  const rect = chart.getBoundingClientRect();
  const fraction = Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width));
  highlight(Math.round(fraction * (current.curve.length - 1)));
};
chart.onpointerleave = chart.onblur = () => { if (current) highlight(); };
chart.onkeydown = (event) => {
  if (!current) return;
  const i = Number(chart.getAttribute("aria-valuenow"));
  const last = current.curve.length - 1;
  const indexes = { Home: 0, End: last, ArrowLeft: i - 1, ArrowDown: i - 1, ArrowRight: i + 1, ArrowUp: i + 1 };
  if (event.key === "Escape") highlight();
  if (!Object.hasOwn(indexes, event.key)) return;
  event.preventDefault();
  highlight(Math.max(0, Math.min(last, indexes[event.key])));
};

function showCollisionProbability(id, count, probability) {
  $(id).textContent = number(count);
  $(`${id}-probability`).textContent = percent(probability);
  $(`${id}-probability`).title = `P(collision | busy) = ${probability.toFixed(6)}`;
  $(`${id}-bar`).style.width = percent(probability);
}

function showResults(run) {
  current = run;
  const expected = Math.round(run.expected_collisions);
  const theory = run.theoretical_collision_probability;
  const observed = run.simulated_collision_probability;
  showCollisionProbability("expected", expected, theory);
  showCollisionProbability("observed", run.collisions, observed);
  const delta = run.collisions - expected;
  $("difference").textContent = (delta > 0 ? "+" : "") + number(delta);
  const points = 100 * (observed - theory);
  $("probability-difference").textContent = Math.abs(points) < 0.0005
    ? "0.000 pp" : `${points > 0 ? "+" : ""}${points.toFixed(3)} pp`;
  $("peak").textContent = run.peak_mbps.toFixed(2);
  $("setting").textContent = "Predicted at " + setting(run);
  $("rate-label").textContent = run.protocol === "standard" ? `Simulated with ${run.nodes} nodes` : "Simulated at peak";
  $("throughput").textContent = `${run.simulated_mbps.toFixed(2)} Mbps`;
  $("run-info").textContent = `${protocolName(run.protocol)} · ${run.nodes} nodes · ${number(run.busy_slots)} busy slots`;
  $("export").disabled = false;
  $("announcement").textContent = `Run complete. Collision probability per busy slot was ${percent(theory)} theoretical and ${percent(observed)} simulated. Maximum throughput ${$("peak").textContent} Mbps.`;
  drawCurve();
  updateControls();
}

function setBusy(busy) {
  running = busy;
  for (const input of $("configuration").elements) input.disabled = busy;
  $("run").querySelector("span").textContent = busy ? "Running simulation…" : "Run simulation";
  document.querySelector(".results").setAttribute("aria-busy", busy);
  $("history-tab").disabled = busy;
  $("export").disabled = busy || !current;
  updateControls();
}

async function runSimulation(event) {
  event?.preventDefault();
  if (running) return;
  $("error").hidden = true;
  setBusy(true);
  try {
    const response = await fetch("/api/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ protocol: protocol.value, nodes: nodes.valueAsNumber }),
    });
    const data = await response.json();
    if (!response.ok) {
      $("error").textContent = data.error;
      $("error").hidden = false;
      return;
    }
    runs.push(data);
    showResults(data);
    if (event && matchMedia("(max-width: 720px)").matches) {
      document.querySelector(".results").scrollIntoView({ block: "start" });
    }
  } catch (error) {
    console.error(error);
    $("error").textContent = "Could not load the results. Check that the simulator server is running and try again.";
    $("error").hidden = false;
  } finally {
    setBusy(false);
  }
}
$("configuration").onsubmit = runSimulation;

function switchPage(history) {
  $("simulator").hidden = history;
  $("runs").hidden = !history;
  $(history ? "simulator-tab" : "history-tab").removeAttribute("aria-current");
  $(history ? "history-tab" : "simulator-tab").setAttribute("aria-current", "page");
  if (!history) return;

  const table = $("history-body");
  table.replaceChildren();
  $("empty").hidden = runs.length !== 0;
  runs.forEach((run, index) => {
    const row = table.insertRow(0);
    const values = [
      index + 1, protocolName(run.protocol), run.nodes, setting(run),
      `${percent(run.theoretical_collision_probability)} (${number(Math.round(run.expected_collisions))})`,
      `${percent(run.simulated_collision_probability)} (${number(run.collisions)})`,
      run.peak_mbps.toFixed(2), run.simulated_mbps.toFixed(2),
    ];
    for (const value of values) row.insertCell().textContent = value;
    const view = document.createElement("button");
    view.type = "button";
    view.textContent = "View";
    view.setAttribute("aria-label", `View run ${index + 1}`);
    view.onclick = () => {
      protocol.value = run.protocol;
      nodes.value = run.nodes;
      $("error").hidden = true;
      switchPage(false);
      showResults(run);
      $("simulator-tab").focus();
    };
    row.insertCell().append(view);
  });
}
$("simulator-tab").onclick = () => switchPage(false);
$("history-tab").onclick = () => switchPage(true);

$("export").onclick = () => {
  const { curve, station_successes, ...values } = current;
  station_successes.forEach((count, i) => { values[`node_${i + 1}_successes`] = count; });
  const csv = [Object.keys(values).join(","), Object.values(values).join(",")].join("\r\n");
  const link = document.createElement("a");
  link.download = `wifi-${current.protocol}-${current.nodes}-${current.seed}.csv`;
  link.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};

for (const button of document.querySelectorAll("[data-guide]")) {
  button.onclick = () => $("guide").showModal();
}
$("close-guide").onclick = () => $("guide").close();
$("theme").onclick = () => {
  const dark = document.documentElement.classList.toggle("dark");
  $("theme").querySelector("use").setAttribute("href", dark ? "#sun" : "#moon");
  $("theme").setAttribute("aria-label", dark ? "Switch to light mode" : "Switch to dark mode");
};

runSimulation();
