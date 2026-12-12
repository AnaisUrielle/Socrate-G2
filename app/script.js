const $ = (id) => document.getElementById(id);
let mode = "question";
let sessionId = null;

// Tabs: "Ask a question" shows the message box, "Drop code" shows the code and test boxes.
document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    mode = tab.dataset.mode;
    document
      .querySelectorAll(".tab")
      .forEach((t) => t.classList.toggle("active", t === tab));
    $("pane-question").hidden = mode !== "question";
    $("pane-code").hidden = mode !== "code";
  });
});

function addMessage(role, text, asCode) {
  const div = document.createElement("div");
  div.className = "msg " + role;
  if (asCode) {
    const pre = document.createElement("pre");
    pre.textContent = text;
    div.appendChild(pre);
  } else {
    div.textContent = text;
  }
  $("thread").appendChild(div);
  div.scrollIntoView({ behavior: "smooth", block: "end" });
  return div;
}

function showHomeError(text) {
  $("home-error").textContent = text;
  $("home-error").hidden = !text;
}

function setBusy(busy) {
  $("ask").disabled = busy;
  $("send").disabled = busy;
}

function errorText(status, detail) {
  if (status === 404) return "This session has expired. Start a new question.";
  if (status === 422)
    return (
      "Your message could not be sent: " +
      (typeof detail === "string" ? detail : "check the fields and try again.")
    );
  if (status === 429 || status === 502 || status === 504)
    return "Socra is busy right now. Wait a moment and send your message again.";
  return "Something went wrong. Try again.";
}

// POST /chat. Start a session with message + code + tests, then continue with session_id + message.
async function callChat(payload) {
  let res;
  try {
    res = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  } catch (err) {
    throw new Error(
      "Cannot reach the server. Check your connection and try again.",
    );
  }
  let data = {};
  try {
    data = await res.json();
  } catch (err) {
    /* no JSON body */
  }
  if (!res.ok) {
    const error = new Error(errorText(res.status, data.detail));
    error.status = res.status;
    throw error;
  }
  return data;
}

async function send(payload) {
  const pending = addMessage("socra pending", "Socra is thinking...");
  setBusy(true);
  try {
    const data = await callChat(payload);
    sessionId = data.session_id;
    pending.className = "msg socra";
    pending.textContent = data.turn.reply;
    const meta = document.createElement("small");
    meta.className = "meta";
    meta.textContent = "Hint level " + data.turn.hint_level;
    pending.appendChild(meta);
  } catch (err) {
    pending.className = "msg error";
    pending.textContent = err.message;
    if (err.status === 404) sessionId = null;
  } finally {
    setBusy(false);
  }
}

$("ask").addEventListener("click", () => {
  const message = $("input").value.trim() || "Why does this not work?";
  const code = $("code").value.trim();
  const tests = $("tests").value.trim();
  if (!code || !tests) {
    showHomeError('Add your code and the failing test in the "Drop code" tab.');
    return;
  }
  showHomeError("");
  sessionId = null;
  $("home").hidden = true;
  $("chat").hidden = false;
  addMessage("student", message, false);
  addMessage("student", code, true);
  send({ message, code, tests });
});

$("send").addEventListener("click", () => {
  const text = $("reply").value.trim();
  if (!text) return;
  if (!sessionId) {
    addMessage("error", "This session has expired. Start a new question.");
    return;
  }
  $("reply").value = "";
  addMessage("student", text, false);
  send({ session_id: sessionId, message: text });
});

$("reply").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) $("send").click();
});

$("restart").addEventListener("click", () => {
  sessionId = null;
  $("thread").innerHTML = "";
  ["input", "code", "tests", "reply"].forEach((id) => {
    $(id).value = "";
  });
  $("chat").hidden = true;
  $("home").hidden = false;
});
