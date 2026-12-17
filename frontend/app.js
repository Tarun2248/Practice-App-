const API_BASE =
  window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1"
    ? ""
    : "https://practice-app-1-a58r.onrender.com";

const state = {
  users: [],
  userId: null,
  activeSubject: null,
  activeChapter: null,
  currentQ: null,
  selectedOpt: null,
  offset: 0,
  sessionScore: 0,
  stopwatchSec: 0,
  stopwatchTimer: null,
  mock: null,
  mockIdx: 0,
  mockAnswers: {},
  mockTimer: null,
  mockRemainingSec: 0,
  recognition: null,
};

const esc = (s) =>
  String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");

function renderMath(el) {
  if (window.renderMathInElement && el) {
    renderMathInElement(el, {
      delimiters: [
        { left: "$$", right: "$$", display: true },
        { left: "$", right: "$", display: false },
      ],
      throwOnError: false,
    });
  }
}

async function api(path, opts = {}) {
  const res = await fetch(`${API_BASE}${path}`, opts);
  if (!res.ok) {
    const err = await res.text();
    throw new Error(err || `HTTP ${res.status}`);
  }
  return res.json();
}

function toggleTheme() {
  const isLight = document.documentElement.classList.toggle("light");
  localStorage.setItem("theme", isLight ? "light" : "dark");
  document.getElementById("themeBtn").textContent = isLight ? "🌙" : "☀️";
}

function switchView(name) {
  document.querySelectorAll(".view-section").forEach((el) => el.classList.add("hidden"));
  document.getElementById(`view-${name}`).classList.remove("hidden");
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.classList.toggle("nav-active", btn.dataset.tab === name);
  });
  if (name === "history") loadTrackerView();
  if (name === "ai") loadChatHistory();
  if (name === "owner") loadOwnerView();
}

async function initApp() {
  if (localStorage.getItem("theme") === "light") toggleTheme();
  let users = await api("/users");
  if (!users.length) {
    await api("/users", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: "Aspirant", daily_goal: 30 }),
    });
    users = await api("/users");
  }
  state.users = users;
  const saved = Number(localStorage.getItem("userId"));
  state.userId = users.some((u) => u.id === saved) ? saved : users[0].id;
  renderUserSelect();
  await Promise.all([loadSubjects(), refreshGoalPill()]);
}

function renderUserSelect() {
  const sel = document.getElementById("userSelect");
  sel.innerHTML = state.users
    .map((u) => `<option value="${u.id}" ${u.id === state.userId ? "selected" : ""}>${esc(u.name)}</option>`)
    .join("");
}

async function onUserChange() {
  state.userId = Number(document.getElementById("userSelect").value);
  localStorage.setItem("userId", String(state.userId));
  await refreshGoalPill();
  if (state.activeSubject) openSubject(state.activeSubject);
}

async function promptNewUser() {
  const name = prompt("Enter friend's profile name:");
  if (!name || !name.trim()) return;
  const u = await api("/users", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name: name.trim(), daily_goal: 30 }),
  });
  state.users = await api("/users");
  state.userId = u.id;
  localStorage.setItem("userId", String(u.id));
  renderUserSelect();
  await refreshGoalPill();
}

async function refreshGoalPill() {
  if (!state.userId) return;
  const s = await api(`/tracker/summary?user_id=${state.userId}`);
  document.getElementById("goalPill").textContent = `Goal: ${s.today_attempts}/${s.daily_goal}`;
}

async function loadSubjects() {
  const subjects = await api("/subjects");
  const colors = { biology: "badge-biology", chemistry: "badge-chemistry", physics: "badge-physics" };
  document.getElementById("subjectPicker").innerHTML = subjects
    .map(
      (s) => `
    <div onclick="openSubject('${s.subject}')" class="surface-card rounded-xl p-5 cursor-pointer hover:border-[var(--gold)] transition">
      <div class="flex items-center justify-between mb-3">
        <span class="px-2.5 py-0.5 rounded-full text-xs font-bold uppercase ${colors[s.subject] || ""}">${s.subject}</span>
        <span class="text-xs text-muted">${s.total_chapters} Chapters</span>
      </div>
      <div class="text-2xl font-bold mb-1">${s.ingested_questions.toLocaleString()} <span class="text-xs font-normal text-muted">/ ${s.expected_questions.toLocaleString()} Qs</span></div>
      <p class="text-xs text-muted">Click to browse chapters & practice 1-by-1</p>
    </div>`
    )
    .join("");
}

async function openSubject(subject) {
  state.activeSubject = subject;
  document.getElementById("subjectPicker").classList.add("hidden");
  document.getElementById("practiceRunner").classList.add("hidden");
  document.getElementById("chapterPanel").classList.remove("hidden");
  document.getElementById("chapterPanelTitle").textContent = `${subject.toUpperCase()} Chapters`;

  const chapters = await api(`/chapters?subject=${subject}&user_id=${state.userId}`);
  document.getElementById("chapterList").innerHTML = chapters
    .map(
      (c) => `
    <button onclick="startChapter(${c.id}, '${esc(c.chapter_name)}')" ${c.ingested_questions === 0 ? "disabled" : ""}
      class="surface-subtle rounded-xl p-3.5 text-left hover:border-[var(--gold)] disabled:opacity-40 transition">
      <div class="flex items-center justify-between text-xs text-muted mb-1">
        <span>Class ${c.class_level} · Ch ${c.chapter_num}</span>
        <span class="accent-sage font-semibold">${c.accuracy ?? 0}% Acc</span>
      </div>
      <div class="font-semibold text-sm mb-1 line-clamp-1">${esc(c.chapter_name)}</div>
      <div class="text-xs text-muted">${c.ingested_questions} Qs · Attempted ${c.attempted ?? 0}</div>
    </button>`
    )
    .join("");
}

function closeChapters() {
  document.getElementById("chapterPanel").classList.add("hidden");
  document.getElementById("subjectPicker").classList.remove("hidden");
}

function startChapter(chId, chName) {
  state.activeChapter = { id: chId, name: chName };
  state.offset = 0;
  state.sessionScore = 0;
  document.getElementById("sessionScore").textContent = "0";
  document.getElementById("chapterPanel").classList.add("hidden");
  document.getElementById("practiceRunner").classList.remove("hidden");
  loadNextQuestion();
}

function exitPractice() {
  clearInterval(state.stopwatchTimer);
  document.getElementById("practiceRunner").classList.add("hidden");
  document.getElementById("chapterPanel").classList.remove("hidden");
}

function startStopwatch() {
  clearInterval(state.stopwatchTimer);
  state.stopwatchSec = 0;
  const el = document.getElementById("stopwatch");
  el.textContent = "00:00";
  state.stopwatchTimer = setInterval(() => {
    state.stopwatchSec += 1;
    const m = String(Math.floor(state.stopwatchSec / 60)).padStart(2, "0");
    const s = String(state.stopwatchSec % 60).padStart(2, "0");
    el.textContent = `${m}:${s}`;
  }, 1000);
}

async function loadNextQuestion() {
  const mode = document.getElementById("practiceMode").value;
  const data = await api(`/pyq/next?user_id=${state.userId}&chapter_id=${state.activeChapter.id}&mode=${mode}&offset=${state.offset}`);
  document.getElementById("qFeedback").classList.add("hidden");
  document.getElementById("sideAiBox").classList.add("hidden");
  document.getElementById("checkBtn").classList.remove("hidden");
  document.getElementById("nextBtn").classList.add("hidden");
  state.selectedOpt = null;

  if (data.done || !data.question) {
    clearInterval(state.stopwatchTimer);
    document.getElementById("qStem").innerHTML = `<div class="py-8 text-center text-muted">No more questions in <b>${esc(mode)}</b> mode for this chapter!</div>`;
    document.getElementById("qOptions").innerHTML = "";
    document.getElementById("qScanWrap").classList.add("hidden");
    return;
  }

  const q = data.question;
  state.currentQ = q;
  if (mode === "all") state.offset += 1;

  const badge = document.getElementById("qBadge");
  badge.className = `px-2.5 py-0.5 rounded-full text-xs font-semibold badge-${q.subject}`;
  badge.textContent = `${q.subject.toUpperCase()} · Q${q.question_num}`;
  document.getElementById("qChapterLabel").textContent = q.chapter_name;
  document.getElementById("qYearBadge").textContent = q.year || "PYQ";
  document.getElementById("bookmarkBtn").textContent = "☆ Bookmark";

  const stemEl = document.getElementById("qStem");
  stemEl.innerHTML = esc(q.question_text);
  renderMath(stemEl);

  const scanWrap = document.getElementById("qScanWrap");
  const scanImg = document.getElementById("qScanImg");
  if (q.image_path) {
    scanWrap.classList.remove("hidden");
    scanImg.classList.add("hidden");
    scanImg.src = `${API_BASE}/pages/${q.image_path}`;
  } else {
    scanWrap.classList.add("hidden");
  }

  const opts = [q.option_a, q.option_b, q.option_c, q.option_d];
  const optsEl = document.getElementById("qOptions");
  optsEl.innerHTML = opts
    .map(
      (txt, i) => `
    <button type="button" onclick="selectOption(${i + 1})" id="opt-${i + 1}" class="opt-btn w-full text-left px-4 py-3 rounded-xl text-sm flex gap-3 items-start">
      <span class="font-bold accent-gold">(${i + 1})</span>
      <span class="flex-1">${esc(txt || "[See Original Page Scan]")}</span>
    </button>`
    )
    .join("");
  renderMath(optsEl);
  startStopwatch();
}

function toggleScanPreview() {
  document.getElementById("qScanImg").classList.toggle("hidden");
}

function selectOption(num) {
  state.selectedOpt = num;
  for (let i = 1; i <= 4; i++) {
    document.getElementById(`opt-${i}`)?.classList.toggle("opt-selected", i === num);
  }
}

async function submitAnswer(isSkip = false) {
  if (!state.currentQ) return;
  if (!isSkip && !state.selectedOpt) {
    alert("Select an option (1-4) or click Skip.");
    return;
  }
  clearInterval(state.stopwatchTimer);
  const res = await api("/pyq/submit", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      user_id: state.userId,
      question_id: state.currentQ.id,
      selected_option: isSkip ? null : state.selectedOpt,
      time_spent_sec: state.stopwatchSec,
    }),
  });

  state.sessionScore += res.marks_awarded;
  document.getElementById("sessionScore").textContent = String(state.sessionScore);
  await refreshGoalPill();

  for (let i = 1; i <= 4; i++) {
    const btn = document.getElementById(`opt-${i}`);
    if (!btn) continue;
    btn.disabled = true;
    if (i === res.correct_option) btn.classList.add("opt-correct");
    else if (!isSkip && i === state.selectedOpt) btn.classList.add("opt-wrong");
  }

  const fb = document.getElementById("qFeedback");
  const label = isSkip ? "Skipped (0)" : res.is_correct ? "Correct! (+4)" : `Wrong (-1) · Official Answer: (${res.correct_option || "Check Scan"})`;
  fb.innerHTML = `<div class="font-bold text-sm mb-1">${label}</div><div class="text-xs leading-relaxed">${esc(res.explanation || "No text explanation parsed—toggle Original Page Scan above if needed.")}</div>`;
  fb.classList.remove("hidden");
  renderMath(fb);

  document.getElementById("checkBtn").classList.add("hidden");
  document.getElementById("nextBtn").classList.remove("hidden");
}

function skipQuestion() {
  submitAnswer(true);
}

async function toggleCurrentBookmark() {
  if (!state.currentQ) return;
  const res = await api("/pyq/bookmark", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ user_id: state.userId, question_id: state.currentQ.id }),
  });
  document.getElementById("bookmarkBtn").textContent = res.bookmarked ? "★ Bookmarked" : "☆ Bookmark";
}

async function openQuestionDoubt() {
  if (!state.currentQ) return;
  const box = document.getElementById("sideAiBox");
  box.classList.remove("hidden");
  box.textContent = "Thinking via Groq...";
  const res = await api("/ai/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ user_id: state.userId, question_id: state.currentQ.id, doubt: "Explain this question step by step." }),
  });
  box.innerHTML = `<div class="font-bold mb-1 accent-gold">Route: ${esc(res.route)}</div><div>${esc(res.reply)}</div>`;
  renderMath(box);
}

async function loadChapterCheatsheet() {
  if (!state.activeChapter) return;
  const box = document.getElementById("sideAiBox");
  box.classList.remove("hidden");
  box.textContent = "Generating chapter cheat-sheet...";
  const res = await api(`/ai/cheatsheet?chapter_id=${state.activeChapter.id}`, { method: "POST" });
  box.innerHTML = `<div class="font-bold mb-1 accent-sage">Chapter Cheat-Sheet</div><div>${esc(res.cheatsheet)}</div>`;
  renderMath(box);
}

// --- MOCK TEST ---
async function startMockTest() {
  const subject = document.getElementById("mockSubject").value;
  const count = Number(document.getElementById("mockCount").value) || 10;
  const mins = Number(document.getElementById("mockMinutes").value) || 15;
  const mt = await api("/mock-test/create", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      user_id: state.userId,
      title: `NEET ${subject.toUpperCase()} Mock`,
      subject_filter: subject,
      num_questions: count,
      duration_sec: mins * 60,
    }),
  });
  state.mock = mt;
  state.mockIdx = 0;
  state.mockAnswers = {};
  state.mockRemainingSec = mins * 60;
  document.getElementById("mockSetup").classList.add("hidden");
  document.getElementById("mockResult").classList.add("hidden");
  document.getElementById("mockRunner").classList.remove("hidden");
  renderMockQuestion();
  clearInterval(state.mockTimer);
  state.mockTimer = setInterval(() => {
    state.mockRemainingSec -= 1;
    const m = String(Math.max(0, Math.floor(state.mockRemainingSec / 60))).padStart(2, "0");
    const s = String(Math.max(0, state.mockRemainingSec % 60)).padStart(2, "0");
    document.getElementById("mockTimer").textContent = `${m}:${s}`;
    if (state.mockRemainingSec <= 0) finishMockTestUI();
  }, 1000);
}

function renderMockQuestion() {
  const qs = state.mock.questions;
  const q = qs[state.mockIdx];
  document.getElementById("mockProgressLabel").textContent = `Q ${state.mockIdx + 1} / ${qs.length} · ${q.subject.toUpperCase()}`;
  const stem = document.getElementById("mockStem");
  stem.innerHTML = esc(q.question_text);
  renderMath(stem);

  const chosen = state.mockAnswers[q.id] || null;
  const opts = [q.option_a, q.option_b, q.option_c, q.option_d];
  const optsEl = document.getElementById("mockOptions");
  optsEl.innerHTML = opts
    .map(
      (txt, i) => `
    <button type="button" onclick="chooseMockOpt(${q.id}, ${i + 1})" class="opt-btn w-full text-left px-4 py-3 rounded-xl text-sm flex gap-3 ${chosen === i + 1 ? "opt-selected" : ""}">
      <span class="font-bold accent-gold">(${i + 1})</span><span>${esc(txt || "[See Page Scan]")}</span>
    </button>`
    )
    .join("");
  renderMath(optsEl);

  document.getElementById("mockPalette").innerHTML = qs
    .map(
      (item, idx) => `
    <button onclick="jumpMock(${idx})" class="py-1.5 rounded text-xs font-bold ${idx === state.mockIdx ? "bg-gold" : state.mockAnswers[item.id] ? "bg-sage" : "surface-subtle"}">${idx + 1}</button>`
    )
    .join("");
}

function chooseMockOpt(qid, opt) {
  state.mockAnswers[qid] = opt;
  renderMockQuestion();
}
function jumpMock(idx) {
  state.mockIdx = idx;
  renderMockQuestion();
}
function prevMockQ() {
  if (state.mockIdx > 0) {
    state.mockIdx -= 1;
    renderMockQuestion();
  }
}
function nextMockQ() {
  if (state.mockIdx < state.mock.questions.length - 1) {
    state.mockIdx += 1;
    renderMockQuestion();
  }
}

async function finishMockTestUI() {
  clearInterval(state.mockTimer);
  for (const q of state.mock.questions) {
    await api("/pyq/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        user_id: state.userId,
        question_id: q.id,
        selected_option: state.mockAnswers[q.id] || null,
        time_spent_sec: 0,
        mock_test_id: state.mock.mock_test_id,
      }),
    });
  }
  const res = await api(`/mock-test/${state.mock.mock_test_id}/finish`, { method: "POST" });
  await refreshGoalPill();
  document.getElementById("mockRunner").classList.add("hidden");
  const r = document.getElementById("mockResult");
  r.classList.remove("hidden");
  r.innerHTML = `
    <h2 class="text-2xl font-bold">Mock Test Scorecard</h2>
    <div class="text-4xl font-extrabold accent-gold">${res.total_score} / ${res.max_score}</div>
    <p class="text-sm text-muted">Correct: ${res.correct} · Attempted: ${res.attempted}</p>
    <button onclick="resetMockUI()" class="bg-sage px-5 py-2 rounded-lg text-sm font-bold">Take Another Mock</button>`;
}

function resetMockUI() {
  document.getElementById("mockResult").classList.add("hidden");
  document.getElementById("mockSetup").classList.remove("hidden");
}

// --- HISTORY & TRACKER ---
async function loadTrackerView() {
  const subj = document.getElementById("histSubject").value;
  const status = document.getElementById("histStatus").value;
  const [summary, history, weak, lb] = await Promise.all([
    api(`/tracker/summary?user_id=${state.userId}`),
    api(`/tracker/history?user_id=${state.userId}&subject=${subj}&status=${status}&limit=40`),
    api(`/tracker/weak-chapters?user_id=${state.userId}`),
    api("/tracker/leaderboard"),
  ]);

  document.getElementById("trackerCards").innerHTML = [
    ["Total Attempts", summary.total_attempts],
    ["Accuracy", `${summary.accuracy_pct}%`],
    ["NEET Marks", summary.total_marks],
    ["Daily Goal", `${summary.today_attempts}/${summary.daily_goal}`],
  ]
    .map(
      ([lbl, val]) => `
    <div class="surface-card rounded-xl p-4">
      <div class="text-xs text-muted mb-1">${lbl}</div>
      <div class="text-2xl font-bold accent-gold">${val}</div>
    </div>`
    )
    .join("");

  document.getElementById("historyList").innerHTML = history.length
    ? history
        .map(
          (h) => `
      <div class="surface-subtle rounded-lg p-3 text-xs flex items-center justify-between gap-3">
        <div>
          <span class="font-bold uppercase">${h.subject}</span> · ${esc(h.chapter_name)} Q${h.question_num}
          <div class="text-muted line-clamp-1 mt-0.5">${esc(h.question_text)}</div>
        </div>
        <div class="text-right shrink-0">
          <div class="font-bold ${h.marks_awarded > 0 ? "accent-sage" : h.marks_awarded < 0 ? "text-red-400" : "text-muted"}">${h.marks_awarded >= 0 ? "+" : ""}${h.marks_awarded}</div>
          <div class="text-muted">${h.time_spent_sec}s</div>
        </div>
      </div>`
        )
        .join("")
    : '<div class="text-xs text-muted">No attempts yet.</div>';

  document.getElementById("weakList").innerHTML = weak.length
    ? weak.map((w) => `<div class="surface-subtle p-2.5 rounded-lg flex justify-between"><span>${esc(w.chapter_name)}</span><span class="text-red-400 font-bold">${w.accuracy_pct}%</span></div>`).join("")
    : '<div class="text-muted">No weak chapters flagged yet.</div>';

  document.getElementById("leaderboardList").innerHTML = lb
    .map(
      (u, idx) => `
    <div class="surface-subtle p-2.5 rounded-lg flex justify-between text-xs">
      <span>#${idx + 1} <b>${esc(u.name)}</b></span>
      <span class="accent-gold font-bold">${u.total_marks} pts (${u.total_correct}/${u.total_attempts})</span>
    </div>`
    )
    .join("");
}

// --- 4-PATH AI & FREE VOICE CHAT ---
async function loadChatHistory() {
  const msgs = await api(`/ai/chat/history?user_id=${state.userId}&limit=30`);
  const box = document.getElementById("chatMessages");
  box.innerHTML = msgs.map((m) => renderChatBubble(m.role, m.message_text, m.route)).join("");
  box.scrollTop = box.scrollHeight;
  renderMath(box);
}

function renderChatBubble(role, text, route) {
  const isUser = role === "user";
  return `
    <div class="flex ${isUser ? "justify-end" : "justify-start"}">
      <div class="max-w-[82%] rounded-xl px-4 py-2.5 text-sm ${isUser ? "bg-gold font-medium" : "surface-subtle"}">
        ${!isUser && route ? `<div class="text-[10px] uppercase font-bold mb-1 opacity-75">route: ${esc(route)}</div>` : ""}
        <div class="whitespace-pre-wrap">${esc(text)}</div>
      </div>
    </div>`;
}

async function sendChat(e) {
  e.preventDefault();
  const inp = document.getElementById("chatInput");
  const msg = inp.value.trim();
  if (!msg) return;
  inp.value = "";

  const box = document.getElementById("chatMessages");
  box.insertAdjacentHTML("beforeend", renderChatBubble("user", msg));
  box.scrollTop = box.scrollHeight;

  const res = await api("/ai/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ user_id: state.userId, message: msg }),
  });

  const badge = document.getElementById("aiRouteBadge");
  badge.className = `px-2.5 py-0.5 rounded-full text-xs font-semibold badge-${res.route}`;
  badge.textContent = `route: ${res.route}`;

  box.insertAdjacentHTML("beforeend", renderChatBubble("assistant", res.reply, res.route));
  box.scrollTop = box.scrollHeight;
  renderMath(box);

  if (document.getElementById("autoSpeakToggle").checked && "speechSynthesis" in window) {
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(new SpeechSynthesisUtterance(res.reply));
  }
}

function toggleVoiceInput() {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRec) {
    alert("Browser SpeechRecognition not supported here. Use Chrome/Edge or type your question.");
    return;
  }
  const btn = document.getElementById("micBtn");
  if (state.recognition) {
    state.recognition.stop();
    state.recognition = null;
    btn.textContent = "🎤";
    return;
  }
  const rec = new SpeechRec();
  rec.lang = "en-IN";
  rec.interimResults = false;
  rec.onresult = (ev) => {
    document.getElementById("chatInput").value = ev.results[0][0].transcript;
    btn.textContent = "🎤";
    state.recognition = null;
  };
  rec.onerror = () => {
    btn.textContent = "🎤";
    state.recognition = null;
  };
  rec.onend = () => {
    btn.textContent = "🎤";
    state.recognition = null;
  };
  state.recognition = rec;
  btn.textContent = "🔴";
  rec.start();
}

// --- OWNER ACTIVITY MONITOR ---
async function submitOwnerLogin(e) {
  e.preventDefault();
  const errEl = document.getElementById("ownerLoginErr");
  errEl.classList.add("hidden");
  const owner_id = document.getElementById("ownerIdInput").value.trim();
  const password = document.getElementById("ownerPassInput").value;
  try {
    const res = await api("/owner/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ owner_id, password }),
    });
    sessionStorage.setItem("ownerToken", res.token);
    document.getElementById("ownerPassInput").value = "";
    await loadOwnerView();
  } catch (err) {
    errEl.textContent = "Invalid Owner ID or Password.";
    errEl.classList.remove("hidden");
  }
}

function logoutOwner() {
  sessionStorage.removeItem("ownerToken");
  document.getElementById("ownerDashboard").classList.add("hidden");
  document.getElementById("ownerLoginCard").classList.remove("hidden");
}

async function loadOwnerView() {
  const token = sessionStorage.getItem("ownerToken");
  if (!token) {
    document.getElementById("ownerDashboard").classList.add("hidden");
    document.getElementById("ownerLoginCard").classList.remove("hidden");
    return;
  }
  let data;
  try {
    data = await api("/owner/overview", { headers: { "X-Owner-Token": token } });
  } catch {
    logoutOwner();
    return;
  }
  document.getElementById("ownerLoginCard").classList.add("hidden");
  document.getElementById("ownerDashboard").classList.remove("hidden");
  const statusColor = {
    "Active Today": "badge-biology",
    Idle: "badge-chemistry",
    "Not Started": "badge-chitchat",
  };
  document.getElementById("ownerUsersGrid").innerHTML = data.users
    .map(
      (u) => `
    <div class="surface-card rounded-xl p-4 space-y-2">
      <div class="flex items-center justify-between">
        <span class="font-bold text-base">${esc(u.name)}</span>
        <span class="px-2.5 py-0.5 rounded-full text-xs font-semibold ${statusColor[u.status] || ""}">${u.status}</span>
      </div>
      <div class="grid grid-cols-3 gap-2 text-xs pt-1">
        <div class="surface-subtle p-2 rounded">Today<div class="font-bold accent-gold">${u.today_attempts}/${u.daily_goal}</div></div>
        <div class="surface-subtle p-2 rounded">Accuracy<div class="font-bold accent-sage">${u.accuracy_pct}%</div></div>
        <div class="surface-subtle p-2 rounded">Marks<div class="font-bold">${u.total_marks}</div></div>
      </div>
      <div class="text-[11px] text-muted">Total: ${u.total_attempts} Qs · Mocks: ${u.mock_tests_count} · Avg: ${u.avg_time_sec}s</div>
    </div>`
    )
    .join("");

  document.getElementById("ownerRecentFeed").innerHTML = data.recent_activity.length
    ? data.recent_activity
        .map(
          (r) => `
      <div class="surface-subtle p-2.5 rounded-lg flex justify-between">
        <span><b>${esc(r.user_name)}</b> · ${r.subject.toUpperCase()} · ${esc(r.chapter_name)} Q${r.question_num}</span>
        <span class="font-bold ${r.marks_awarded > 0 ? "accent-sage" : r.marks_awarded < 0 ? "text-red-400" : "text-muted"}">${r.marks_awarded >= 0 ? "+" : ""}${r.marks_awarded} (${r.time_spent_sec}s)</span>
      </div>`
        )
        .join("")
    : '<div class="text-muted">No global activity yet.</div>';
}

initApp();
