// 로컬 테스트 시 http://127.0.0.1:8000 사용, Vercel 배포 후 Render URL로 변경
const API_BASE_URL = window.API_BASE_URL || "https://samsung-ai-assistant.onrender.com";

let currentConversationId = null;

// 초기화
document.addEventListener("DOMContentLoaded", () => {
  checkServer();
  loadSummary();
  loadDataList();
  loadConversations();
});

async function checkServer() {
  const badge = document.getElementById("serverStatus");
  try {
    const res = await fetch(`${API_BASE_URL}/`);
    if (res.ok) {
      badge.textContent = "🟢 백엔드 연결됨";
      badge.style.color = "#4ade80";
    }
  } catch {
    badge.textContent = "🔴 서버 응답 대기/오류";
    badge.style.color = "#f87171";
  }
}

// 1. 데이터 요약 로드
async function loadSummary() {
  try {
    const res = await fetch(`${API_BASE_URL}/api/data/summary`);
    const data = await res.json();
    document.getElementById("sumPeriod").textContent = data.period;
    document.getElementById("sumCount").textContent = `${data.count}건`;
    document.getElementById("sumAvgLatest").textContent =
      `${Number(data.metrics.average).toLocaleString()}원 / ${Number(data.metrics.latest || 0).toLocaleString()}원`;
    document.getElementById("sumMaxMin").textContent =
      `${Number(data.metrics.max).toLocaleString()}원 / ${Number(data.metrics.min).toLocaleString()}원`;
    document.getElementById("sumTrend").textContent = data.trend;
  } catch (err) {
    console.error("요약 조회 실패:", err);
  }
}

// 2. 데이터 목록 로드
async function loadDataList() {
  try {
    const res = await fetch(`${API_BASE_URL}/api/data?limit=50`);
    const items = await res.json();
    const tbody = document.getElementById("dataTableBody");
    tbody.innerHTML = "";
    items.forEach((item) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${item.date}</td>
        <td>${Number(item.value).toLocaleString()}</td>
        <td>${item.memo || ""}</td>
        <td>
          <button class="action-btn" onclick="startEdit('${item.id}', '${item.date}', ${item.value}, '${(item.memo || "").replace(/'/g, "")}')">수정</button>
          <button class="action-btn del" onclick="deleteItem('${item.id}')">삭제</button>
        </td>
      `;
      tbody.appendChild(tr);
    });
  } catch (err) {
    console.error("목록 조회 실패:", err);
  }
}

// 데이터 추가 / 수정
document.getElementById("dataForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const editId = document.getElementById("editId").value;
  const payload = {
    date: document.getElementById("dataDate").value,
    value: Number(document.getElementById("dataValue").value),
    memo: document.getElementById("dataMemo").value,
  };

  if (editId) {
    await fetch(`${API_BASE_URL}/api/data/${editId}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  } else {
    await fetch(`${API_BASE_URL}/api/data`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  resetForm();
  loadDataList();
  loadSummary();
});

function startEdit(id, date, value, memo) {
  document.getElementById("editId").value = id;
  document.getElementById("dataDate").value = date;
  document.getElementById("dataValue").value = value;
  document.getElementById("dataMemo").value = memo;
  document.getElementById("saveDataBtn").textContent = "수정 저장";
  document.getElementById("cancelEditBtn").classList.remove("hidden");
}

function resetForm() {
  document.getElementById("editId").value = "";
  document.getElementById("dataForm").reset();
  document.getElementById("saveDataBtn").textContent = "추가";
  document.getElementById("cancelEditBtn").classList.add("hidden");
}

document.getElementById("cancelEditBtn").addEventListener("click", resetForm);

async function deleteItem(id) {
  if (!confirm("이 데이터를 삭제하시겠습니까?")) return;
  await fetch(`${API_BASE_URL}/api/data/${id}`, { method: "DELETE" });
  loadDataList();
  loadSummary();
}

// 3. 대화 기록 목록 및 불러오기
async function loadConversations() {
  try {
    const res = await fetch(`${API_BASE_URL}/api/conversations`);
    const list = await res.json();
    const ul = document.getElementById("convList");
    ul.innerHTML = "";
    if (!list.length) {
      ul.innerHTML = `<li class="empty-msg">저장된 대화가 없습니다.</li>`;
      return;
    }
    list.forEach((c) => {
      const li = document.createElement("li");
      li.className = `conv-item ${c.id === currentConversationId ? "active" : ""}`;
      li.innerHTML = `
        <span class="conv-title">${c.title}</span>
        <button class="del-conv" title="삭제">✕</button>
      `;
      li.querySelector(".conv-title").addEventListener("click", () => openConversation(c.id, c.title));
      li.querySelector(".del-conv").addEventListener("click", async (e) => {
        e.stopPropagation();
        await fetch(`${API_BASE_URL}/api/conversations/${c.id}`, { method: "DELETE" });
        if (currentConversationId === c.id) startNewChat();
        loadConversations();
      });
      ul.appendChild(li);
    });
  } catch (err) {
    console.error("대화 목록 로드 실패:", err);
  }
}

async function openConversation(convId, title) {
  const res = await fetch(`${API_BASE_URL}/api/conversations/${convId}`);
  const data = await res.json();
  currentConversationId = convId;
  document.getElementById("currentConvTag").textContent = title;

  const chatBox = document.getElementById("chatBox");
  chatBox.innerHTML = "";
  (data.messages || []).forEach((m) => appendMessage(m.role, m.content));
  loadConversations();
}

function startNewChat() {
  currentConversationId = null;
  document.getElementById("currentConvTag").textContent = "새 대화";
  document.getElementById("chatBox").innerHTML = `
    <div class="msg assistant">새 대화가 시작되었습니다. 삼성전자 시계열 데이터에 대해 질문해 보세요!</div>
  `;
  loadConversations();
}

document.getElementById("newChatBtn").addEventListener("click", startNewChat);

// 4. AI 채팅 전송
document.getElementById("chatForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const input = document.getElementById("chatInput");
  const message = input.value.trim();
  if (!message) return;

  appendMessage("user", message);
  input.value = "";

  const loading = document.getElementById("chatLoading");
  const sendBtn = document.getElementById("sendBtn");
  loading.classList.remove("hidden");
  sendBtn.disabled = true;

  try {
    const res = await fetch(`${API_BASE_URL}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, conversation_id: currentConversationId }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "서버 오류");

    currentConversationId = data.conversation_id;
    document.getElementById("currentConvTag").textContent = message.slice(0, 15);
    appendMessage("assistant", data.reply);
    loadConversations();
  } catch (err) {
    appendMessage("assistant", `⚠️ 오류가 발생했습니다: ${err.message}`);
  } finally {
    loading.classList.add("hidden");
    sendBtn.disabled = false;
  }
});

function appendMessage(role, text) {
  const chatBox = document.getElementById("chatBox");
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  div.textContent = text;
  chatBox.appendChild(div);
  chatBox.scrollTop = chatBox.scrollHeight;
}
