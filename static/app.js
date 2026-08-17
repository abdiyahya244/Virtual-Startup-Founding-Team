const ideaForm = document.querySelector("#ideaForm");
const startupIdea = document.querySelector("#startupIdea");
const maxRevisions = document.querySelector("#maxRevisions");
const runButton = document.querySelector("#runButton");
const tryAgainButton = document.querySelector("#tryAgainButton");
const statusPill = document.querySelector("#statusPill");
const statusDot = document.querySelector(".status-dot");
const timeline = document.querySelector("#timeline");
const routeList = document.querySelector("#routeList");
const finalPlan = document.querySelector("#finalPlan");
const stateList = document.querySelector("#stateList");
const revisionCounter = document.querySelector("#revisionCounter");
const statusMetric = document.querySelector("#statusMetric");
const turnCounter = document.querySelector("#turnCounter");
const recommendationMetric = document.querySelector("#recommendationMetric");
const recommendationCard = document.querySelector("#recommendationCard");
const emptyState = document.querySelector("#emptyState");
const results = document.querySelector("#results");
const errorCard = document.querySelector("#errorCard");
const errorMessage = document.querySelector("#errorMessage");
const runningPanel = document.querySelector("#runningPanel");
const runningCurrentAgent = document.querySelector("#runningCurrentAgent");
const runningTurn = document.querySelector("#runningTurn");
const runningRevision = document.querySelector("#runningRevision");
const agentStatusChips = document.querySelectorAll("[data-agent-chip]");

const agentProfiles = {
  CEO: { label: "CEO", icon: "briefcase", className: "ceo" },
  CTO: { label: "CTO", icon: "code", className: "cto" },
  CFO: { label: "CFO", icon: "chart", className: "cfo" },
  CMO: { label: "CMO", icon: "megaphone", className: "cmo" },
  FINAL: { label: "FINAL", icon: "check", className: "final" },
};

const planSections = [
  ["Problem", ["Problem", "problem"]],
  ["Solution", ["Solution", "solution"]],
  ["Value Proposition", ["Value Proposition", "value_proposition"]],
  ["Target Customers", ["Target Customers", "target_customers"]],
  ["MVP Features", ["MVP Features", "mvp_features"]],
  ["Technology Architecture", ["Technology", "Technology Architecture", "Technologies", "technology", "technology_architecture", "technologies"]],
  ["Business Model", ["Business Model", "business_model"]],
  ["Marketing Strategy", ["Marketing Strategy", "marketing_strategy", "Marketing", "marketing"]],
  ["Financial Considerations", ["Financial Considerations", "financial_considerations", "Financial Plan", "financial_plan"]],
  ["Key Risks", ["Key Risks", "key_risks"]],
  ["Unresolved Issues", ["Unresolved Issues", "unresolved_issues"]],
  ["Important Agent Critiques", ["Important Agent Critiques", "important_agent_critiques"]],
  ["Revisions Made", ["Revisions Made", "revisions_made"]],
];

ideaForm.addEventListener("submit", (event) => {
  event.preventDefault();
  runTeam();
});

startupIdea.addEventListener("input", resetRunOutput);

maxRevisions.addEventListener("input", resetRunOutput);

tryAgainButton.addEventListener("click", () => {
  errorCard.classList.add("hidden");
  startupIdea.focus();
});

async function runTeam() {
  const idea = startupIdea.value.trim();
  const revisionLimit = Number(maxRevisions.value || 5);

  if (!idea) {
    setStatus("Enter an idea", "error");
    return;
  }

  setLoadingState(revisionLimit);

  try {
    const response = await fetch("/api/run", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        startup_idea: idea,
        max_revisions: revisionLimit,
      }),
    });

    const data = await response.json();
    if (!response.ok) {
      throw new Error(sanitizeError(data.error || "The run failed."));
    }

    const events = Array.isArray(data.events) ? data.events : [];
    const state = data.state || {};
    const agentEvents = events.filter((event) => event.type === "agent_response");
    const recommendation = extractRecommendation(state.final_plan || state.final_business_plan);

    renderEvents(agentEvents);
    renderRoutes(state.routing_history || [], agentEvents);
    renderState(state);
    renderFinalPlan(state.final_business_plan, state);
    renderSummary(state, agentEvents, recommendation);
    updateAgentStatuses(agentEvents, "complete");

    results.classList.remove("hidden");
    emptyState.classList.add("hidden");
    errorCard.classList.add("hidden");
    setStatus("Complete", "done");
  } catch (error) {
    showError(error.message);
  } finally {
    runningPanel.classList.add("hidden");
    runButton.disabled = false;
    runButton.textContent = "Run Founding Team";
  }
}

function setLoadingState(revisionLimit) {
  setStatus("Running agents...", "running");
  runButton.disabled = true;
  runButton.textContent = "Running agents...";
  emptyState.classList.add("hidden");
  results.classList.add("hidden");
  errorCard.classList.add("hidden");
  runningPanel.classList.remove("hidden");
  runningCurrentAgent.textContent = "Current Agent: Founding team";
  runningTurn.textContent = "Turn: queued";
  runningRevision.textContent = `Revision: 0 / ${revisionLimit}`;
  statusMetric.textContent = "Running";
  turnCounter.textContent = "0";
  recommendationMetric.textContent = "-";
  revisionCounter.textContent = `0 / ${revisionLimit}`;
  updateAgentStatuses([], "running");
}

function resetRunOutput() {
  if (runButton.disabled) {
    return;
  }
  results.classList.add("hidden");
  errorCard.classList.add("hidden");
  runningPanel.classList.add("hidden");
  emptyState.classList.remove("hidden");
  setStatus("Ready", "done");
  updateAgentStatuses([], "idle");
}

function renderSummary(state, agentEvents, recommendation) {
  revisionCounter.textContent = `${state.revision_count ?? 0} / ${state.max_revisions ?? maxRevisions.value}`;
  statusMetric.textContent = titleCase(state.status || "complete");
  turnCounter.textContent = String(agentEvents.length);
  recommendationMetric.textContent = recommendation.label;
  recommendationCard.className = `recommendation-stat ${recommendation.className}`;
}

function renderEvents(events) {
  if (!events.length) {
    timeline.innerHTML = `<p class="empty">No agent activity was returned for this run.</p>`;
    return;
  }

  timeline.innerHTML = events
    .map((event, index) => {
      const response = event.response || {};
      const agent = normalizeAgent(response.agent);
      const routeTo = normalizeAgent(response.route_to);
      const decision = String(response.decision || "continue").toLowerCase();
      return `
        <article class="event ${escapeAttr(agentProfiles[agent]?.className || "unknown")}">
          <div class="event-marker">${agentIcon(agent)}</div>
          <div class="event-body">
            <div class="event-head">
              ${agentBadge(agent)}
              <span class="decision-badge ${escapeAttr(decision)}">${escapeHtml(decision.toUpperCase())}</span>
            </div>
            <p class="event-route">${escapeHtml(agent)} <span aria-hidden="true">-&gt;</span> ${escapeHtml(routeTo)}</p>
            <p class="event-reason">${escapeHtml(response.reason || "No reason provided.")}</p>
            ${response.feedback ? `<div class="event-message"><strong>Message:</strong><p>${escapeHtml(formatInlineValue(response.feedback))}</p></div>` : ""}
            <span class="turn-label">Turn ${index + 1}</span>
          </div>
        </article>
      `;
    })
    .join("");
}

function renderRoutes(routes, agentEvents) {
  const nodes = routeNodes(routes, agentEvents);

  if (!nodes.length) {
    routeList.innerHTML = `<p class="empty">No routing history was returned for this run.</p>`;
    return;
  }

  routeList.innerHTML = nodes
    .map((agent, index) => {
      const arrow = index < nodes.length - 1 ? `<span class="flow-arrow" aria-hidden="true">-&gt;</span>` : "";
      return `${flowNode(agent)}${arrow}`;
    })
    .join("");
}

function renderFinalPlan(rawPlan, state) {
  const structuredFinalPlan = state?.final_plan && typeof state.final_plan === "object" ? state.final_plan : null;
  if (!rawPlan && !structuredFinalPlan) {
    finalPlan.innerHTML = `<p class="empty">No final business plan was produced.</p>`;
    return;
  }

  const plan = structuredFinalPlan || normalizePlan(rawPlan);
  if (!plan || typeof plan !== "object" || Array.isArray(plan)) {
    finalPlan.innerHTML = renderTextPlan(String(rawPlan), state);
    return;
  }

  const startupName = valueByKeys(plan, ["Startup Name", "startup_name", "Name", "name"]) || startupNameFromIdea(state.startup_idea);
  const recommendation = extractRecommendation(plan);
  const renderedSections = planSections
    .map(([title, keys]) => {
      const value = valueByKeys(plan, keys);
      return value === undefined || value === "" ? "" : planSection(title, value);
    })
    .filter(Boolean)
    .join("");

  finalPlan.innerHTML = `
    <section class="plan-title-card">
      <p>${escapeHtml(startupName)}</p>
      <span>Final reviewed business plan</span>
    </section>
    <div class="plan-grid">
      ${renderedSections || `<p class="empty">The final plan was returned, but it did not include named sections.</p>`}
      ${finalRecommendationCard(recommendation)}
    </div>
  `;
}

function renderTextPlan(rawPlan, state) {
  const parsed = parseKeyValuePlan(rawPlan);
  if (Object.keys(parsed).length) {
    return renderFinalPlan(JSON.stringify(parsed), state);
  }

  return `
    <section class="plan-title-card">
      <p>${escapeHtml(startupNameFromIdea(state.startup_idea))}</p>
      <span>Final reviewed business plan</span>
    </section>
    <div class="plan-grid">
      <article class="plan-section wide">
        <h3>Business Plan</h3>
        <p>${escapeHtml(rawPlan)}</p>
      </article>
      ${finalRecommendationCard(extractRecommendation(rawPlan))}
    </div>
  `;
}

function planSection(title, value) {
  const wide = /financial|critiques|revisions|unresolved/i.test(title) ? "wide" : "";
  return `
    <article class="plan-section ${wide}">
      <h3>${escapeHtml(title)}</h3>
      ${formatPlanValue(value)}
    </article>
  `;
}

function finalRecommendationCard(recommendation) {
  return `
    <article class="plan-section final-recommendation ${escapeAttr(recommendation.className)}">
      <span>Final Recommendation</span>
      <strong>${escapeHtml(recommendation.label)}</strong>
      ${recommendation.explanation ? `<p>${escapeHtml(recommendation.explanation)}</p>` : ""}
    </article>
  `;
}

function updateAgentStatuses(agentEvents, mode) {
  const statuses = {
    CEO: "Pending",
    CTO: "Pending",
    CFO: "Pending",
    CMO: "Pending",
  };

  if (mode === "running") {
    statuses.CEO = "Active";
  }

  if (mode === "complete") {
    agentEvents.forEach((event) => {
      const response = event.response || {};
      const agent = normalizeAgent(response.agent);
      if (statuses[agent] !== undefined) {
        statuses[agent] = response.decision === "revise" ? "Revision Requested" : "Complete";
      }
      const routeTo = normalizeAgent(response.route_to);
      if (response.decision === "revise" && statuses[routeTo] !== undefined) {
        statuses[routeTo] = "Revision Requested";
      }
    });

    agentEvents.forEach((event) => {
      const agent = normalizeAgent(event.response?.agent);
      if (statuses[agent] === "Revision Requested") {
        statuses[agent] = "Complete";
      }
    });
  }

  agentStatusChips.forEach((chip) => {
    const agent = chip.dataset.agentChip;
    const status = statuses[agent] || "Pending";
    const statusElement = chip.querySelector("small");
    chip.classList.remove("pending", "active", "complete", "revision-requested");
    chip.classList.add(statusClass(status));
    if (statusElement) {
      statusElement.textContent = status;
    }
  });
}

function formatPlanValue(value) {
  if (Array.isArray(value)) {
    return `<ul>${value.map((item) => `<li>${formatNestedValue(item)}</li>`).join("")}</ul>`;
  }

  if (value && typeof value === "object") {
    const rows = Object.entries(value)
      .map(([key, item]) => {
        const label = humanize(key);
        return `
          <div class="object-row">
            <span>${escapeHtml(label)}</span>
            <div>${formatNestedValue(item, shouldFormatCurrency(key))}</div>
          </div>
        `;
      })
      .join("");
    return `<div class="object-table">${rows}</div>`;
  }

  return `<p>${escapeHtml(formatScalar(value))}</p>`;
}

function formatNestedValue(value, currency = false) {
  if (Array.isArray(value)) {
    return `<ul>${value.map((item) => `<li>${formatNestedValue(item, currency)}</li>`).join("")}</ul>`;
  }

  if (value && typeof value === "object") {
    return `<div class="nested-object">${formatPlanValue(value)}</div>`;
  }

  return escapeHtml(formatScalar(value, currency));
}

function renderState(state) {
  const visibleKeys = [
    ["startup_idea", "Startup Idea"],
    ["business_strategy", "Business Strategy"],
    ["technology_plan", "Technology Plan"],
    ["financial_plan", "Financial Plan"],
    ["marketing_plan", "Marketing Plan"],
    ["status", "Status"],
    ["revision_count", "Revision Count"],
  ];

  stateList.innerHTML = visibleKeys
    .map(([key, label]) => {
      const value = state[key];
      const emptyMessage =
        key === "marketing_plan"
          ? "Marketing plan was not generated during this orchestration run."
          : "Not created yet";

      const shouldCollapse = ["business_strategy", "technology_plan", "financial_plan", "marketing_plan"].includes(key);

      if (!shouldCollapse && isPrimitiveDisplay(value)) {
        return `
          <article class="state-item">
            <div class="state-summary">
              <span class="state-key">${escapeHtml(label)}</span>
              <p>${escapeHtml(value === "" || value === undefined || value === null ? emptyMessage : formatScalar(value))}</p>
            </div>
          </article>
        `;
      }

      if (value === "" || value === undefined || value === null) {
        return `
          <article class="state-item">
            <div class="state-summary">
              <span class="state-key">${escapeHtml(label)}</span>
              <p>${escapeHtml(emptyMessage)}</p>
            </div>
          </article>
        `;
      }

      return `
        <details class="state-item">
          <summary>
            <span class="state-key">${escapeHtml(label)}</span>
            <span>View State</span>
          </summary>
          <pre>${escapeHtml(JSON.stringify(parseMaybeJson(value) || value, null, 2))}</pre>
        </details>
      `;
    })
    .join("");
}

function showError(message) {
  results.classList.add("hidden");
  emptyState.classList.add("hidden");
  runningPanel.classList.add("hidden");
  errorCard.classList.remove("hidden");
  errorMessage.textContent = sanitizeError(message);
  statusMetric.textContent = "Error";
  setStatus("Error", "error");
}

function routeNodes(routes, agentEvents) {
  if (routes.length) {
    const nodes = [normalizeAgent(routes[0].from)];
    routes.forEach((route) => nodes.push(normalizeAgent(route.to)));
    const lastEvent = agentEvents[agentEvents.length - 1]?.response;
    if (lastEvent?.route_to === "FINAL" && nodes[nodes.length - 1] !== "FINAL") {
      nodes.push("FINAL");
    }
    return nodes;
  }

  if (agentEvents.length) {
    const nodes = agentEvents.map((event) => normalizeAgent(event.response?.agent));
    const finalRoute = normalizeAgent(agentEvents[agentEvents.length - 1].response?.route_to);
    if (finalRoute && nodes[nodes.length - 1] !== finalRoute) {
      nodes.push(finalRoute);
    }
    return nodes;
  }

  return [];
}

function flowNode(agent) {
  return `
    <span class="flow-node ${escapeAttr(agentProfiles[agent]?.className || "unknown")}">
      ${agentIcon(agent)}
      <span>${escapeHtml(agent)}</span>
    </span>
  `;
}

function agentBadge(agent) {
  return `
    <span class="agent-badge ${escapeAttr(agentProfiles[agent]?.className || "unknown")}">
      ${agentIcon(agent)}
      <span>${escapeHtml(agent)}</span>
    </span>
  `;
}

function agentIcon(agent) {
  const icon = agentProfiles[agent]?.icon || "briefcase";
  const icons = {
    briefcase: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v1"/><rect x="3" y="6" width="18" height="14" rx="2"/><path d="M3 12h18M9 12v2m6-2v2"/></svg>',
    code: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m8 9-4 3 4 3m8-6 4 3-4 3M14 5l-4 14"/></svg>',
    chart: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 19V5m0 14h16M8 16v-5m4 5V8m4 8v-3"/></svg>',
    megaphone: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 13h3l9 4V7l-9 4H4v2Zm3 0 1 5h3"/><path d="M19 9c1 1 1 5 0 6"/></svg>',
    check: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>',
  };
  return icons[icon];
}

function normalizePlan(rawPlan) {
  const parsed = parseMaybeJson(rawPlan);
  if (parsed) {
    return parsed;
  }
  return parseKeyValuePlan(String(rawPlan || ""));
}

function parseKeyValuePlan(rawPlan) {
  const result = {};
  const headings = planSections.map(([heading]) => heading).concat(["Startup Name", "Final Recommendation"]);
  const headingMap = new Map(headings.map((heading) => [normalizeHeading(heading), heading]));
  const lines = String(rawPlan)
    .split(/\r?\n/)
    .map((line) => line.trim());
  let activeHeading = null;
  let buffer = [];

  const flush = () => {
    if (activeHeading) {
      result[activeHeading] = buffer.join("\n").trim();
    }
  };

  lines.forEach((line) => {
    if (!line) {
      if (activeHeading && buffer.length) {
        buffer.push("");
      }
      return;
    }

    const colonMatch = line.match(/^([^:]{2,80}):\s*(.+)$/);
    if (colonMatch && headingMap.has(normalizeHeading(colonMatch[1]))) {
      flush();
      activeHeading = headingMap.get(normalizeHeading(colonMatch[1]));
      buffer = [colonMatch[2].trim()];
      return;
    }

    const normalizedLine = normalizeHeading(line);
    if (headingMap.has(normalizedLine)) {
      flush();
      activeHeading = headingMap.get(normalizedLine);
      buffer = [];
      return;
    }

    if (activeHeading) {
      buffer.push(line);
    }
  });

  flush();
  return result;
}

function extractRecommendation(rawPlan) {
  const parsed = normalizePlan(rawPlan);
  const rawValue =
    parsed?.["Final Recommendation"] ??
    parsed?.final_recommendation ??
    String(rawPlan || "").match(/Final Recommendation:\s*([^\n]+)/i)?.[1] ??
    "";
  const value = formatInlineValue(rawValue).trim();
  const label = normalizeRecommendation(value);
  const className = label === "GO" ? "go" : label === "NO-GO" ? "no-go" : label === "REVISE" ? "revise" : "neutral";
  const explanation = value === label ? "" : "";
  return { label, className, explanation };
}

function normalizeRecommendation(value) {
  const normalized = String(value || "").trim().toUpperCase();
  return ["GO", "REVISE", "NO-GO"].includes(normalized) ? normalized : "-";
}

function statusClass(status) {
  return normalizeHeading(status).replace(/\s+/g, "-");
}

function valueByKeys(object, keys) {
  for (const key of keys) {
    if (Object.prototype.hasOwnProperty.call(object, key)) {
      return object[key];
    }
  }
  return undefined;
}

function parseMaybeJson(value) {
  if (typeof value !== "string") {
    return value && typeof value === "object" ? value : null;
  }
  try {
    return JSON.parse(value);
  } catch {
    return null;
  }
}

function isPrimitiveDisplay(value) {
  if (value === "" || value === undefined || value === null) {
    return true;
  }
  const parsed = parseMaybeJson(value);
  return !parsed || typeof parsed !== "object";
}

function formatInlineValue(value) {
  const parsed = parseMaybeJson(value);
  if (parsed && typeof parsed === "object") {
    return Object.entries(parsed)
      .map(([key, item]) => `${humanize(key)}: ${formatScalar(item, shouldFormatCurrency(key))}`)
      .join("; ");
  }
  return formatScalar(value);
}

function formatScalar(value, currency = false) {
  if (value === null || value === undefined) {
    return "";
  }
  if (typeof value === "number") {
    return formatNumber(value, currency);
  }
  if (typeof value !== "string") {
    return String(value);
  }
  const trimmed = value.trim();
  if (/^\$?\d+(?:,\d{3})*(?:\.\d+)?$/.test(trimmed)) {
    return formatNumber(trimmed, currency || trimmed.startsWith("$"));
  }
  return trimmed;
}

function formatNumber(value, currency = false) {
  const numeric = Number(String(value).replace(/[$,]/g, ""));
  if (!Number.isFinite(numeric)) {
    return String(value);
  }
  const options = Number.isInteger(numeric) ? { maximumFractionDigits: 0 } : { maximumFractionDigits: 2 };
  const formatted = numeric.toLocaleString("en-US", options);
  return currency ? `$${formatted}` : formatted;
}

function shouldFormatCurrency(key) {
  return /(cost|price|revenue|budget|expense|salary|staffing|equipment|software|total|financial|break.?even|runway|cash)/i.test(String(key));
}

function startupNameFromIdea(idea) {
  if (!idea) {
    return "Startup Plan";
  }
  return idea
    .replace(/^(create|build|make|launch|design)\s+(an?|the)?\s*/i, "")
    .split(/\s+/)
    .slice(0, 3)
    .join(" ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function normalizeAgent(agent) {
  return String(agent || "").toUpperCase() || "CEO";
}

function setStatus(text, mode) {
  statusPill.textContent = text;
  statusDot.className = `status-dot ${mode}`;
}

function titleCase(value) {
  return String(value).slice(0, 1).toUpperCase() + String(value).slice(1);
}

function humanize(value) {
  return String(value)
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function normalizeHeading(value) {
  return String(value).trim().replace(/:$/, "").toLowerCase().replace(/[_-]+/g, " ").replace(/\s+/g, " ");
}

function sanitizeError(value) {
  return String(value || "Unknown error.")
    .replace(/\s+File\s+"[^"]+".*/gs, "")
    .replace(/\s+Traceback\s+\(most recent call last\).*/gs, "")
    .slice(0, 260);
}

function escapeAttr(value) {
  return String(value).replace(/[^a-z0-9_-]/gi, "");
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}
