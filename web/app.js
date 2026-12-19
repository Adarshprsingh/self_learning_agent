const $ = (id) => document.getElementById(id);
const esc = (value) =>
  String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const routes = {
  home: ["Overview", "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z"],
  chat: ["Assistant", "M21 11a9 9 0 0 1-13 8l-5 2 2-5a9 9 0 1 1 16-5 M9 11h6"],
  tasks: ["Tasks", "M20 12v8H4V4h11 M9 10l3 3 9-10"],
  library: ["Library", "M3 4h5v16H3z M10 4h4v16h-4z M16 5l4-1 3 15-4 1z"],
  notes: ["Notes", "M5 3h14v13l-5 5H5z M14 21v-5h5 M9 8h6 M9 12h4"],
  cards: ["Flashcards", "M3 8h16v13H3z M6 4h16v13 M8 14h6"],
  calc: [
    "Calculator",
    "M5 2h14v20H5z M9 6h6 M9 11h.5 M14 11h.5 M9 15h.5 M14 15h.5 M9 18h.5 M14 18h.5",
  ],
  memory: [
    "Memory",
    "M12 6a4 4 0 0 0-8 2 5 5 0 0 0 0 8 4 4 0 0 0 8 2V6a4 4 0 0 1 8 2 5 5 0 0 1 0 8 4 4 0 0 1-8 2 M4 8l3 2 M20 16l-3-2",
  ],
};
const icon = (key) =>
  '<svg aria-hidden="true" width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"><path d="' +
  routes[key][1] +
  '"/></svg>';
let data,
  page,
  busy = false,
  timer,
  seconds = 1500,
  end = 0;
const action = (label, cmd, cls = "flat") =>
  `<button class="${cls}" data-cmd="${cmd}">${label}</button>`;
const empty = (text) => `<div class="empty">${text}</div>`;
const panel = (body) => `<section class="panel">${body}</section>`;
const field = (placeholder, tag = "input") =>
  tag === "input"
    ? `<input name="text" required maxlength="4000" aria-label="${placeholder}" placeholder="${placeholder}">`
    : `<textarea name="${tag}" required maxlength="4000" aria-label="${placeholder}" placeholder="${placeholder}"></textarea>`;
function form(cmd, fields, label, cls = "row") {
  return `<form class="${cls}" data-form="${cmd}">${fields}<button class="btn">${label}</button></form>`;
}
function notify(text) {
  $("notice").textContent = text;
  clearTimeout(timer);
  timer = setTimeout(() => ($("notice").textContent = ""), 6000);
}
async function api(path, body, method = body ? "POST" : "GET") {
  const response = await fetch("/api/" + path, {
    method,
    headers: { "Content-Type": "application/json", "X-Foxsan": "1" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw Error(
      typeof error.detail === "string"
        ? error.detail
        : "Request failed. Check the fields and server.",
    );
  }
  return response.json();
}
function tasks(limit) {
  const items = [...data.tasks].sort((a, b) => a.done - b.done).slice(0, limit);
  return (
    form("tasks", field("Add a study task"), "Add") +
    (items
      .map(
        (t) =>
          `<div class="entry row"><input aria-label="Toggle task" type="checkbox" data-cmd="tasks/${t.id}/toggle" ${t.done ? "checked" : ""}><span>${esc(t.text)}</span>${action("Delete", "tasks/" + t.id + "/delete")}</div>`,
      )
      .join("") || empty("Add your first task to start planning."))
  );
}
function home() {
  const due = data.cards.filter((c) => c.due <= data.today).length;
  const tiles = [
    ["notes", data.notes.length + " saved"],
    ["cards", due + " due for review"],
    ["calc", "Solve an expression"],
  ];
  return `<section class="hero"><small>Study workspace</small><h1>Ready to learn?</h1>
  <p>Plan your session, capture ideas and test your recall.</p>
  <a href="#${data.online ? "chat" : "tasks"}" class="btn">${data.online ? "Ask " + esc(data.name) : "Plan my session"} &nbsp; →</a></section>
  <h2>Quick tools</h2><div class="grid">${tiles.map(([k, desc]) => `<a class="tile" href="#${k}"><div class="icon">${icon(k)}</div><div><h3>${routes[k][0]}</h3><p>${desc}</p></div></a>`).join("")}</div>
  <div class="split">${panel('<div class="row"><h2>Study tasks</h2><a class="flat" href="#tasks">View all →</a></div>' + tasks(4))}
  ${panel('<div class="row"><h2>Focus timer</h2><span class="hint">25 min</span></div><div class="center"><div id="clock"></div>' + action(end ? "Pause" : "Start focus", "focus", "btn") + action("Reset", "reset") + "</div>")}</div>`;
}
function flashcards() {
  return (
    panel(
      form(
        "cards",
        field("Question") + field("Answer", "detail"),
        "Create flashcard",
        "stack",
      ),
    ) +
    '<div class="stack">' +
    (data.cards
      .slice()
      .sort((a, b) => a.due.localeCompare(b.due))
      .map((c) =>
        panel(
          '<div class="row"><small>' +
            (c.due <= data.today ? "Due now" : "Review " + esc(c.due)) +
            "</small>" +
            action("Delete", "cards/" + c.id + "/delete") +
            "</div><h3>" +
            esc(c.text) +
            "</h3>" +
            "<details><summary>Reveal answer</summary><pre>" +
            esc(c.detail) +
            "</pre>" +
            action("Again", "cards/" + c.id + "/again") +
            action("Got it", "cards/" + c.id + "/known", "btn") +
            "</details>",
        ),
      )
      .join("") || empty("Create a card to start reviewing.")) +
    "</div>"
  );
}
function notes() {
  return (
    panel(form("notes", field("Write a note", "text"), "Save note", "stack")) +
    '<div class="stack"><input id="search" type="search" placeholder="Search notes" aria-label="Search notes">' +
    (data.notes
      .map((n) =>
        panel(
          "<article><pre>" +
            esc(n.text) +
            "</pre>" +
            action("Delete", "notes/" + n.id + "/delete") +
            "</article>",
        ),
      )
      .join("") || empty("Your saved notes will appear here.")) +
    "</div>"
  );
}
function memory() {
  return (
    panel(
      "<p>" +
        data.memory +
        " retrieval · Facts and lessons are used as context in AI chat.</p>" +
        form("memory", field("A fact to remember"), "Save"),
    ) +
    ["facts", "lessons"]
      .map(
        (k) =>
          "<h2>" +
          (k === "facts" ? "Remembered facts" : "Lessons from feedback") +
          "</h2>" +
          panel(
            data[k]
              .map(
                ([id, text]) =>
                  '<div class="row entry"><span>' +
                  esc(text) +
                  "</span>" +
                  action(
                    "Forget",
                    "forget/" + k + "/" + encodeURIComponent(id),
                  ) +
                  "</div>",
              )
              .join("") || empty("No " + k + " saved yet."),
          ),
      )
      .join("")
  );
}
function library() {
  const files = data.documents
    .map(
      (d) =>
        '<div class="entry row"><span>' +
        esc(d.name) +
        "<p>" +
        d.parts +
        " passages</p></span>" +
        action("Delete", "library/" + d.id + "/delete") +
        "</div>",
    )
    .join("");
  return (
    '<p>Search your study materials locally or ask the Assistant with /docs followed by a topic.</p><div class="stack">' +
    panel(
      "<h3>Find a passage</h3>" +
        form("search", field("Search your documents"), "Search") +
        '<section id="hits" aria-live="polite"></section>',
    ) +
    panel(
      "<h3>Source files · " +
        data.documents.length +
        "</h3><p>TXT, Markdown, DOCX, saved HTML or text PDF · 5 MiB per file</p>" +
        form(
          "upload",
          '<input type="file" aria-label="Choose document" name="file" required accept=".txt,.md,.pdf,.docx,.html,.htm">',
          "Import",
        ) +
        files,
    ) +
    "<p>Only extracted text is stored. AI chat can send matching excerpts to Groq. Removing a file leaves earlier chat messages intact.</p></div>"
  );
}

function results(hits) {
  return (
    hits
      .map(
        (h) =>
          '<div class="entry"><h3>' +
          esc(h.name) +
          (h.page ? " · Page " + h.page : "") +
          " · §" +
          h.part +
          "</h3><pre>" +
          esc(h.body) +
          "</pre></div>",
      )
      .join("") || empty("No matching passages. Try a different term.")
  );
}

function assistant() {
  const turns = data.turns
    .slice()
    .reverse()
    .map((t) =>
      panel(
        "<small>You</small><pre>" +
          esc(t.text) +
          "</pre><small>" +
          esc(data.name) +
          "</small><pre>" +
          esc(t.detail) +
          "</pre>" +
          (t.trace ? "<p>Tools used · " + esc(t.trace) + "</p>" : "") +
          (data.online && !t.text.startsWith("/")
            ? "<details><summary>Teach a correction</summary>" +
              form("feedback/" + t.id, field("What should change?"), "Teach") +
              "</details>"
            : ""),
      ),
    )
    .join("");
  return (
    '<div class="row"><p>' +
    (data.online
      ? esc(data.model) + " · Last six AI exchanges used for context"
      : "Local commands · No API key required") +
    "</p>" +
    action("Clear chat", "clear") +
    "</div>" +
    '<div class="stack">' +
    '<details class="panel" ' +
    (!turns ? "open" : "") +
    "><summary>Local tool commands</summary><pre>/docs binary search\n/calc (18 + 12) * 2\n/task Review sorting algorithms\n/tasks\n/note Merge sort runs in O(n log n)\n/find sort\n/card HTTP stands for? | Hypertext Transfer Protocol\n/remember I study computer science</pre></details>" +
    turns +
    '<div id="composer" class="panel"><p>' +
    (data.online
      ? "AI messages and relevant memories go to Groq. The assistant can save study items."
      : "Use a slash command below. Set GROQ_API_KEY and restart for AI chat and feedback.") +
    "</p>" +
    form(
      "chat",
      field(data.online ? "Ask a question or enter a command" : "/calc 12 * 8"),
      "Send",
    ) +
    "</div></div>"
  );
}
function render() {
  page = Object.hasOwn(routes, location.hash.slice(1))
    ? location.hash.slice(1)
    : "home";
  document.querySelector("nav").innerHTML = Object.keys(routes)
    .map(
      (k, i) =>
        (i === 2 ? "<label>Study tools</label>" : "") +
        `<a class="${k === page ? "active" : ""}" href="#${k}">${icon(k)}${routes[k][0]}</a>`,
    )
    .join("");
  $("name").textContent = data.name;
  $("status").innerHTML =
    '<span class="dot"></span>' +
    (data.online ? "Groq configured" : "Local mode");
  $("crumb").textContent = routes[page][0];
  $("date").textContent = new Date().toLocaleDateString("en-US", {
    weekday: "long",
    month: "long",
    day: "numeric",
  });
  const views = {
    home,
    chat: assistant,
    tasks: () => panel(tasks()),
    library,
    notes,
    cards: flashcards,
    memory,
    calc: () =>
      panel(
        "<p>Use +, − (typed as -), *, /, % and parentheses.</p>" +
          form("calculate", field("Example: (45 + 15) / 3"), "Solve") +
          '<h2 id="result" aria-live="polite"></h2>',
      ),
  };
  $("content").innerHTML =
    (page === "home" ? "" : "<h1>" + routes[page][0] + "</h1>") + views[page]();
  tick();
  if (page === "chat") window.scrollTo(0, document.body.scrollHeight);
}
function tick() {
  if (end) {
    seconds = Math.max(0, Math.ceil((end - Date.now()) / 1000));
    if (!seconds) {
      end = 0;
      seconds = 1500;
      notify("Focus session complete. Take a break!");
      if ($("clock")) render();
    }
  }
  if ($("clock"))
    $("clock").textContent = [Math.floor(seconds / 60), seconds % 60]
      .map((v) => String(v).padStart(2, "0"))
      .join(":");
}
async function refresh() {
  data = await api("state");
  render();
}
async function perform(cmd, body) {
  if (busy) return;
  if (cmd === "focus" || cmd === "reset") {
    if (cmd === "reset") {
      seconds = 1500;
      end = 0;
    } else end = end ? 0 : Date.now() + seconds * 1000;
    tick();
    document.querySelector('[data-cmd="focus"]').textContent = end
      ? "Pause"
      : "Start focus";
    return;
  }
  if (
    (cmd === "clear" || cmd.includes("/delete") || cmd.startsWith("forget/")) &&
    !confirm(
      "Permanently remove " +
        (cmd === "clear" ? "all chat messages" : "this item") +
        "?",
    )
  )
    return;
  busy = true;
  document
    .querySelectorAll("button,input[type=checkbox]")
    .forEach((el) => (el.disabled = true));
  try {
    if (cmd === "search") {
      $("hits").textContent = "Searching…";
      const hits = await api("search", body);
      if ($("hits")) $("hits").innerHTML = results(hits);
      return;
    }
    if (cmd === "upload") {
      if (body.file.size > 5 * 1024 * 1024)
        throw Error("Maximum upload size is 5 MiB.");
      const res = await fetch(
        "/api/library?name=" + encodeURIComponent(body.file.name),
        { method: "POST", headers: { "X-Foxsan": "1" }, body: body.file },
      );
      if (!res.ok) {
        const err = await res.json();
        throw Error(
          typeof err.detail === "string"
            ? err.detail
            : "Unable to import this file.",
        );
      }
      await refresh();
      notify("Document imported");
      return;
    }
    if (cmd.startsWith("library/")) {
      await api(cmd.slice(0, -7), undefined, "DELETE");
      await refresh();
      return;
    }
    if (cmd === "calculate") {
      $("result").textContent = (await api(cmd, body)).answer;
      return;
    }
    if (cmd === "clear") {
      await api("chat", undefined, "DELETE");
    } else if (cmd.startsWith("forget/"))
      await api(cmd.replace("forget/", "memory/"), undefined, "DELETE");
    else if (cmd === "chat") {
      notify("Thinking…");
      await api(cmd, body);
      notify("");
    } else if (cmd.startsWith("feedback/")) {
      notify("Reviewing…");
      const lesson = await api(cmd, body);
      notify("Learned: " + lesson.better_approach);
    } else await api(cmd === "memory" ? cmd : "items/" + cmd, body || {});
    await refresh();
  } catch (error) {
    notify(error.message);
    if (cmd.endsWith("/toggle")) render();
  } finally {
    busy = false;
    document
      .querySelectorAll("button,input[type=checkbox]")
      .forEach((el) => (el.disabled = false));
  }
}
document.addEventListener("submit", (event) => {
  event.preventDefault();
  perform(
    event.target.dataset.form,
    Object.fromEntries(new FormData(event.target)),
  );
});
document.addEventListener("click", (event) => {
  const el = event.target.closest("[data-cmd]");
  if (el) perform(el.dataset.cmd);
});
document.addEventListener("input", (event) => {
  if (event.target.id === "search")
    document.querySelectorAll("article").forEach((el) => {
      el.parentNode.hidden = !el
        .querySelector("pre")
        .textContent.toLowerCase()
        .includes(event.target.value.toLowerCase());
    });
});
window.onhashchange = () => {
  if (data) {
    window.scrollTo(0, 0);
    render();
  }
};
setInterval(tick, 500);
refresh().catch((error) => notify(error.message));
