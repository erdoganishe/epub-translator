let currentBookId = null;
let currentGlossary = {};
let jobPollTimer = null;

async function api(path, options = {}) {
  const resp = await fetch(path, options);
  if (!resp.ok) {
    const body = await resp.text();
    throw new Error(`${resp.status}: ${body}`);
  }
  return resp.json();
}

function lang() {
  return document.getElementById("lang-select").value;
}

// --- books ---

async function loadBooks() {
  const { books } = await api("/books");
  const list = document.getElementById("book-list");
  list.innerHTML = "";
  for (const b of books) {
    const li = document.createElement("li");
    li.className = "book-item";
    const name = document.createElement("span");
    name.className = "book-name";
    name.textContent = b.original_filename;
    const badge = document.createElement("span");
    badge.className = "badge";
    badge.textContent = `${b.chapter_count} chapters`;
    li.append(name, badge);
    li.onclick = () => selectBook(b.book_id);
    list.appendChild(li);
  }
}

async function selectBook(bookId) {
  currentBookId = bookId;
  const book = await api(`/books/${bookId}`);
  document.getElementById("book-workspace").classList.remove("hidden");
  document.getElementById("book-title").textContent = book.original_filename;
  document.getElementById("book-summary").textContent =
    `${book.real_chapter_count} chapters | translated ru: ${book.translated_count.ru}, uk: ${book.translated_count.uk}`;
  await loadGlossary();
  stopJobPolling();
  document.getElementById("job-progress-wrap").classList.add("hidden");
}

document.getElementById("upload-btn").onclick = async () => {
  const input = document.getElementById("file-input");
  if (!input.files.length) return;
  const status = document.getElementById("upload-status");
  status.textContent = "Uploading...";
  const form = new FormData();
  form.append("file", input.files[0]);
  try {
    const result = await api("/books", { method: "POST", body: form });
    status.textContent = `Uploaded (${result.chapter_count} chapters)`;
    await loadBooks();
    await selectBook(result.book_id);
  } catch (e) {
    status.textContent = `Error: ${e.message}`;
  }
};

// --- translate ---

document.getElementById("translate-all-btn").onclick = async () => {
  await api(`/books/${currentBookId}/translate-all?lang=${lang()}`, { method: "POST" });
  startJobPolling();
};

document.getElementById("translate-range-btn").onclick = async () => {
  const start = document.getElementById("range-start").value;
  const end = document.getElementById("range-end").value;
  const params = new URLSearchParams({ lang: lang() });
  if (start !== "") params.set("start", start);
  if (end !== "") params.set("end", end);
  await api(`/books/${currentBookId}/translate-all?${params}`, { method: "POST" });
  startJobPolling();
};

function startJobPolling() {
  stopJobPolling();
  pollJobOnce();
  jobPollTimer = setInterval(pollJobOnce, 3000);
}

function stopJobPolling() {
  if (jobPollTimer) clearInterval(jobPollTimer);
  jobPollTimer = null;
}

async function pollJobOnce() {
  const job = await api(`/books/${currentBookId}/jobs/${lang()}`);
  const wrap = document.getElementById("job-progress-wrap");
  const fill = document.getElementById("job-progress-fill");
  const text = document.getElementById("job-progress-text");
  wrap.classList.remove("hidden");

  const pct = job.total ? Math.round((job.done / job.total) * 100) : 0;
  fill.style.width = `${pct}%`;

  if (job.error) {
    fill.classList.add("progress-error");
    text.textContent = `Error: ${job.error}`;
    stopJobPolling();
  } else if (job.running) {
    fill.classList.remove("progress-error");
    text.textContent = `Translating... ${job.done}/${job.total} (${pct}%)`;
  } else {
    fill.classList.remove("progress-error");
    text.textContent = `Done: ${job.done}/${job.total}`;
    stopJobPolling();
  }
}

document.getElementById("translate-one-btn").onclick = async () => {
  const index = document.getElementById("single-chapter-index").value;
  if (index === "") return;
  const result = document.getElementById("single-chapter-result");
  result.textContent = "Translating...";
  try {
    const data = await api(`/books/${currentBookId}/chapters/${index}/translate?lang=${lang()}`, {
      method: "POST",
    });
    result.textContent = data.text;
  } catch (e) {
    result.textContent = `Error: ${e.message}`;
  }
};

// --- export ---

document.getElementById("export-btn").onclick = async () => {
  const status = document.getElementById("export-status");
  const onlyTranslated = document.getElementById("only-translated-checkbox").checked;
  status.textContent = "Building...";
  try {
    const params = new URLSearchParams({ lang: lang(), only_translated: onlyTranslated });
    const info = await api(`/books/${currentBookId}/export?${params}`, { method: "POST" });
    status.textContent = `Built (${info.translated_chapters}/${info.total_chapters} translated). Downloading...`;
    window.location = `/books/${currentBookId}/export/${lang()}/download?${params}`;
  } catch (e) {
    status.textContent = `Error: ${e.message}`;
  }
};

// --- glossary ---

async function loadGlossary() {
  currentGlossary = await api(`/books/${currentBookId}/glossary`);
  renderGlossary();
}

function renderGlossary() {
  const filter = document.getElementById("glossary-filter").value.toLowerCase();
  const body = document.getElementById("glossary-body");
  body.innerHTML = "";
  const terms = Object.keys(currentGlossary).sort();
  for (const term of terms) {
    if (filter && !term.toLowerCase().includes(filter)) continue;
    const { ru, uk } = currentGlossary[term];
    const tr = document.createElement("tr");

    const termTd = document.createElement("td");
    termTd.textContent = term;

    const ruTd = document.createElement("td");
    const ruInput = document.createElement("input");
    ruInput.value = ru;
    ruTd.appendChild(ruInput);

    const ukTd = document.createElement("td");
    const ukInput = document.createElement("input");
    ukInput.value = uk;
    ukTd.appendChild(ukInput);

    const saveOnChange = async () => {
      await api(`/books/${currentBookId}/glossary/terms`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ term, ru: ruInput.value, uk: ukInput.value }),
      });
      currentGlossary[term] = { ru: ruInput.value, uk: ukInput.value };
    };
    ruInput.onblur = saveOnChange;
    ukInput.onblur = saveOnChange;

    const actionTd = document.createElement("td");
    const delBtn = document.createElement("button");
    delBtn.className = "btn btn-danger btn-sm";
    delBtn.textContent = "Delete";
    delBtn.onclick = async () => {
      await api(`/books/${currentBookId}/glossary/terms/${encodeURIComponent(term)}`, { method: "DELETE" });
      delete currentGlossary[term];
      renderGlossary();
    };
    actionTd.appendChild(delBtn);

    tr.append(termTd, ruTd, ukTd, actionTd);
    body.appendChild(tr);
  }
}

document.getElementById("glossary-filter").oninput = renderGlossary;

document.getElementById("add-term-btn").onclick = async () => {
  const term = document.getElementById("new-term").value.trim();
  const ru = document.getElementById("new-ru").value.trim();
  const uk = document.getElementById("new-uk").value.trim();
  if (!term) return;
  await api(`/books/${currentBookId}/glossary/terms`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ term, ru, uk }),
  });
  currentGlossary[term] = { ru, uk };
  document.getElementById("new-term").value = "";
  document.getElementById("new-ru").value = "";
  document.getElementById("new-uk").value = "";
  renderGlossary();
};

loadBooks();
