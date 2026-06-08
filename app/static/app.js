const state = {
  avatars: [],
  currentAvatarId: null,
  currentLayers: [],
  currentMemories: [],
  busy: false,
};

const els = {
  healthDot: document.querySelector("#healthDot"),
  homeView: document.querySelector("#homeView"),
  createView: document.querySelector("#createView"),
  selectView: document.querySelector("#selectView"),
  workspaceView: document.querySelector("#workspaceView"),
  startCreateButton: document.querySelector("#startCreateButton"),
  startSelectButton: document.querySelector("#startSelectButton"),
  createBackButton: document.querySelector("#createBackButton"),
  selectBackButton: document.querySelector("#selectBackButton"),
  switchAvatarButton: document.querySelector("#switchAvatarButton"),
  avatarList: document.querySelector("#avatarList"),
  avatarDescription: document.querySelector("#avatarDescription"),
  descriptionCount: document.querySelector("#descriptionCount"),
  createButton: document.querySelector("#createButton"),
  avatarName: document.querySelector("#avatarName"),
  avatarSummary: document.querySelector("#avatarSummary"),
  messageList: document.querySelector("#messageList"),
  chatForm: document.querySelector("#chatForm"),
  chatInput: document.querySelector("#chatInput"),
  sendButton: document.querySelector("#sendButton"),
  statePanels: document.querySelector("#statePanels"),
  stateStatus: document.querySelector("#stateStatus"),
  memoryList: document.querySelector("#memoryList"),
};

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `Request failed: ${response.status}`);
  }
  return response.json();
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function setView(name) {
  for (const view of [els.homeView, els.createView, els.selectView, els.workspaceView]) {
    view.hidden = true;
  }
  const target = {
    home: els.homeView,
    create: els.createView,
    select: els.selectView,
    workspace: els.workspaceView,
  }[name];
  target.hidden = false;
  document.body.dataset.view = name;
}

function setBusy(value) {
  state.busy = value;
  els.startCreateButton.disabled = value;
  els.startSelectButton.disabled = value;
  els.createButton.disabled = value;
  els.sendButton.disabled = value || !state.currentAvatarId;
  els.chatInput.disabled = value || !state.currentAvatarId;
  els.switchAvatarButton.disabled = value;
}

function resetWorkspace() {
  state.currentAvatarId = null;
  state.currentLayers = [];
  state.currentMemories = [];
  els.avatarName.textContent = "未选择数字人";
  els.avatarSummary.textContent = "选择或创建后开始对话。";
  els.messageList.innerHTML = "";
  els.statePanels.innerHTML = "";
  els.memoryList.innerHTML = "";
  els.stateStatus.textContent = "未选择";
  els.chatInput.value = "";
  els.chatInput.disabled = true;
  els.sendButton.disabled = true;
}

async function checkHealth() {
  try {
    await api("./api/health");
    els.healthDot.classList.add("ok");
  } catch {
    els.healthDot.classList.remove("ok");
  }
}

async function loadAvatars() {
  const data = await api("./api/avatars");
  state.avatars = data.avatars || [];
  renderAvatarList();
}

function renderAvatarList() {
  if (!state.avatars.length) {
    els.avatarList.innerHTML = `
      <div class="empty-state compact">
        还没有数字人。返回上一页创建一个新的吧。
      </div>
    `;
    return;
  }
  els.avatarList.innerHTML = state.avatars
    .map(
      (avatar) => `
        <button class="avatar-item" data-id="${avatar.id}" type="button">
          <strong>${escapeHtml(avatar.name)}</strong>
          <span class="avatar-meta">${escapeHtml(avatar.summary)}</span>
        </button>
      `,
    )
    .join("");
  els.avatarList.querySelectorAll(".avatar-item").forEach((button) => {
    button.addEventListener("click", () => selectAvatar(Number(button.dataset.id)));
  });
}

async function openSelectView() {
  setView("select");
  els.avatarList.innerHTML = '<div class="empty-state compact">正在加载数字人...</div>';
  try {
    await loadAvatars();
  } catch {
    els.avatarList.innerHTML = '<div class="empty-state compact">加载失败，请稍后重试。</div>';
  }
}

async function selectAvatar(id) {
  setBusy(true);
  try {
    const data = await api(`./api/avatars/${id}`);
    state.currentAvatarId = id;
    state.currentLayers = data.layers || [];
    state.currentMemories = data.memories || [];
    els.avatarName.textContent = data.avatar.name;
    els.avatarSummary.textContent = data.avatar.summary;
    renderMessages(data.messages || []);
    renderState(data.layers || []);
    renderMemories(state.currentMemories);
    els.stateStatus.textContent = "已加载";
    setView("workspace");
    els.chatInput.disabled = false;
    els.sendButton.disabled = false;
    els.chatInput.focus();
  } finally {
    setBusy(false);
  }
}

function renderMessages(messages) {
  if (!messages.length) {
    els.messageList.innerHTML = '<div class="empty-state">对话会出现在这里。</div>';
    return;
  }
  els.messageList.innerHTML = messages.map(renderMessage).join("");
  scrollMessages();
}

function renderMessage(message) {
  const roleName = message.role === "user" ? "你" : "数字人";
  return `
    <article class="message ${message.role}">
      <div class="message-role">${roleName}</div>
      <div class="message-content">${escapeHtml(message.content)}</div>
    </article>
  `;
}

function appendMessage(role, content = "") {
  const empty = els.messageList.querySelector(".empty-state");
  if (empty) empty.remove();
  const article = document.createElement("article");
  article.className = `message ${role}`;
  article.innerHTML = `
    <div class="message-role">${role === "user" ? "你" : "数字人"}</div>
    <div class="message-content"></div>
  `;
  article.querySelector(".message-content").textContent = content;
  els.messageList.appendChild(article);
  scrollMessages();
  return article.querySelector(".message-content");
}

function scrollMessages() {
  els.messageList.scrollTop = els.messageList.scrollHeight;
}

function renderState(layers) {
  if (!layers.length) {
    els.statePanels.innerHTML = '<div class="empty-state compact">暂无状态。</div>';
    return;
  }
  els.statePanels.innerHTML = layers
    .map(
      (layer, index) => `
        <details class="state-layer" ${index < 5 ? "open" : ""}>
          <summary>${escapeHtml(layer.name)}</summary>
          <div class="state-items">
            ${(layer.items || []).map(renderStateItem).join("")}
          </div>
        </details>
      `,
    )
    .join("");
}

function renderMemories(memories) {
  if (!memories.length) {
    els.memoryList.innerHTML = '<div class="empty-state compact">还没有沉淀出的经历。</div>';
    return;
  }
  els.memoryList.innerHTML = memories
    .slice(-6)
    .reverse()
    .map(
      (item) => `
        <article class="memory-entry">
          <strong>${escapeHtml(item.event_fact || "一次新的对话")}</strong>
          <p>${escapeHtml(item.subjective_interpretation || "")}</p>
          <div class="memory-meta">关系变化：${escapeHtml(item.relationship_delta || "无明显变化")}</div>
          <div class="memory-meta">后续倾向：${escapeHtml(item.behavior_tendency || "继续观察")}</div>
          <div class="memory-meta">置信度：${Number(item.confidence ?? 0).toFixed(2)}</div>
        </article>
      `,
    )
    .join("");
}

function renderStateItem(item) {
  if (item.type === "number") {
    const value = Number(item.value ?? 0);
    const min = item.key === "emotional_valence" ? -1 : 0;
    const max = 1;
    const percent = Math.max(0, Math.min(100, ((value - min) / (max - min)) * 100));
    return `
      <div class="state-item">
        <div class="state-item-title">
          <span>${escapeHtml(item.name)}</span>
          <span>${value.toFixed(2)}</span>
        </div>
        <div class="meter"><div class="meter-fill" style="width:${percent}%"></div></div>
        <div class="state-description">${escapeHtml(item.description)}</div>
      </div>
    `;
  }
  return `
    <div class="state-item">
      <div class="state-item-title"><span>${escapeHtml(item.name)}</span></div>
      <div class="state-value">${escapeHtml(item.value || "")}</div>
      <div class="state-description">${escapeHtml(item.description)}</div>
    </div>
  `;
}

function updateDescriptionCount() {
  els.descriptionCount.textContent = `${els.avatarDescription.value.length} / 4000`;
}

async function createAvatar() {
  const description = els.avatarDescription.value.trim();
  if (!description) {
    els.avatarDescription.focus();
    return;
  }
  setBusy(true);
  els.createButton.textContent = "创建中...";
  try {
    const data = await api("./api/avatars", {
      method: "POST",
      body: JSON.stringify({ description }),
    });
    els.avatarDescription.value = "";
    updateDescriptionCount();
    state.avatars = [data.avatar, ...state.avatars.filter((item) => item.id !== data.avatar.id)];
    await selectAvatar(data.avatar.id);
  } catch {
    alert("创建失败，请稍后重试。");
  } finally {
    els.createButton.textContent = "创建并进入聊天";
    setBusy(false);
  }
}

function parseSseBlock(block) {
  const lines = block.split(/\r?\n/);
  let event = "message";
  const dataLines = [];
  for (const line of lines) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
  }
  if (!dataLines.length) return null;
  return { event, data: JSON.parse(dataLines.join("\n")) };
}

async function sendMessage(event) {
  event.preventDefault();
  if (!state.currentAvatarId || state.busy) return;
  const message = els.chatInput.value.trim();
  if (!message) return;
  els.chatInput.value = "";
  appendMessage("user", message);
  const avatarContent = appendMessage("avatar", "");
  setBusy(true);
  els.stateStatus.textContent = "思考中";

  try {
    const response = await fetch(`./api/avatars/${state.currentAvatarId}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
    });
    if (!response.ok || !response.body) throw new Error("chat failed");

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split(/\n\n/);
      buffer = blocks.pop() || "";
      for (const block of blocks) {
        const parsed = parseSseBlock(block);
        if (!parsed) continue;
        if (parsed.event === "token") {
          avatarContent.textContent += parsed.data.content || "";
          scrollMessages();
        }
        if (parsed.event === "state") {
          state.currentLayers = parsed.data.layers || [];
          state.currentMemories = parsed.data.memories || [];
          renderState(state.currentLayers);
          renderMemories(state.currentMemories);
          els.avatarSummary.textContent = parsed.data.avatar.summary;
          els.stateStatus.textContent = "已更新";
        }
        if (parsed.event === "error") {
          avatarContent.textContent += `\n${parsed.data.message || "出错了"}`;
        }
      }
    }
  } catch {
    avatarContent.textContent += "\n这轮对话没有成功发出去。";
    els.stateStatus.textContent = "异常";
  } finally {
    setBusy(false);
    els.chatInput.focus();
  }
}

els.startCreateButton.addEventListener("click", () => {
  setView("create");
  els.avatarDescription.focus();
});
els.startSelectButton.addEventListener("click", openSelectView);
els.createBackButton.addEventListener("click", () => setView("home"));
els.selectBackButton.addEventListener("click", () => setView("home"));
els.switchAvatarButton.addEventListener("click", () => {
  resetWorkspace();
  setView("home");
});
els.avatarDescription.addEventListener("input", updateDescriptionCount);
els.createButton.addEventListener("click", createAvatar);
els.chatForm.addEventListener("submit", sendMessage);
els.chatInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    els.chatForm.requestSubmit();
  }
});

setView("home");
resetWorkspace();
updateDescriptionCount();
checkHealth();
loadAvatars().catch(() => {
  state.avatars = [];
});
