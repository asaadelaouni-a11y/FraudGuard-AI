"use strict";

const $ = id => document.getElementById(id);
const formatters = [0, 2, 6].reduce((map, digits) => {
    map[digits] = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: digits });
    return map;
}, {});
const dateFormat = new Intl.DateTimeFormat("fr-FR", { dateStyle: "short", timeStyle: "short" });
const timeFormat = new Intl.DateTimeFormat("fr-FR", { timeStyle: "medium" });
const finite = value => typeof value === "number" && Number.isFinite(value);
const number = (value, digits = 0) => finite(value) ? formatters[digits].format(value) : "—";
const unit = (value, suffix) => finite(value) ? `${number(value, 2)} ${suffix}` : "—";
const percent = value => unit(value * 100, "%");
const put = (id, value) => { $(id).textContent = value ?? "—"; };
const decision = code => ({
    APPROVED: ["Autorisée", "green"],
    BLOCKED: ["Bloquée", "red"],
    HOLD_BUDGET_EXHAUSTED: ["En attente", "amber"],
})[code] ?? [code || "Indisponible", ""];
const errorNames = {
    health: "état du système", statistics: "statistiques", budget: "budget d’alertes",
    transactions: "transactions", model: "modèle actif",
};
const views = {
    overview: ["Vue d’ensemble", "Suivez les décisions de fraude et la capacité de traitement des alertes."],
    transactions: ["Historique", "Consultez les 100 dernières transactions et filtrez les décisions du modèle."],
    alerts: ["Alertes", "Examinez les décisions bloquées ou en attente parmi les 100 dernières transactions."],
    model: ["Analytique", "Analysez le volume récent et consultez la configuration du modèle actif."],
};
let rows;
let checked = false;
let busy = false;

function element(tag, className, content) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (content !== undefined) node.textContent = content;
    return node;
}

function icon(name) {
    return $(name + "-icon").content.cloneNode(true);
}

function badge(code) {
    const [label, tone] = decision(code);
    const node = element("span", `badge ${tone}`);
    node.title = code;
    node.append(element("i"), label);
    return node;
}

function score(value, tone = "") {
    const node = element("div", "score", finite(value) ? percent(value) : "—");
    if (finite(value)) {
        const track = element("div", "score-track");
        track.setAttribute("aria-hidden", "true");
        const bar = element("span");
        bar.style.width = Math.max(0, Math.min(100, value * 100)) + "%";
        if (tone) bar.style.backgroundColor = `var(--${tone})`;
        track.append(bar);
        node.append(track);
    }
    return node;
}

function timestamp(value) {
    const date = new Date(value);
    const node = element("time");
    if (value && !Number.isNaN(date.valueOf())) {
        node.dateTime = date.toISOString();
        node.textContent = dateFormat.format(date);
    } else {
        node.textContent = "—";
    }
    return node;
}

function reference(id) {
    const node = element("span", "ref", id ? "#" + id.slice(0, 8) : "—");
    if (id) node.title = id;
    return node;
}

function state(title, description) {
    const node = element("div", "state");
    node.append(icon("notice"), element("h3", "", title), element("p", "", description));
    return node;
}

function renderTable(id, entries, filtering = false) {
    const body = $(id);
    if (!entries?.length) {
        const line = element("tr");
        const cell = element("td");
        cell.colSpan = 7;
        if (!entries) {
            cell.append(checked
                ? state("Transactions indisponibles", "Actualisez pour réessayer.")
                : state("Chargement des transactions…", "Récupération des dernières décisions."));
        } else {
            cell.append(state("Aucune transaction", filtering ? "Modifiez le filtre pour afficher d’autres décisions." : "Les nouvelles décisions apparaîtront ici."));
        }
        line.append(cell);
        body.replaceChildren(line);
        return;
    }
    const fragment = document.createDocumentFragment();
    for (const record of entries) {
        const line = element("tr");
        const cells = [
            reference(record.request_id), timestamp(record.created_at), number(record.amount, 2),
            score(record.risk_score, decision(record.decision)[1]), badge(record.decision),
            record.alert_created ? "Oui" : "Non", unit(record.decision_latency_ms, "ms"),
        ];
        for (const value of cells) {
            const cell = element("td");
            cell.append(value);
            line.append(cell);
        }
        fragment.append(line);
    }
    body.replaceChildren(fragment);
}

function renderHistory() {
    const selected = $("filter").value;
    const filtered = selected ? rows?.filter(record => record.decision === selected) : rows;
    renderTable("rows", filtered, Boolean(selected));
    put("table-count", rows ? `${number(filtered.length)} sur ${number(rows.length)} transactions récentes` : "100 dernières transactions au maximum.");
}

function fact(label, value) {
    const line = element("div");
    const details = element("dd");
    details.append(value);
    line.append(element("dt", "", label), details);
    return line;
}

function alertMetric(label, value, tone, symbol) {
    const card = element("article", "kpi");
    const tile = element("span", "tile " + tone);
    tile.append(icon(symbol));
    const copy = element("div");
    copy.append(element("p", "", label), element("strong", "", number(value)));
    card.append(tile, copy);
    return card;
}

function renderAlerts() {
    const cards = $("alert-list");
    const alerts = rows?.filter(record => record.decision !== "APPROVED");
    $("alert-kpis").replaceChildren(
        alertMetric("Alertes créées", alerts?.filter(record => record.alert_created).length, "blue", "alert"),
        alertMetric("Transactions bloquées", alerts?.filter(record => record.decision === "BLOCKED").length, "red", "blocked"),
        alertMetric("En attente", alerts?.filter(record => record.decision === "HOLD_BUDGET_EXHAUSTED").length, "amber", "clock"),
    );
    if (!alerts?.length) {
        const empty = alerts
            ? state("Aucune décision à examiner", "Les transactions bloquées ou en attente apparaîtront ici.")
            : checked ? state("Alertes indisponibles", "Actualisez pour réessayer.") : state("Chargement des alertes…", "Récupération des dernières décisions.");
        empty.classList.add("panel");
        cards.replaceChildren(empty);
        return;
    }
    cards.replaceChildren(...alerts.map(record => {
        const card = element("article", "panel alert-card");
        const head = element("div", "section-head");
        const leading = element("div");
        const blocking = record.decision === "BLOCKED";
        const tile = element("span", `tile ${decision(record.decision)[1] || "blue"}`);
        tile.append(icon(blocking ? "blocked" : "clock"));
        const ref = reference(record.request_id);
        ref.classList.add("alert-id");
        leading.append(tile, ref);
        head.append(leading, badge(record.decision));
        const details = element("dl", "facts");
        details.append(
            fact("Score du modèle", score(record.risk_score, decision(record.decision)[1])),
            fact("Alerte créée", record.alert_created ? "Oui" : "Non"),
            fact("Latence avant stockage", unit(record.decision_latency_ms, "ms")),
        );
        card.append(head, element("strong", "alert-amount", number(record.amount, 2)), timestamp(record.created_at), details);
        return card;
    }));
}

function renderActivity() {
    const chart = $("activity");
    const times = (rows ?? []).map(record => Date.parse(record.created_at)).filter(Number.isFinite);
    if (!times.length) {
        const message = checked ? "Aucune activité datée à afficher." : "Chargement de l’activité…";
        chart.removeAttribute("role");
        chart.removeAttribute("aria-label");
        chart.replaceChildren(element("p", "state", message));
        put("activity-period", "100 dernières transactions au maximum.");
        return;
    }

    const first = Math.min(...times);
    const last = Math.max(...times);
    const buckets = Array(first === last ? 1 : 12).fill(0);
    const duration = Math.max(1, Math.ceil((last - first + 1) / buckets.length));
    for (const time of times) {
        buckets[Math.floor((time - first) / duration)] += 1;
    }
    const peak = Math.max(...buckets);
    const bars = element("div", "bars");
    for (const [index, count] of buckets.entries()) {
        const bar = element("span");
        const range = dateFormat.format(first + duration * index);
        bar.title = `${range} · ${number(count)} transaction(s)`;
        bar.style.setProperty("--bar-height", `${count / peak * 100}%`);
        bars.append(bar);
    }
    const axis = element("div", "axis");
    axis.append(timestamp(first));
    if (last !== first) axis.append(timestamp(last));
    chart.setAttribute("role", "img");
    chart.setAttribute("aria-label", `Nombre de transactions par intervalle, du ${dateFormat.format(first)} au ${dateFormat.format(last)}. Du plus ancien au plus récent : ${buckets.join(", ")}.`);
    chart.replaceChildren(bars, axis);
    put("activity-period", `${number(times.length)} transactions récentes réparties par intervalle`);
}

function renderData(data) {
    const stats = data.statistics;
    if (stats) {
        put("total", number(stats.total_transactions));
        put("chart-total", number(stats.total_transactions));
        put("amount", number(stats.total_amount, 2));
        put("latency", unit(stats.average_decision_latency_ms, "ms"));
        let stop = 0;
        for (const kind of ["approved", "blocked", "held"]) {
            put(kind, number(stats[kind]));
            const share = stats.total_transactions > 0 ? stats[kind] / stats.total_transactions : 0;
            put("legend-" + kind, `${number(stats[kind])} · ${percent(share)}`);
            stop += share || 0;
            $("donut").style.setProperty("--" + kind, Math.min(100, stop * 100) + "%");
        }
    }
    const budget = data.budget;
    if (budget) {
        const share = budget.daily_budget > 0 ? budget.alerts_today / budget.daily_budget : 0;
        put("used", number(budget.alerts_today));
        put("budget", number(budget.daily_budget));
        put("remaining", number(budget.remaining_alerts));
        put("budget-percent", percent(share));
        $("budget-bar").style.width = Math.max(0, Math.min(100, share * 100)) + "%";
    }
    if (data.model) {
        put("algorithm", data.model.algorithm);
        put("version", data.model.version);
        put("threshold", number(data.model.threshold, 6));
    }
    if (data.health) put("database", data.health.database === "connected" ? "Connecté" : data.health.database);
    if (Array.isArray(data.transactions)) rows = data.transactions;
}

function showView() {
    const hash = location.hash.slice(1);
    if (hash === "main-content") return;
    const page = Object.hasOwn(views, hash) ? hash : "overview";
    for (const section of document.querySelectorAll("[data-view]")) section.hidden = section.dataset.view !== page;
    for (const link of document.querySelectorAll("[data-page]")) {
        if (link.dataset.page === page) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
    }
    const [title, description] = views[page];
    put("page-title", title);
    put("page-description", description);
    put("breadcrumb-page", title);
    document.title = title + " · FraudGuard-AI";
    renderTransactions();
    window.scrollTo(0, 0);
}

function renderTransactions() {
    const page = document.querySelector("[data-view]:not([hidden])")?.dataset.view;
    if (page === "overview") renderTable("preview-rows", rows?.slice(0, 5));
    if (page === "transactions") renderHistory();
    if (page === "alerts") renderAlerts();
    if (page === "model") renderActivity();
}

function setStatus(title, healthy, message = "") {
    put("status-text", title);
    $("status").className = "status " + (healthy ? "good" : "degraded");
    if ($("notice-text").textContent !== message) put("notice-text", message);
    $("notice").hidden = !message;
}

async function refresh() {
    if (busy) return;
    busy = true;
    $("refresh").disabled = true;
    try {
        const response = await fetch($("monitor").dataset.url, {
            cache: "no-store", credentials: "same-origin", signal: AbortSignal.timeout(12000),
        });
        if (response.redirected) {
            location.assign(response.url);
            return;
        }
        if (!response.ok && response.status !== 503) throw new Error("Dashboard unavailable");
        const { data, errors = [] } = await response.json();
        checked = true;
        renderData(data);
        renderTransactions();
        const healthy = !errors.length && data.health?.status === "healthy";
        const names = errors.map(key => errorNames[key] ?? key).join(", ");
        setStatus(healthy ? "Système opérationnel" : "Service dégradé", healthy, healthy ? ""
            : `Certaines données sont indisponibles ou anciennes. Services concernés : ${names || "état du système"}.`);
        put("updated", `Dernier contrôle à ${timeFormat.format(Date.now())}`);
    } catch {
        checked = true;
        renderTransactions();
        setStatus("Connexion indisponible", false, "Connexion impossible. Les dernières données affichées peuvent être anciennes.");
    } finally {
        busy = false;
        $("refresh").disabled = false;
    }
}

$("filter").addEventListener("change", renderHistory);
$("refresh").addEventListener("click", refresh);
window.addEventListener("hashchange", showView);
showView();
refresh();
setInterval(refresh, 5000);
