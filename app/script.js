const $ = (id) => document.getElementById(id);
let mode = "question";

// Tabs: "Drop code" switches the box to a monospace font.
document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    mode = tab.dataset.mode;
    document
      .querySelectorAll(".tab")
      .forEach((t) => t.classList.toggle("active", t === tab));
    $("input").classList.toggle("code", mode === "code");
    $("input").placeholder =
      mode === "code"
        ? "Paste your failing code here"
        : "Type your question, or paste or drop your failing code here";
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
}

// T10: call /chat here (follow the contract) and add the reply with addMessage('socra', reply).
function send(text, asCode) {
  if (!text.trim()) return;
  addMessage("student", text, asCode);
}

$("ask").addEventListener("click", () => {
  const text = $("input").value;
  if (!text.trim()) return;
  $("home").hidden = true;
  $("chat").hidden = false;
  send(text, mode === "code");
  $("input").value = "";
});

$("send").addEventListener("click", () => {
  const text = $("reply").value;
  $("reply").value = "";
  send(text, false);
});

$("reply").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) $("send").click();
});

$("restart").addEventListener("click", () => {
  $("thread").innerHTML = "";
  $("chat").hidden = true;
  $("home").hidden = false;
});
