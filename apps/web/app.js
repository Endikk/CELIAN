// Page of celian web (lot 8 of phase 5): the path of the plugin, one screen at a
// time. It talks to the local server only, on the same origin, with the token of
// the launch. Every text that comes from the server goes through textContent or
// a text node: nothing from it becomes HTML. The page starts no command itself;
// it shows the ones the tech lead may run.

const TOKEN_KEY = "celian-token";
const POLL_MS = 3000;
const OTHER_ID = "proposal-other";
const REASONS = {
  missing_tool: "un outil manque sur le poste",
  tool_in_project: "un outil se trouve dans le dossier du projet",
  wrong_tool: "un outil du poste manque ou n'a pas la version que le projet fige",
  preflight: "le préalable de task up refuse (moteur de conteneurs arrêté, mémoire, port pris)",
  timeout: "une vérification a dépassé son délai ; task down, lancé dans le projet, retire ce qui reste",
  busy: "une autre vérification tourne déjà sur ce projet",
  not_a_project: "le dossier n'est pas un projet généré par CELIAN",
  blueprint: "un fichier issu du blueprint de CELIAN échoue : c'est un défaut à signaler à CELIAN",
  limit: "la limite de trois corrections est atteinte",
  outside_zone: "un fichier hors des ADR a changé, ou .git/ a été modifié",
};

const main = document.getElementById("main");
const status = document.getElementById("status");
let token = sessionStorage.getItem(TOKEN_KEY) ?? "";
const state = { interview: null, editing: null, spec: null, project: null, adr: [], check: null };

// The address holds a one-time code, traded once for the token of the session.
async function openSession() {
  const found = /^#code=([A-Za-z0-9_-]+)$/.exec(window.location.hash);
  if (!found) return;
  history.replaceState(null, "", window.location.pathname);
  const reply = await api("POST", "/api/session", { code: found[1] });
  if (reply.ok && typeof reply.data.token === "string") {
    token = reply.data.token;
    sessionStorage.setItem(TOKEN_KEY, token);
  }
}

async function api(method, route, body) {
  const init = { method, cache: "no-store", headers: { "X-Celian-Token": token } };
  if (method === "POST") {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(body ?? {});
  }
  try {
    const response = await fetch(route, init);
    const data = await response.json().catch(() => ({}));
    return { ok: response.ok, status: response.status, data };
  } catch {
    return { ok: false, status: 0, data: { error: "Le serveur ne répond plus : relancez celian web." } };
  }
}

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "text") node.textContent = value;
    else if (key === "class") node.className = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? "" : String(value));
  }
  node.append(...children.flat(Infinity).filter((child) => child !== null && child !== undefined && child !== false));
  return node;
}

function show(step, ...nodes) {
  for (const item of document.querySelectorAll(".steps li")) {
    if (item.dataset.step === step) item.setAttribute("aria-current", "step");
    else item.removeAttribute("aria-current");
  }
  main.replaceChildren(...nodes);
  const heading = main.querySelector("h1");
  if (heading) {
    heading.setAttribute("tabindex", "-1");
    heading.focus();
  }
}

function announce(text) {
  status.textContent = text;
}

function lines(items, kind = "lines") {
  return items && items.length ? el("pre", { class: kind, text: items.join("\n") }) : null;
}

function alertBox(text, items) {
  return el("div", { class: "alert", role: "alert" }, el("p", { text }), lines(items));
}

// A button that waits: disabled, with a text that says what runs, until the call ends.
async function busy(button, text, action) {
  const label = button.textContent;
  button.disabled = true;
  button.setAttribute("aria-busy", "true");
  button.textContent = text;
  announce(text);
  try {
    return await action();
  } finally {
    button.disabled = false;
    button.removeAttribute("aria-busy");
    button.textContent = label;
  }
}

function shellQuote(text) {
  return /^[A-Za-z0-9._\/@:-]+$/.test(text) ? text : `'${text.replaceAll("'", "'\\''")}'`;
}

function shown(value) {
  if (Array.isArray(value)) return value.join(", ");
  return value === "" ? "(vide)" : String(value);
}

// The interview.

async function start() {
  await openSession();
  const { ok, data, status: code } = await api("GET", "/api/interview");
  if (!ok) {
    const text = code === 403
      ? "L'accès est refusé : relancez celian web et ouvrez l'adresse qu'il imprime dans le terminal. Elle ne sert qu'une fois."
      : data.error ?? "L'entretien ne se charge pas.";
    show("interview", el("h1", { text: "CELIAN ne peut pas ouvrir l'entretien" }), alertBox(text));
    return;
  }
  state.interview = data;
  state.project = data.project;
  if (state.project) renderProject();
  else renderInterview();
}

function renderInterview() {
  const questions = state.interview.questions;
  const question = state.editing
    ? questions.find((one) => one.id === state.editing)
    : questions.find((one) => !one.answered);
  if (!question) {
    renderSummary();
    return;
  }
  show("interview", questionForm(question));
}

function questionForm(question) {
  const { questions, progress } = state.interview;
  const index = questions.indexOf(question);
  const previous = questions.slice(0, index).filter((one) => one.answered).at(-1);
  const error = el("p", { id: "answer-error", class: "error", hidden: true });
  const field = fieldFor(question);
  const submit = el("button", { type: "submit", class: "primary", text: "Valider la réponse" });
  const form = el(
    "form",
    { class: "screen", novalidate: true },
    el("p", { class: "eyebrow", id: "progress-text", text: `Question ${index + 1} sur ${questions.length}` }),
    el("progress", { max: progress.total, value: progress.answered, "aria-labelledby": "progress-text" }),
    el("h1", { id: "question-title", text: question.text }),
    el("p", { class: "effect", text: question.effect }),
    field,
    error,
    el(
      "div",
      { class: "actions" },
      submit,
      previous
        ? el("button", {
            type: "button",
            text: "Question précédente",
            onclick: () => {
              state.editing = previous.id;
              renderInterview();
            },
          })
        : null,
    ),
  );
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const value = answerOf(form, question);
    if (value === null) {
      refuse(form, error, "Choisissez une réponse.");
      return;
    }
    const reply = await busy(submit, "Envoi de la réponse", () =>
      api("POST", "/api/answer", { id: question.id, value }),
    );
    if (!reply.ok) {
      refuse(form, error, reply.data.error ?? "La réponse est refusée.");
      return;
    }
    state.interview = reply.data;
    state.editing = null;
    const dropped = reply.data.dropped ?? [];
    announce(dropped.length ? `Réponses à redonner : ${dropped.join(", ")}.` : "Réponse enregistrée.");
    renderInterview();
  });
  return form;
}

function choiceField(question) {
  const chosen = question.answered ? question.value : (question.recommended?.choice ?? question.default);
  const options = question.choices.map((choice) => {
    const id = `choice-${choice.id}`;
    const why = choice.why.length ? el("ul", { id: `${id}-why`, class: "why" }, choice.why.map((text) => el("li", { text }))) : null;
    const recommended = question.recommended?.choice === choice.id;
    return el(
      "div",
      { class: "choice" },
      el("input", {
        type: "radio",
        name: "answer",
        id,
        value: choice.id,
        checked: choice.id === chosen,
        "aria-describedby": why ? `${id}-why` : null,
      }),
      el("label", { for: id }, choice.label, recommended ? el("span", { class: "tag", text: "recommandé" }) : null),
      why,
    );
  });
  const reason = question.recommended
    ? el("p", { class: "advice" }, el("strong", { text: "Pourquoi cette recommandation : " }), question.recommended.reason)
    : null;
  return el("fieldset", { "aria-labelledby": "question-title", "aria-describedby": "answer-error" }, reason, options);
}

function fieldFor(question) {
  if (question.kind === "choice") return choiceField(question);
  return question.proposals?.length ? proposalField(question) : textField(question);
}

// A free question with proposals from the server: the same radios as a choice, the first
// being the default of CELIAN, then "Autre" that opens the usual field. The server checked
// each proposal as it checks a typed answer; the page only shows them.
function proposalField(question) {
  const given = question.answered ? textOf(question.value) : null;
  const known = question.proposals.find((one) => one.value === given);
  const chosen = question.answered ? known : question.proposals[0];
  const options = question.proposals.map((proposal, index) => {
    const id = `proposal-${index}`;
    const note = proposal.note ? el("ul", { id: `${id}-note`, class: "why" }, el("li", { text: proposal.note })) : null;
    return el(
      "div",
      { class: "choice" },
      el("input", {
        type: "radio",
        name: "proposal",
        id,
        value: proposal.value,
        checked: proposal === chosen,
        "aria-describedby": note ? `${id}-note` : null,
      }),
      el("label", { for: id }, proposal.label, proposal.default ? el("span", { class: "tag", text: "proposé par CELIAN" }) : null),
      note,
    );
  });
  const isOther = !chosen;
  const other = el(
    "div",
    { class: "choice" },
    el("input", { type: "radio", name: "proposal", id: OTHER_ID, value: "", checked: isOther }),
    el("label", { for: OTHER_ID, text: "Autre, je l'écris" }),
    textField(question, isOther ? given : "", !isOther),
  );
  const group = el(
    "fieldset",
    { "aria-describedby": "question-title answer-error" },
    el("legend", { class: "hint", text: "Choisissez une proposition, ou écrivez votre réponse" }),
    options,
    other,
  );
  group.addEventListener("change", () => {
    const open = document.getElementById(OTHER_ID).checked;
    const field = group.querySelector(".field");
    field.hidden = !open;
    if (open) field.querySelector("#answer").focus();
  });
  return group;
}

function textOf(value) {
  return Array.isArray(value) ? value.join(", ") : (value ?? "");
}

function textField(question, given = null, hidden = false) {
  const value = given ?? (question.answered ? question.value : question.default);
  const label = question.kind === "list" ? "Vos réponses, séparées par des virgules" : "Votre réponse";
  return el(
    "div",
    { class: "field", hidden },
    el("label", { for: "answer", text: label }),
    el("p", { id: "answer-rule", class: "hint", text: question.rule }),
    el("input", {
      id: "answer",
      name: "answer",
      type: "text",
      autocomplete: "off",
      spellcheck: "false",
      value: textOf(value),
      "aria-describedby": "answer-rule answer-error",
    }),
  );
}

function answerOf(form, question) {
  if (question.proposals?.length) {
    const picked = form.querySelector("input[name=proposal]:checked");
    if (!picked) return null;
    return picked.id === OTHER_ID ? form.querySelector("#answer").value : picked.value;
  }
  if (question.kind === "choice") return form.querySelector("input[name=answer]:checked")?.value ?? null;
  return form.querySelector("#answer").value;
}

function refuse(form, error, text) {
  error.textContent = text;
  error.hidden = false;
  const typed = form.querySelector("#answer");
  const input = typed && !typed.closest("[hidden]")
    ? typed
    : form.querySelector("input[name=answer], input[name=proposal]:checked");
  input?.setAttribute("aria-invalid", "true");
  input?.focus();
  announce(text);
}

function renderSummary() {
  const { questions } = state.interview;
  const list = el(
    "dl",
    { class: "answers" },
    questions.map((question) => [
      el("dt", { text: question.text }),
      el(
        "dd",
        {},
        el("span", { text: shown(question.value) }),
        el("button", {
          type: "button",
          class: "link",
          text: "Modifier",
          "aria-label": `Modifier : ${question.text}`,
          onclick: () => {
            state.editing = question.id;
            renderInterview();
          },
        }),
      ),
    ]),
  );
  const write = el("button", { type: "button", class: "primary", text: "Écrire et valider la spec" });
  const result = el("div");
  write.addEventListener("click", async () => {
    const reply = await busy(write, "Écriture de la spec", () => api("POST", "/api/validate"));
    if (!reply.ok) {
      result.replaceChildren(alertBox("La spec est refusée. Changez la réponse visée.", reply.data.lines ?? [reply.data.error]));
      return;
    }
    state.spec = reply.data;
    renderSpec();
  });
  show(
    "interview",
    el("section", { class: "screen" }, el("h1", { text: "Vos réponses" }), list, el("div", { class: "actions" }, write), result),
  );
}

// The spec, the project, its ADR.

function renderSpec() {
  const name = state.interview.questions.find((one) => one.id === "project-name")?.value ?? "mon-projet";
  const error = el("p", { id: "destination-error", class: "error", hidden: true });
  const generate = el("button", { type: "submit", class: "primary", text: "Générer le projet" });
  const form = el(
    "form",
    { class: "screen", novalidate: true },
    el("h1", { text: "La spec du projet" }),
    el("p", { text: "CELIAN a écrit celian-spec.yaml dans le dossier où tourne celian web, et l'a validée." }),
    el("pre", { class: "file", text: state.spec.spec }),
    lines(state.spec.lines),
    el(
      "div",
      { class: "field" },
      el("label", { for: "destination", text: "Dossier du projet à créer" }),
      el("p", { id: "destination-hint", class: "hint", text: `Un chemin absolu, absent ou vide, par exemple /Users/vous/projets/${name}.` }),
      el("input", { id: "destination", type: "text", autocomplete: "off", spellcheck: "false", "aria-describedby": "destination-hint destination-error" }),
    ),
    error,
    el(
      "div",
      { class: "actions" },
      generate,
      el("button", { type: "button", text: "Modifier les réponses", onclick: renderSummary }),
    ),
  );
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const destination = form.querySelector("#destination").value.trim();
    const reply = await busy(generate, "Génération du projet", () => api("POST", "/api/generate", { destination }));
    if (!reply.ok) {
      refuseDestination(form, error, reply.data);
      return;
    }
    state.project = reply.data.project;
    const adr = await busy(generate, "Écriture des ADR", () => api("POST", "/api/adr"));
    if (!adr.ok) {
      refuseDestination(form, error, adr.data);
      return;
    }
    state.adr = adr.data.files;
    renderProject();
  });
  show("spec", form);
}

function refuseDestination(form, error, data) {
  error.textContent = (data.lines ?? [data.error]).join(" ");
  error.hidden = false;
  form.querySelector("#destination").setAttribute("aria-invalid", "true");
  form.querySelector("#destination").focus();
  announce(error.textContent);
}

function renderProject() {
  const run = el("button", { type: "button", class: "primary", text: "Lancer les vérifications" });
  run.addEventListener("click", () => startCheck(run));
  const adr = state.adr.map((file) =>
    el("details", {}, el("summary", { text: file.name }), el("pre", { class: "file", text: file.text })),
  );
  show(
    "project",
    el(
      "section",
      { class: "screen" },
      el("h1", { text: "Projet généré" }),
      el("p", {}, "Dossier : ", el("code", { text: state.project })),
      adr.length
        ? el("p", { text: "Le texte de chaque ADR vient des règles de CELIAN, à partir de la spec et du catalogue : relisez-le avant de le garder." })
        : null,
      adr,
      el("h2", { text: "Ce que les vérifications lancent" }),
      el("p", {
        text:
          "Les hooks du projet, ses contrôles statiques, ses tests, qui construisent des images, puis, si le projet a la cible locale, " +
          "task up : un cluster kind et un conteneur miroir, des images publiques téléchargées, les ports 18080 et 18443 ouverts " +
          "sur 127.0.0.1 et la mémoire du profil. Le premier passage télécharge beaucoup et peut dépasser quinze minutes.",
      }),
      el("div", { class: "actions" }, run),
    ),
  );
}

// The check, in the background, then the first commit.

async function startCheck(button) {
  const reply = await busy(button, "Démarrage des vérifications", () => api("POST", "/api/check"));
  if (!reply.ok && reply.status !== 409) {
    main.append(alertBox(reply.data.error ?? "Les vérifications ne démarrent pas."));
    return;
  }
  const started = Date.now();
  const clock = el("p", { class: "eyebrow", text: "0 s" });
  show(
    "check",
    el(
      "section",
      { class: "screen", "aria-busy": "true" },
      el("h1", { text: "Vérifications en cours" }),
      el("p", { text: "La page interroge le serveur toutes les 3 secondes. Vous pouvez la laisser ouverte." }),
      clock,
    ),
  );
  for (;;) {
    await new Promise((resolve) => setTimeout(resolve, POLL_MS));
    clock.textContent = `${Math.round((Date.now() - started) / 1000)} s`;
    const poll = await api("GET", "/api/check");
    if (poll.ok && poll.data.status === "done") {
      state.check = poll.data;
      renderCheck();
      return;
    }
    if (!poll.ok || poll.data.status === "idle") {
      main.append(alertBox(poll.data.error ?? "Aucune vérification ne tourne : relancez-la."));
      return;
    }
  }
}

function renderCheck() {
  const { code, report, error } = state.check;
  const checks = report?.checks ?? [];
  const rows = checks.map((one) =>
    el("tr", {}, el("th", { scope: "row", text: one.name }), el("td", { text: one.status }), el("td", { text: `${one.duration_s ?? 0} s` })),
  );
  const details = checks
    .filter((one) => one.status !== "pass" && one.status !== "skipped")
    .map((one) =>
      el(
        "div",
        { class: "failure" },
        el("h3", { text: one.name }),
        one.output_tail ? el("pre", { class: "lines", text: one.output_tail }) : null,
        one.wrong_tools?.length ? el("p", { text: `Outils en cause : ${one.wrong_tools.join(", ")}.` }) : null,
        one.install
          ? el("div", {}, el("p", { text: "Commande d'installation proposée par CELIAN, à lancer vous-même :" }), el("pre", { class: "command", text: one.install }))
          : null,
      ),
    );
  const verdict = code === 0
    ? el("p", { class: "good", text: "Toutes les vérifications passent." })
    : alertBox(checkMessage(code, report?.reason, error));
  const again = el("button", { type: "button", text: "Relancer les vérifications" });
  again.addEventListener("click", () => startCheck(again));
  const commit = el("button", { type: "button", class: "primary", text: "Faire le premier commit" });
  commit.addEventListener("click", () => makeCommit(commit));
  show(
    "check",
    el(
      "section",
      { class: "screen" },
      el("h1", { text: "Résultat des vérifications" }),
      verdict,
      rows.length
        ? el("table", {}, el("thead", {}, el("tr", {}, el("th", { scope: "col", text: "Vérification" }), el("th", { scope: "col", text: "Statut" }), el("th", { scope: "col", text: "Durée" }))), el("tbody", {}, rows))
        : null,
      details,
      el("div", { class: "actions" }, code === 0 ? commit : null, code === 1 || code === 2 ? again : null),
    ),
  );
}

function checkMessage(code, reason, error) {
  const why = REASONS[reason] ?? reason ?? error ?? "raison inconnue";
  if (code === 1) return `Un ADR échoue : corrigez le texte entre les marques celian:agent du fichier nommé, puis relancez (${why}).`;
  if (code === 2) return `Rien n'est à corriger dans le projet : ${why}. Réglez ce point, puis relancez.`;
  return `Une personne doit agir : ${why}. Le dépôt n'est pas livré.`;
}

async function makeCommit(button) {
  const reply = await busy(button, "Premier commit", () => api("POST", "/api/commit"));
  if (!reply.ok) {
    main.append(alertBox("Le commit n'est pas fait.", reply.data.lines ?? [reply.data.error]));
    return;
  }
  const folder = shellQuote(reply.data.project);
  const repository = reply.data.repository ?? "<compte>/<nom>";
  const commands = [
    `gh repo create ${shellQuote(repository)} --private --source=${folder} --remote=origin`,
    `git -C ${folder} push origin main`,
  ];
  show(
    "check",
    el(
      "section",
      { class: "screen" },
      el("h1", { text: "Premier commit fait" }),
      el("p", { text: "Le projet a son premier commit, en local, avec ses hooks. La page ne crée aucun dépôt GitHub : lancez vous-même ces commandes, dans votre terminal, quand vous voulez l'envoyer." }),
      el("pre", { class: "command", text: commands.join("\n") }),
      lines(reply.data.lines),
      el("p", { text: "Si le projet vise GCP, lisez gcp/README.md : CELIAN n'y crée rien, et le budget se fixe avant toute ressource payante." }),
    ),
  );
}

start();
