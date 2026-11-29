const get = id => document.getElementById(id);
const hex = (value, width = 2) => value.toString(16).toUpperCase().padStart(width, "0");
const titles = {motor: "电机", board: "电源板", battery: "电池 BMS", remote: "遥控器"};
const previousValues = new Map();
let groups, state, currentStatus, payload;
let group = "motor", motorIndex = 0, selected = "position";
let revision = 0, queued = Promise.resolve(), editTimer, busy = false;

function node(tag, content, className) {
  const element = document.createElement(tag);
  if (content) element.textContent = content;
  if (className) element.className = className;
  return element;
}

function device() {
  return group === "motor" ? state.motor[motorIndex] : state[group];
}

function location(field) {
  if (group !== "motor") return [field.offset, field.shift || 0];
  if (field.key === "valid") return [259 - Math.floor(motorIndex / 8), motorIndex % 8];
  return [motorIndex * 8 + field.offset, field.shift || 0];
}

function renderPreview() {
  const field = groups[group].find(item => item.key === selected);
  const [start, shift] = location(field);
  const end = start + field.size;
  const name = group === "motor" ? "motor[" + motorIndex + "]" : group;
  const bytes = "0x" + hex(start, 3) + (end > start + 1 ? "–0x" + hex(end - 1, 3) : "");
  const bitLabel = field.width ? " · bit " + (field.width > 1 ? (shift + field.width - 1) + "–" : "") + shift : "";
  get("selection").textContent = name + "." + field.key + " · " + bytes + bitLabel;
  const value = Number.parseInt(payload.slice(start * 2, end * 2), 16);
  const code = field.width ? (value >>> shift) & ((1 << field.width) - 1) : value;
  get("field-code").textContent = "0x" + hex(code, field.width ? Math.ceil(field.width / 4) : field.size * 2);
  const rows = document.createDocumentFragment();
  for (let offset = 0; offset < payload.length / 2; offset += 16) {
    const row = node("div", "", "hex-row");
    row.append(node("span", hex(offset, 3), "offset"));
    for (let index = offset; index < Math.min(offset + 16, payload.length / 2); index++) {
      row.append(node("span", payload.slice(index * 2, index * 2 + 2).toUpperCase(), index >= start && index < end ? "hot" : ""));
    }
    rows.append(row);
  }
  get("hex").replaceChildren(rows);
}

function renderStatus(status) {
  currentStatus = status;
  get("serial-paths").hidden = !status.port;
  get("sdk-path").textContent = status.port || "";
  get("pty-path").textContent = status.pty || "";
  get("serial-name").disabled = busy || status.preview || Boolean(status.port);
  get("serial-create").disabled = busy || status.preview || Boolean(status.port);
  get("serial-close").disabled = busy || !status.port;
  get("serial-help").textContent = status.preview ? "预览模式可编辑载荷。请在 Jetson 上创建伪串口。"
    : status.port ? "在 SDK 的 port 参数中填写下方标出的路径。"
    : "输入别名后点击「创建串口」，系统会分配一个 PTY。";
  get("count").textContent = Intl.NumberFormat("zh-CN").format(status.count);
  get("status").textContent = status.port ? (status.active ? "发送中" : status.pending ? "单帧待发" : "待发送") : status.preview ? "仅预览" : "串口未创建";
  get("status").classList.toggle("active", status.active);
  get("once").disabled = busy || !status.port || status.active || status.pending;
  get("continuous").disabled = busy || !status.port;
  get("continuous").textContent = status.active ? "停止发送" : "连续发送";
  get("continuous").classList.toggle("active", status.active);
  get("frequency").disabled = busy || !status.port || status.active;
  get("port-help").textContent = status.port ? "等 SDK 打开串口后再发送。" : "创建串口后即可发送。";
  if (status.error) showError(status.error);
}

function showError(message) {
  get("error").hidden = !message;
  get("error").textContent = message || "";
}

async function request(url, options) {
  const response = await fetch(url, options);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error);
  return body;
}

function sync(action = null) {
  clearTimeout(editTimer);
  const version = revision;
  const body = JSON.stringify({state, action, hz: Number(get("frequency").value)});
  queued = queued.then(async () => {
    if (!action && version !== revision) return;
    try {
      const result = await request("/api/update", {
        method: "POST", headers: {"Content-Type": "application/json"}, body,
      });
      if (version === revision) {
        payload = result.payload;
        renderPreview();
      }
      showError("");
      renderStatus(result.status);
    } catch (error) {
      showError(error.message);
    }
  });
  return queued;
}

function select(field, element) {
  selected = field.key;
  document.querySelector("#fields .selected")?.classList.remove("selected");
  element.classList.add("selected");
  renderPreview();
}

function change(field, value) {
  device()[field.key] = value;
  revision++;
  if (group === "motor" && field.key === "valid") renderMotors();
  clearTimeout(editTimer);
  editTimer = setTimeout(() => sync(), 70);
}

function renderMotors() {
  const list = get("motor-list");
  list.hidden = group !== "motor";
  if (list.hidden) return;
  const slots = state.motor.map((motor, index) => {
    const button = node("button", String(index).padStart(2, "0"), "motor-slot" + (motor.valid ? " valid" : ""));
    button.type = "button";
    button.setAttribute("aria-label", "电机 " + index + (motor.valid ? "，反馈有效" : "，反馈无效"));
    button.setAttribute("aria-pressed", index === motorIndex);
    button.onclick = () => {
      motorIndex = index;
      renderEditor();
      list.children[index].focus();
    };
    return button;
  });
  list.replaceChildren(...slots);
}

function numberControls(field, heading, row, value) {
  const controls = node("div", "", "number-controls");
  const input = node("input"), slider = node("input");
  const key = group + "/" + (group === "motor" ? motorIndex : "") + "/" + field.key;
  for (const [control, type] of [[slider, "range"], [input, "number"]]) {
    control.type = type;
    control.min = field.minimum;
    control.max = field.maximum;
    control.step = type === "number" && field.kind === "measure" ? "any" : field.step;
    control.setAttribute("aria-label", field.label + (type === "range" ? "滑条" : "数值"));
  }
  const normal = typeof value === "number";
  const last = normal ? value : previousValues.get(key) ?? field.default;
  slider.value = input.value = last;
  slider.disabled = input.disabled = !normal;
  slider.oninput = () => {
    input.value = slider.value;
    previousValues.set(key, Number(slider.value));
    change(field, Number(slider.value));
  };
  input.oninput = () => {
    if (!input.value || !input.validity.valid) return;
    slider.value = input.value;
    previousValues.set(key, Number(input.value));
    change(field, Number(input.value));
  };
  input.onchange = () => {
    if (!input.value || !input.validity.valid) input.value = device()[field.key];
  };
  controls.append(slider, input);
  row.append(controls);
  if (field.kind === "measure") {
    const mode = node("select", "", "mode");
    mode.setAttribute("aria-label", field.label + "量程状态");
    for (const [value, label] of [["normal", "量程内"], ["below", "低于量程"], ["above", "高于量程"]]) {
      const option = node("option", label);
      option.value = value;
      mode.append(option);
    }
    mode.value = normal ? "normal" : value;
    mode.onchange = () => {
      const enabled = mode.value === "normal";
      slider.disabled = input.disabled = !enabled;
      change(field, enabled ? previousValues.get(key) ?? last : mode.value);
    };
    heading.append(mode);
  }
}

function bitSwitch(label, checked, onChange, supply = false) {
  const control = node("label", "", supply ? "bit supply" : "bit");
  const checkbox = node("input");
  checkbox.type = "checkbox";
  checkbox.checked = checked;
  checkbox.onchange = () => onChange(checkbox.checked);
  control.append(checkbox, node("span", label));
  return control;
}

function renderField(field) {
  const row = node("div", "", "field");
  if (field.key === selected) row.classList.add("selected");
  row.addEventListener("focusin", () => select(field, row));
  row.addEventListener("click", () => select(field, row));
  const heading = node("div", "", "field-head");
  const label = node("div");
  label.append(node("strong", field.label));
  if (field.unit) label.append(node("span", field.unit, "unit"));
  heading.append(label);
  row.append(heading);
  const value = device()[field.key];

  if (field.kind === "measure" || field.kind === "integer") {
    numberControls(field, heading, row, value);
  } else if (field.kind === "choice") {
    const select = node("select");
    select.setAttribute("aria-label", field.label);
    field.labels.forEach((label, index) => {
      const option = node("option", label);
      option.value = index;
      select.append(option);
    });
    select.value = value;
    select.onchange = () => change(field, Number(select.value));
    row.append(select);
  } else if (field.kind === "switch") {
    const display = node("span", value ? "有效" : "无效");
    row.append(bitSwitch("", value, checked => {
      display.textContent = checked ? "有效" : "无效";
      change(field, checked);
    }, true));
    const switchLabel = row.lastChild;
    switchLabel.lastChild.replaceWith(display);
    row.lastChild.firstChild.setAttribute("aria-label", field.label);
  } else {
    const flags = node("div", "", "flags");
    const summary = node("code", "0x" + hex(value, Math.ceil(field.width / 4)), "flag-value");
    for (let bit = 0; bit < field.width; bit++) {
      const bitMask = 1 << bit;
      flags.append(bitSwitch(field.labels[bit] || ("bit " + bit), Boolean(value & bitMask), checked => {
        const current = device()[field.key];
        const updated = checked ? current | bitMask : current & ~bitMask;
        summary.textContent = "0x" + hex(updated, Math.ceil(field.width / 4));
        change(field, updated);
      }, field.key === "state"));
    }
    flags.append(summary);
    row.append(flags);
  }
  return row;
}

function renderEditor() {
  get("editor-title").textContent = titles[group] + (group === "motor" ? " " + String(motorIndex).padStart(2, "0") : "");
  get("center").hidden = group !== "remote";
  for (const button of get("tabs").querySelectorAll("button")) {
    button.setAttribute("aria-pressed", button.dataset.group === group);
  }
  renderMotors();
  get("fields").replaceChildren(...groups[group].map(renderField));
  renderPreview();
}

async function serialAction(action) {
  if (busy) return;
  const name = get("serial-name");
  if (action === "open" && !name.reportValidity()) return;
  busy = true;
  renderStatus(currentStatus);
  try {
    await queued;
    const status = await request("/api/serial/" + action, {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({name: name.value}),
    });
    showError("");
    renderStatus(status);
  } catch (error) {
    showError(error.message);
  } finally {
    busy = false;
    renderStatus(currentStatus);
  }
}

async function send(action) {
  if (busy) return;
  if (action === "start" && !get("frequency").reportValidity()) return;
  busy = true;
  renderStatus(currentStatus);
  await sync(action);
  busy = false;
  renderStatus(currentStatus);
}

async function init() {
  try {
    const initial = await request("/api/init");
    ({groups, state, payload} = initial);
    renderStatus(initial.status);
    renderEditor();
  } catch (error) {
    showError(error.message);
    return;
  }
  get("tabs").onclick = event => {
    const button = event.target.closest("button");
    if (!button) return;
    group = button.dataset.group;
    selected = groups[group][0].key;
    renderEditor();
  };
  get("center").onclick = () => {
    for (let channel = 1; channel <= 4; channel++) state.remote["ch" + channel] = 0;
    revision++;
    sync();
    renderEditor();
  };
  get("serial-create").onclick = () => serialAction("open");
  get("serial-close").onclick = () => serialAction("close");
  get("once").onclick = () => send("once");
  get("continuous").onclick = () => send(currentStatus.active ? "stop" : "start");
  setInterval(async () => {
    if (busy) return;
    try {
      const status = await request("/api/status");
      if (!busy) renderStatus(status);
    } catch (error) {
      showError(error.message);
    }
  }, 650);
}

init();
