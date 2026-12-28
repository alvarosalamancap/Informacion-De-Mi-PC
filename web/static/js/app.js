const TITLES = {
  overview: "Resumen operativo",
  system: "Identidad del sistema",
  cpu: "Procesador en tiempo real",
  memory: "Memoria y swap",
  disks: "Almacenamiento e I/O",
  network: "Interfaces y tráfico",
  connections: "Conexiones activas",
  processes: "Procesos del sistema",
  sensors: "Sensores, GPU y batería",
  report: "Informe exportable",
};

const state = {
  view: "overview",
  system: null,
  live: null,
  processes: null,
  connections: null,
  history: { cpu: [], ram: [], net: [] },
  processQuery: "",
  processSort: "cpu",
  connQuery: "",
  timer: null,
};

const $ = (id) => document.getElementById(id);

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function levelClass(percent) {
  if (percent >= 90) return "crit";
  if (percent >= 75) return "warn";
  return "";
}

function badgeFor(percent) {
  if (percent >= 90) return "crit";
  if (percent >= 75) return "warn";
  return "ok";
}

function pushHistory(key, value) {
  const list = state.history[key];
  list.push(Number(value) || 0);
  if (list.length > 40) list.shift();
}

function sparkline(values, color = "#3ee0c5") {
  const width = 320;
  const height = 72;
  if (!values.length) return `<svg class="spark" viewBox="0 0 ${width} ${height}"></svg>`;
  const max = Math.max(...values, 1);
  const step = values.length > 1 ? width / (values.length - 1) : width;
  const points = values
    .map((value, index) => `${index * step},${height - (value / max) * (height - 8) - 4}`)
    .join(" ");
  return `<svg class="spark" viewBox="0 0 ${width} ${height}" preserveAspectRatio="none">
    <polyline fill="none" stroke="${color}" stroke-width="2.4" points="${points}" />
  </svg>`;
}

function gauge(percent, color) {
  const radius = 30;
  const circ = 2 * Math.PI * radius;
  const clamped = Math.max(0, Math.min(100, percent || 0));
  const offset = circ - (clamped / 100) * circ;
  return `<svg class="gauge" viewBox="0 0 80 80">
    <circle cx="40" cy="40" r="${radius}" fill="none" stroke="rgba(255,255,255,0.08)" stroke-width="8"/>
    <circle cx="40" cy="40" r="${radius}" fill="none" stroke="${color}" stroke-width="8"
      stroke-linecap="round" stroke-dasharray="${circ}" stroke-dashoffset="${offset}"
      transform="rotate(-90 40 40)"/>
    <text x="40" y="44" text-anchor="middle" fill="#e8eefc" font-size="13" font-family="IBM Plex Mono">${Math.round(clamped)}%</text>
  </svg>`;
}

function kv(label, value) {
  return `<div class="kv"><span>${escapeHtml(label)}</span><strong class="mono">${escapeHtml(value)}</strong></div>`;
}

function toast(message) {
  const el = $("toast");
  el.hidden = false;
  el.textContent = message;
  setTimeout(() => {
    el.hidden = true;
  }, 2200);
}

async function getJson(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Error ${response.status} en ${url}`);
  return response.json();
}

function renderOverview() {
  const live = state.live;
  const system = state.system;
  if (!live || !system) return;
  const netLoad = Math.min(100, ((live.network.io.recv_bps + live.network.io.sent_bps) / (8 * 1024 * 1024)) * 100);
  $("view-overview").innerHTML = `
    <div class="grid grid-4">
      <article class="card kpi"><div><small>CPU</small><strong>${live.cpu.percent}%</strong><small>${live.cpu.logical} hilos</small></div>${gauge(live.cpu.percent, "#3ee0c5")}</article>
      <article class="card kpi"><div><small>Memoria</small><strong>${live.memory.percent}%</strong><small>${live.memory.used_h} / ${live.memory.total_h}</small></div>${gauge(live.memory.percent, "#8b7cff")}</article>
      <article class="card kpi"><div><small>Disco raíz</small><strong>${live.disks.root_percent}%</strong><small>${live.disks.io.read_bps_h} · ${live.disks.io.write_bps_h}</small></div>${gauge(live.disks.root_percent, "#ffb020")}</article>
      <article class="card kpi"><div><small>Salud</small><strong>${live.health.score}</strong><small>${live.health.status}</small></div>${gauge(live.health.score, "#4ade80")}</article>
    </div>
    <div class="grid grid-3" style="margin-top:16px">
      <article class="card"><h3>CPU</h3>${sparkline(state.history.cpu)}<div class="metric-row"><span>Carga</span><strong class="mono">${(live.cpu.load_avg || ["N/D"]).join(" · ")}</strong></div></article>
      <article class="card"><h3>RAM</h3>${sparkline(state.history.ram, "#8b7cff")}<div class="metric-row"><span>Disponible</span><strong class="mono">${live.memory.available_h}</strong></div></article>
      <article class="card"><h3>Red</h3>${sparkline(state.history.net, "#ffb020")}<div class="metric-row"><span>Bajada / subida</span><strong class="mono">${live.network.io.recv_bps_h} · ${live.network.io.sent_bps_h}</strong></div></article>
    </div>
    <div class="grid grid-2" style="margin-top:16px">
      <article class="card">
        <h3>Equipo</h3>
        ${kv("Hostname", system.hostname)}
        ${kv("Usuario", system.user)}
        ${kv("Sistema", `${system.os} ${system.os_release}`)}
        ${kv("Procesador", system.processor)}
        ${kv("Uptime", live.uptime)}
      </article>
      <article class="card">
        <h3>Alertas</h3>
        ${
          live.health.alerts.length
            ? live.health.alerts.map((alert) => `<div class="alert ${alert.level}">${escapeHtml(alert.text)}</div>`).join("")
            : `<p class="empty">Sin alertas. El equipo opera dentro de rangos normales.</p>`
        }
        <div class="metric-row"><span>Actividad de red</span><strong class="mono">${netLoad.toFixed(1)}%</strong></div>
      </article>
    </div>
  `;
}

function renderSystem() {
  const system = state.system;
  if (!system) return;
  const users = system.users.length
    ? system.users
        .map((user) => `<tr><td>${escapeHtml(user.name)}</td><td class="mono">${escapeHtml(user.terminal)}</td><td>${escapeHtml(user.host)}</td><td class="mono">${escapeHtml(user.started)}</td></tr>`)
        .join("")
    : `<tr><td colspan="4" class="empty">No hay sesiones listadas.</td></tr>`;
  $("view-system").innerHTML = `
    <div class="grid grid-2">
      <article class="card">
        <h3>Plataforma</h3>
        ${kv("Hostname", system.hostname)}
        ${kv("FQDN", system.fqdn)}
        ${kv("Usuario", system.user)}
        ${kv("Sistema operativo", system.os)}
        ${kv("Release", system.os_release)}
        ${kv("Versión", system.os_version)}
        ${kv("Arquitectura", system.architecture)}
        ${kv("Python", system.python)}
      </article>
      <article class="card">
        <h3>Hardware base</h3>
        ${kv("Procesador", system.processor)}
        ${kv("Núcleos físicos", system.cpu_physical)}
        ${kv("Hilos lógicos", system.cpu_logical)}
        ${kv("Frecuencia", system.cpu_freq_mhz ? `${system.cpu_freq_mhz} MHz` : "N/D")}
        ${kv("Frecuencia máxima", system.cpu_freq_max_mhz ? `${system.cpu_freq_max_mhz} MHz` : "N/D")}
        ${kv("Arranque", system.boot_time)}
        ${kv("Uptime", system.uptime)}
        ${kv("Captura", system.collected_at)}
      </article>
    </div>
    <article class="card" style="margin-top:16px">
      <h3>Usuarios conectados</h3>
      <div class="table-wrap"><table><thead><tr><th>Usuario</th><th>Terminal</th><th>Host</th><th>Inicio</th></tr></thead><tbody>${users}</tbody></table></div>
    </article>
  `;
}

function renderCpu() {
  const cpu = state.live?.cpu;
  if (!cpu) return;
  const cores = cpu.per_cpu
    .map(
      (value, index) => `<div class="core"><b>CPU ${index}</b><div class="bar ${levelClass(value)}"><i style="width:${value}%"></i></div><div class="mono" style="margin-top:6px">${value}%</div></div>`
    )
    .join("");
  $("view-cpu").innerHTML = `
    <div class="grid grid-3">
      <article class="card kpi"><div><small>Uso total</small><strong>${cpu.percent}%</strong></div>${gauge(cpu.percent, "#3ee0c5")}</article>
      <article class="card"><h3>Frecuencia</h3>${kv("Actual", cpu.freq_mhz ? `${cpu.freq_mhz} MHz` : "N/D")}${kv("Mínima", cpu.freq_min_mhz ? `${cpu.freq_min_mhz} MHz` : "N/D")}${kv("Máxima", cpu.freq_max_mhz ? `${cpu.freq_max_mhz} MHz` : "N/D")}</article>
      <article class="card"><h3>Carga y cambios</h3>${kv("Load avg", (cpu.load_avg || ["N/D"]).join(" / "))}${kv("Context switches", cpu.ctx_switches ?? "N/D")}${kv("Interrupts", cpu.interrupts ?? "N/D")}</article>
    </div>
    <article class="card" style="margin-top:16px"><h3>Historial</h3>${sparkline(state.history.cpu)}</article>
    <article class="card" style="margin-top:16px"><h3>Núcleos</h3><div class="core-grid">${cores}</div></article>
    ${
      cpu.times
        ? `<article class="card" style="margin-top:16px"><h3>Tiempos</h3>${kv("User", cpu.times.user + "%")}${kv("System", cpu.times.system + "%")}${kv("Idle", cpu.times.idle + "%")}${kv("I/O wait", cpu.times.iowait + "%")}</article>`
        : ""
    }
  `;
}

function renderMemory() {
  const memory = state.live?.memory;
  if (!memory) return;
  $("view-memory").innerHTML = `
    <div class="grid grid-2">
      <article class="card">
        <h3>RAM</h3>
        <div class="kpi"><div><small>Uso</small><strong>${memory.percent}%</strong><small>${memory.used_h} de ${memory.total_h}</small></div>${gauge(memory.percent, "#8b7cff")}</div>
        <div class="bar ${levelClass(memory.percent)}" style="margin:14px 0"><i style="width:${memory.percent}%"></i></div>
        ${kv("Disponible", memory.available_h)}
        ${kv("Libre", `${(memory.free / 1024 / 1024 / 1024).toFixed(2)} GB`)}
        ${kv("Caché", `${((memory.cached || 0) / 1024 / 1024 / 1024).toFixed(2)} GB`)}
      </article>
      <article class="card">
        <h3>Swap</h3>
        <div class="kpi"><div><small>Uso</small><strong>${memory.swap_percent}%</strong><small>${memory.swap_used_h} de ${memory.swap_total_h}</small></div>${gauge(memory.swap_percent, "#ffb020")}</div>
        <div class="bar ${levelClass(memory.swap_percent)}" style="margin:14px 0"><i style="width:${memory.swap_percent}%"></i></div>
        ${sparkline(state.history.ram, "#8b7cff")}
      </article>
    </div>
  `;
}

function renderDisks() {
  const disks = state.live?.disks;
  if (!disks) return;
  const rows = disks.partitions
    .map(
      (part) => `<tr>
        <td class="mono">${escapeHtml(part.mountpoint)}</td>
        <td>${escapeHtml(part.device)}</td>
        <td>${escapeHtml(part.fstype)}</td>
        <td>${escapeHtml(part.used_h)} / ${escapeHtml(part.total_h)}</td>
        <td>${escapeHtml(part.free_h)}</td>
        <td><span class="badge ${badgeFor(part.percent)}">${part.percent}%</span></td>
      </tr>`
    )
    .join("");
  $("view-disks").innerHTML = `
    <div class="grid grid-3">
      <article class="card"><h3>Lectura</h3><strong style="font-size:28px">${escapeHtml(disks.io.read_bps_h)}</strong></article>
      <article class="card"><h3>Escritura</h3><strong style="font-size:28px">${escapeHtml(disks.io.write_bps_h)}</strong></article>
      <article class="card"><h3>Operaciones</h3>${kv("Lecturas", disks.io.read_count)}${kv("Escrituras", disks.io.write_count)}</article>
    </div>
    <article class="card" style="margin-top:16px">
      <h3>Particiones</h3>
      <div class="table-wrap"><table><thead><tr><th>Montaje</th><th>Dispositivo</th><th>FS</th><th>Uso</th><th>Libre</th><th>%</th></tr></thead><tbody>${rows}</tbody></table></div>
    </article>
  `;
}

function renderNetwork() {
  const network = state.live?.network;
  if (!network) return;
  const cards = network.interfaces
    .map((iface) => {
      const addrs = iface.addresses
        .map((addr) => `<div class="metric-row"><span>${escapeHtml(addr.family)}</span><strong class="mono">${escapeHtml(addr.address)}</strong></div>`)
        .join("");
      return `<article class="card">
        <h3>${escapeHtml(iface.name)} <span class="badge ${iface.is_up ? "ok" : "idle"}">${iface.is_up ? "UP" : "DOWN"}</span></h3>
        ${kv("Velocidad", iface.speed_mbps ? `${iface.speed_mbps} Mbps` : "N/D")}
        ${kv("MTU", iface.mtu)}
        ${kv("Enviado", iface.bytes_sent_h)}
        ${kv("Recibido", iface.bytes_recv_h)}
        ${addrs}
      </article>`;
    })
    .join("");
  $("view-network").innerHTML = `
    <div class="grid grid-4">
      <article class="card"><h3>Bajada</h3><strong style="font-size:26px">${escapeHtml(network.io.recv_bps_h)}</strong></article>
      <article class="card"><h3>Subida</h3><strong style="font-size:26px">${escapeHtml(network.io.sent_bps_h)}</strong></article>
      <article class="card"><h3>Recibido total</h3><strong style="font-size:26px">${escapeHtml(network.io.bytes_recv_h)}</strong></article>
      <article class="card"><h3>Enviado total</h3><strong style="font-size:26px">${escapeHtml(network.io.bytes_sent_h)}</strong></article>
    </div>
    <article class="card" style="margin-top:16px"><h3>Tráfico</h3>${sparkline(state.history.net, "#ffb020")}</article>
    <div class="grid grid-2" style="margin-top:16px">${cards}</div>
  `;
}

function renderConnections() {
  const root = $("view-connections");
  if (!root.querySelector("#connSearch")) {
    root.innerHTML = `
      <article class="card">
        <h3>Conexiones inet</h3>
        <div class="toolbar">
          <input type="search" id="connSearch" placeholder="Filtrar IP, puerto, proceso…" />
        </div>
        <p class="muted" id="connSummary">Cargando…</p>
        <div class="table-wrap"><table><thead><tr><th>Proto</th><th>Familia</th><th>Local</th><th>Remoto</th><th>Estado</th><th>PID</th><th>Proceso</th></tr></thead><tbody id="connBody"></tbody></table></div>
      </article>
    `;
    $("connSearch").value = state.connQuery;
    $("connSearch").addEventListener("input", debounce((event) => {
      state.connQuery = event.target.value;
      loadConnections();
    }, 180));
  }

  const data = state.connections;
  const counts = data
    ? Object.entries(data.counts)
        .map(([key, value]) => `<span class="badge idle">${escapeHtml(key)} ${value}</span>`)
        .join(" ")
    : "";
  const rows = data
    ? data.items
        .map(
          (item) => `<tr>
            <td>${escapeHtml(item.protocol)}</td>
            <td>${escapeHtml(item.family)}</td>
            <td class="mono">${escapeHtml(item.local)}</td>
            <td class="mono">${escapeHtml(item.remote)}</td>
            <td><span class="badge ${item.status === "ESTABLISHED" ? "ok" : "idle"}">${escapeHtml(item.status)}</span></td>
            <td class="mono">${escapeHtml(item.pid ?? "—")}</td>
            <td>${escapeHtml(item.process)}</td>
          </tr>`
        )
        .join("")
    : "";
  $("connSummary").innerHTML = `${data ? `${data.shown} de ${data.total} conexiones` : "Cargando…"} ${counts}`;
  $("connBody").innerHTML = rows || `<tr><td colspan="7" class="empty">Sin coincidencias.</td></tr>`;
}

function renderProcesses() {
  const root = $("view-processes");
  if (!root.querySelector("#procSearch")) {
    root.innerHTML = `
      <article class="card">
        <h3>Procesos</h3>
        <div class="toolbar">
          <input type="search" id="procSearch" placeholder="Buscar PID, nombre o comando…" />
          <select id="procSort">
            <option value="cpu">Ordenar por CPU</option>
            <option value="memory">Ordenar por memoria</option>
            <option value="name">Ordenar por nombre</option>
            <option value="pid">Ordenar por PID</option>
          </select>
        </div>
        <p class="muted" id="procSummary">Cargando…</p>
        <div class="table-wrap"><table><thead><tr><th>PID</th><th>Nombre</th><th>Usuario</th><th>Estado</th><th>CPU</th><th>MEM</th><th>RSS</th><th>Comando</th></tr></thead><tbody id="procBody"></tbody></table></div>
      </article>
    `;
    $("procSearch").value = state.processQuery;
    $("procSort").value = state.processSort;
    $("procSearch").addEventListener("input", debounce((event) => {
      state.processQuery = event.target.value;
      loadProcesses();
    }, 180));
    $("procSort").addEventListener("change", (event) => {
      state.processSort = event.target.value;
      loadProcesses();
    });
  }

  const data = state.processes;
  const rows = data
    ? data.items
        .map(
          (item) => `<tr>
            <td class="mono">${escapeHtml(item.pid)}</td>
            <td>${escapeHtml(item.name)}</td>
            <td>${escapeHtml(item.username)}</td>
            <td>${escapeHtml(item.status)}</td>
            <td class="mono">${item.cpu}%</td>
            <td class="mono">${item.memory}%</td>
            <td class="mono">${escapeHtml(item.rss_h)}</td>
            <td class="mono cmd" title="${escapeHtml(item.cmdline)}">${escapeHtml(item.cmdline)}</td>
          </tr>`
        )
        .join("")
    : "";
  $("procSummary").textContent = data ? `${data.shown} de ${data.total} procesos` : "Cargando…";
  $("procBody").innerHTML = rows || `<tr><td colspan="8" class="empty">Sin coincidencias.</td></tr>`;
}

function renderSensors() {
  const sensors = state.live?.sensors;
  if (!sensors) return;
  const temps = sensors.temperatures.length
    ? sensors.temperatures
        .map((temp) => `<div class="metric-row"><span>${escapeHtml(temp.label)}</span><strong class="mono">${temp.current}°C</strong></div>`)
        .join("")
    : `<p class="empty">Este equipo no expone sensores de temperatura.</p>`;
  const fans = sensors.fans.length
    ? sensors.fans.map((fan) => `<div class="metric-row"><span>${escapeHtml(fan.label)}</span><strong class="mono">${fan.rpm} RPM</strong></div>`).join("")
    : `<p class="empty">No hay ventiladores reportados.</p>`;
  const gpus = sensors.gpus.length
    ? sensors.gpus
        .map(
          (gpu) => `<article class="card"><h3>${escapeHtml(gpu.name)}</h3>${kv("Uso", gpu.utilization + "%")}${kv("VRAM", `${gpu.memory_used_mb} / ${gpu.memory_total_mb} MB`)}${kv("Temperatura", gpu.temperature + "°C")}</article>`
        )
        .join("")
    : `<article class="card"><h3>GPU</h3><p class="empty">No se detectó una GPU NVIDIA con nvidia-smi.</p></article>`;
  const battery = sensors.battery
    ? `${kv("Carga", sensors.battery.percent + "%")}${kv("Energía", sensors.battery.plugged ? "Conectado" : "Batería")}${kv("Restante", sensors.battery.secs_left_h)}`
    : `<p class="empty">No hay batería detectada. Es habitual en equipos de escritorio o servidores.</p>`;
  $("view-sensors").innerHTML = `
    <div class="grid grid-2">
      <article class="card"><h3>Temperaturas</h3>${temps}</article>
      <article class="card"><h3>Batería</h3>${battery}</article>
    </div>
    <div class="grid grid-2" style="margin-top:16px">
      <article class="card"><h3>Ventiladores</h3>${fans}</article>
      ${gpus}
    </div>
  `;
}

function renderReport() {
  const live = state.live;
  const system = state.system;
  if (!live || !system) return;
  $("view-report").innerHTML = `
    <div class="grid grid-2">
      <article class="card">
        <h3>Resumen ejecutivo</h3>
        <div class="health-score">${live.health.score}</div>
        <p class="muted">${escapeHtml(live.health.status)} · ${escapeHtml(system.hostname)}</p>
        ${kv("CPU", live.cpu.percent + "%")}
        ${kv("RAM", `${live.memory.percent}% · ${live.memory.used_h}`)}
        ${kv("Disco", live.disks.root_percent + "%")}
        ${kv("Red RX/TX", `${live.network.io.bytes_recv_h} / ${live.network.io.bytes_sent_h}`)}
        ${kv("Procesos", state.processes?.total ?? "—")}
        ${kv("Conexiones", state.connections?.total ?? "—")}
      </article>
      <article class="card">
        <h3>Exportación</h3>
        <p>Descarga un informe JSON con sistema, métricas en vivo, procesos y conexiones. Úsalo para diagnóstico o para guardar una captura del equipo.</p>
        <a class="btn primary" href="/api/export">Descargar informe JSON</a>
        <p class="muted" style="margin-top:16px">El panel lee únicamente este equipo y se sirve en local. No envía telemetría a terceros.</p>
      </article>
    </div>
  `;
}

function renderCurrent() {
  const renderers = {
    overview: renderOverview,
    system: renderSystem,
    cpu: renderCpu,
    memory: renderMemory,
    disks: renderDisks,
    network: renderNetwork,
    connections: renderConnections,
    processes: renderProcesses,
    sensors: renderSensors,
    report: renderReport,
  };
  renderers[state.view]();
}

function setView(view) {
  state.view = view;
  document.querySelectorAll(".nav-btn").forEach((btn) => btn.classList.toggle("active", btn.dataset.view === view));
  document.querySelectorAll(".view").forEach((section) => section.classList.toggle("active", section.id === `view-${view}`));
  $("viewTitle").textContent = TITLES[view];
  if (view === "processes") loadProcesses();
  if (view === "connections") loadConnections();
  renderCurrent();
}

async function loadSystem() {
  state.system = await getJson("/api/system");
  $("hostEyebrow").textContent = `${state.system.hostname} · ${state.system.os} ${state.system.architecture}`;
}

async function loadLive() {
  state.live = await getJson("/api/live");
  pushHistory("cpu", state.live.cpu.percent);
  pushHistory("ram", state.live.memory.percent);
  pushHistory("net", (state.live.network.io.recv_bps + state.live.network.io.sent_bps) / 1024);
  if (state.system) state.system.uptime = state.live.uptime;
  renderCurrent();
}

async function loadProcesses() {
  const params = new URLSearchParams({ q: state.processQuery, sort: state.processSort, limit: "80" });
  state.processes = await getJson(`/api/processes?${params}`);
  if (state.view === "processes" || state.view === "report") renderCurrent();
}

async function loadConnections() {
  const params = new URLSearchParams({ q: state.connQuery, limit: "250" });
  state.connections = await getJson(`/api/connections?${params}`);
  if (state.view === "connections" || state.view === "report") renderCurrent();
}

function isTypingTarget(target) {
  if (!target) return false;
  const tag = target.tagName;
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target.isContentEditable;
}

function debounce(fn, wait) {
  let timer = null;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), wait);
  };
}

async function refreshAll() {
  try {
    await Promise.all([loadSystem(), loadLive(), loadProcesses(), loadConnections()]);
    toast("Métricas actualizadas");
  } catch (error) {
    toast(error.message || "No se pudo actualizar");
  }
}

function tickClock() {
  $("clock").textContent = new Date().toLocaleTimeString("es-CL");
}

function startLoop() {
  clearInterval(state.timer);
  state.timer = setInterval(() => {
    if (!$("autoRefresh").checked) return;
    loadLive().catch(() => {});
    if (state.view === "processes") loadProcesses().catch(() => {});
    if (state.view === "connections") loadConnections().catch(() => {});
  }, 1500);
}

document.querySelectorAll(".nav-btn").forEach((btn) => {
  btn.addEventListener("click", () => setView(btn.dataset.view));
});
$("refreshBtn").addEventListener("click", () => refreshAll());
$("autoRefresh").addEventListener("change", () => {
  toast($("autoRefresh").checked ? "Actualización automática activa" : "Actualización automática pausada");
});

document.addEventListener("keydown", (event) => {
  if (isTypingTarget(event.target) || event.metaKey || event.ctrlKey || event.altKey) return;
  const map = { 1: "overview", 2: "system", 3: "cpu", 4: "memory", 5: "disks", 6: "network", 7: "connections", 8: "processes", 9: "sensors", 0: "report" };
  if (map[event.key]) setView(map[event.key]);
  if (event.key.toLowerCase() === "r") refreshAll();
});

tickClock();
setInterval(tickClock, 1000);
refreshAll().then(startLoop);
