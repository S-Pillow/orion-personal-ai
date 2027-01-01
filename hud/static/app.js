"use strict";

import { installCorePresence } from "./core-state.js";
import { installLivingFace } from "./living-face.js";
import { renderMemoryVersion } from "./memory-version.js";
import { installObservatorySky } from "./observatory-sky.js";
import { installWorkspaceController } from "./workspace-state.js";
import { installSummonController } from "./summon-state.js";
import {
  RUN_LOCATOR_KEY,
  classifyReconnectRunStatus,
  encodeRunLocator,
  parseRunLocator,
} from "./reconnect-state.js";
import {
  ACCEPTED_BASELINE,
  classifyAuthority,
  createProvenanceState,
  displayProvenanceValue,
  observeCompletionRuntime,
} from "./provenance-state.js";

const $ = (id) => document.getElementById(id);

const ui = {
  observatorySky: $("observatorySky"),
  bridgeStatus: $("bridgeStatus"),
  hermesStatus: $("hermesStatus"),
  originStatus: $("originStatus"),
  authorityStatus: $("authorityStatus"),
  sourceStatus: $("sourceStatus"),
  memoryUseStatus: $("memoryUseStatus"),
  bridgeValue: $("bridgeValue"),
  hermesValue: $("hermesValue"),
  credentialValue: $("credentialValue"),
  clock: $("clock"),
  sessionSelect: $("sessionSelect"),
  newSession: $("newSession"),
  sessionMeta: $("sessionMeta"),
  lifecycleValue: $("lifecycleValue"),
  coreStage: $("coreStage"),
  coreState: $("coreState"),
  coreDetail: $("coreDetail"),
  workspaceShell: $("workspaceShell"),
  workspaceContext: $("workspaceContext"),
  reminderAuthorityBadge: $("reminderAuthorityBadge"),
  reminderWorkspaceStatus: $("reminderWorkspaceStatus"),
  reminderCreateForm: $("reminderCreateForm"),
  reminderTitleInput: $("reminderTitleInput"),
  reminderMessageInput: $("reminderMessageInput"),
  reminderScheduleInput: $("reminderScheduleInput"),
  reminderCreateButton: $("reminderCreateButton"),
  reminderFormStatus: $("reminderFormStatus"),
  reminderRefreshButton: $("reminderRefreshButton"),
  reminderCount: $("reminderCount"),
  reminderList: $("reminderList"),
  workspaceOrigin: $("workspaceOrigin"),
  workspaceProvider: $("workspaceProvider"),
  workspaceModel: $("workspaceModel"),
  workspaceProvenanceEvidence: $("workspaceProvenanceEvidence"),
  workspaceSource: $("workspaceSource"),
  workspaceMemoryUse: $("workspaceMemoryUse"),
  workspaceAuthority: $("workspaceAuthority"),
  workspaceBaseline: $("workspaceBaseline"),
  workspaceBridge: $("workspaceBridge"),
  workspaceHermes: $("workspaceHermes"),
  workspaceReadiness: $("workspaceReadiness"),
  workspaceCredential: $("workspaceCredential"),
  workspaceLifecycle: $("workspaceLifecycle"),
  workspaceSession: $("workspaceSession"),
  workspaceCoreState: $("workspaceCoreState"),
  workspaceCapSessions: $("workspaceCapSessions"),
  workspaceCapStop: $("workspaceCapStop"),
  workspaceCapApproval: $("workspaceCapApproval"),
  workspaceCapStream: $("workspaceCapStream"),
  workspaceSkills: $("workspaceSkills"),
  workspaceJobs: $("workspaceJobs"),
  summonPanel: $("summonPanel"),
  summonTitle: $("summonTitle"),
  summonKind: $("summonKind"),
  summonSource: $("summonSource"),
  summonBody: $("summonBody"),
  summonLink: $("summonLink"),
  summonDismiss: $("summonDismiss"),
  transcript: $("transcript"),
  composer: $("composer"),
  messageInput: $("messageInput"),
  sendButton: $("sendButton"),
  stopButton: $("stopButton"),
  activity: $("activity"),
  actionEvidencePanel: $("actionEvidencePanel"),
  actionStateBadge: $("actionStateBadge"),
  actionSummary: $("actionSummary"),
  actionOperation: $("actionOperation"),
  actionTarget: $("actionTarget"),
  actionExecution: $("actionExecution"),
  actionRecovery: $("actionRecovery"),
  actionDiffWrap: $("actionDiffWrap"),
  actionDiff: $("actionDiff"),
  actionEvidenceList: $("actionEvidenceList"),
  actionTechnical: $("actionTechnical"),
  actionTechnicalList: $("actionTechnicalList"),
  approvalPanel: $("approvalPanel"),
  approvalTitle: $("approvalTitle"),
  approvalEffect: $("approvalEffect"),
  approvalTarget: $("approvalTarget"),
  approvalCommand: $("approvalCommand"),
  approvalDetail: $("approvalDetail"),
  approvalActions: $("approvalActions"),
  capSessions: $("capSessions"),
  capStop: $("capStop"),
  capApproval: $("capApproval"),
  capStream: $("capStream"),
  skillCount: $("skillCount"),
  jobCount: $("jobCount"),
  footerSession: $("footerSession"),
};

const state = {
  sessionId: localStorage.getItem("orion.hermesSession") || "",
  activeRunId: "",
  // A matching browser locator may block competing turns while reconnect
  // status is unresolved, but it never proves a run is active or grants STOP.
  reconnectInterlockRunId: "",
  streaming: false,
  approvalEvent: null,
  actionProjection: null,
  actionEvidence: [],
  historyRequestId: 0,
  evidenceRequestId: 0,
  reconnectRequestId: 0,
  reminderBusy: false,
  reminderCreateAvailable: false,
  reminderMutationBlocked: false,
  reminderReadGeneration: 0,
  reminderReadSequence: 0,
  reminderReadControllers: new Set(),
  reminderUncertaintySequence: 0,
  reminderUncertaintyToken: null,
  provenance: createProvenanceState(),
};

function readRunLocator(sessionId = state.sessionId) {
  const raw = sessionStorage.getItem(RUN_LOCATOR_KEY) || "";
  return parseRunLocator(raw, sessionId);
}

function armReconnectInterlockFromLocator() {
  if (!state.sessionId || state.activeRunId) return false;
  const locator = readRunLocator();
  if (!locator) return false;
  state.reconnectInterlockRunId = locator.runId;
  return true;
}

function rememberRunLocator(sessionId, runId) {
  const encoded = encodeRunLocator(sessionId, runId);
  if (!encoded) return false;
  sessionStorage.setItem(RUN_LOCATOR_KEY, encoded);
  return true;
}

function clearRunLocator(expectedRunId = "") {
  if (!expectedRunId) {
    sessionStorage.removeItem(RUN_LOCATOR_KEY);
    state.reconnectInterlockRunId = "";
    return;
  }
  const current = parseRunLocator(
    sessionStorage.getItem(RUN_LOCATOR_KEY) || "",
  );
  if (current?.runId === expectedRunId) {
    sessionStorage.removeItem(RUN_LOCATOR_KEY);
    if (state.reconnectInterlockRunId === expectedRunId) {
      state.reconnectInterlockRunId = "";
    }
  }
}

const corePresence = installCorePresence(
  ui.coreStage,
  ui.coreState,
);

const observatorySky = installObservatorySky(
  ui.observatorySky,
  ui.coreStage.querySelector(".core-visual"),
);

// Presentation only: follows the Core state above and the elements named here.
const livingFace = installLivingFace(ui.coreStage, {
  workspace: ui.workspaceShell,
  chat: ui.transcript,
  work: ui.activity,
  question: ui.approvalPanel,
  composer: ui.messageInput,
  onMove: observatorySky.shift,
});

const workspaceController = installWorkspaceController(
  ui.workspaceShell,
  {
    buttons: [
      ...document.querySelectorAll("[data-workspace-target]"),
    ],
    panes: [
      ...document.querySelectorAll("[data-workspace-pane]"),
    ],
    contextNode: ui.workspaceContext,
  },
);

const summonController = installSummonController({
  panel: ui.summonPanel,
  titleNode: ui.summonTitle,
  kindNode: ui.summonKind,
  sourceNode: ui.summonSource,
  bodyNode: ui.summonBody,
  linkNode: ui.summonLink,
  dismissButton: ui.summonDismiss,
  workspaceController,
  coreStage: ui.coreStage,
  onShow(panel) {
    if (!state.approvalEvent) corePresence.lookAt(panel);
  },
});

// Presentation shell only. No agent/browser transport or new runtime authority
// is granted here; a bounded display-tool seam must call show() explicitly.
void summonController;

function syncProvenancePresentation() {
  const provenance = state.provenance || createProvenanceState();
  const authority = classifyAuthority({
    streaming: state.streaming,
    approvalPending: Boolean(state.approvalEvent),
    activeRunId: state.activeRunId,
  });

  const origin = displayProvenanceValue(provenance.origin);
  const provider = displayProvenanceValue(provenance.provider);
  const model = displayProvenanceValue(provenance.model);
  const evidence = displayProvenanceValue(
    provenance.evidenceClass,
  );
  const source = displayProvenanceValue(provenance.source);
  const memoryUse = displayProvenanceValue(
    provenance.memoryUse,
  );

  ui.originStatus.textContent = `ORIGIN \u00b7 ${origin}`;
  ui.originStatus.dataset.provenanceOrigin = origin;

  ui.authorityStatus.textContent =
    `AUTHORITY \u00b7 ${authority}`;
  ui.authorityStatus.dataset.authorityState = authority;

  ui.sourceStatus.textContent = `SOURCE \u00b7 ${source}`;
  ui.memoryUseStatus.textContent =
    `MEMORY USE \u00b7 ${memoryUse}`;

  ui.workspaceOrigin.textContent = origin;
  ui.workspaceProvider.textContent = provider;
  ui.workspaceModel.textContent = model;
  ui.workspaceProvenanceEvidence.textContent = evidence;
  ui.workspaceSource.textContent = source;
  ui.workspaceMemoryUse.textContent = memoryUse;
  ui.workspaceAuthority.textContent = authority;
  ui.workspaceBaseline.textContent =
    `${ACCEPTED_BASELINE.model} / ` +
    `${ACCEPTED_BASELINE.provider} / ` +
    `${ACCEPTED_BASELINE.origin}`;
}
function textOrDash(node) {
  const value = String(node?.textContent || "").trim();
  return value || "\u2014";
}

function syncSystemWorkspace() {
  ui.workspaceBridge.textContent = textOrDash(ui.bridgeValue);
  ui.workspaceHermes.textContent = textOrDash(ui.hermesValue);
  ui.workspaceCredential.textContent = textOrDash(
    ui.credentialValue,
  );
  ui.workspaceLifecycle.textContent = textOrDash(
    ui.lifecycleValue,
  );

  ui.workspaceSession.textContent = state.sessionId
    ? state.sessionId
    : "none";

  ui.workspaceCoreState.textContent = textOrDash(ui.coreState);
  ui.workspaceCapSessions.textContent = textOrDash(
    ui.capSessions,
  );
  ui.workspaceCapStop.textContent = textOrDash(ui.capStop);
  ui.workspaceCapApproval.textContent = textOrDash(
    ui.capApproval,
  );
  ui.workspaceCapStream.textContent = textOrDash(ui.capStream);
  ui.workspaceSkills.textContent = textOrDash(ui.skillCount);
  ui.workspaceJobs.textContent = textOrDash(ui.jobCount);
}

function setCore(name, detail = "") {
  ui.coreState.textContent = name;
  ui.workspaceCoreState.textContent = name;
  if (detail) ui.coreDetail.textContent = detail;
  corePresence.update(name);
}

function setHermesOnline(online, degraded = false) {
  const isDegraded = online && degraded;

  ui.hermesStatus.classList.toggle("offline", !online);
  ui.hermesStatus.classList.toggle("degraded", isDegraded);

  let label = "HERMES OFFLINE";
  let value = "offline";

  if (online && isDegraded) {
    label = "HERMES DEGRADED";
    value = "degraded";
  } else if (online) {
    label = "HERMES ONLINE";
    value = "online";
  }

  ui.hermesStatus.innerHTML = "<i></i> " + label;
  ui.hermesValue.textContent = value;
  syncSystemWorkspace();
}

function updateRunControls() {
  const running = Boolean(state.activeRunId);
  const reconnectBlocked = Boolean(state.reconnectInterlockRunId);
  const busy = state.streaming || running || reconnectBlocked;
  ui.composer.dataset.runState = running ? "running" : "idle";
  ui.stopButton.disabled = !running;
  ui.stopButton.hidden = !running;
  ui.sendButton.disabled = busy;
  ui.sendButton.hidden = running;
  ui.newSession.disabled = busy;
  ui.sessionSelect.disabled = busy;
  syncProvenancePresentation();
}

function formatClock() {
  const fixtureClock =
    document.documentElement.dataset.fixtureClock || "";
  if (fixtureClock) {
    ui.clock.textContent = fixtureClock;
    return;
  }
  ui.clock.textContent = new Date().toLocaleTimeString([], {
    hour12: false,
    hour: "2-digit",
    minute: "2-digit",
  });
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...(options.headers || {}),
    },
  });
  const text = await response.text();
  let payload = null;
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = { raw: text.slice(0, 600) };
    }
  }
  if (!response.ok) {
    const error = new Error(payload?.message || payload?.error || `HTTP ${response.status}`);
    error.status = response.status;
    error.payload = payload;
    throw error;
  }
  return payload;
}

function arrayFrom(payload, keys) {
  if (Array.isArray(payload)) return payload;
  for (const key of keys) {
    if (Array.isArray(payload?.[key])) return payload[key];
  }
  return [];
}

function extractId(payload) {
  return String(payload?.session?.id || payload?.id || payload?.session_id || "");
}


function setReminderWorkspaceStatus(message, tone = "neutral") {
  ui.reminderWorkspaceStatus.textContent = String(message || "");
  ui.reminderWorkspaceStatus.dataset.tone = tone;
}

function setReminderFormStatus(message, tone = "neutral") {
  ui.reminderFormStatus.textContent = String(message || "");
  ui.reminderFormStatus.dataset.tone = tone;
}

function syncReminderMutationControls() {
  const mutationDisabled =
    state.reminderBusy || state.reminderMutationBlocked;

  ui.reminderCreateButton.disabled = mutationDisabled || !state.reminderCreateAvailable;
  ui.reminderRefreshButton.disabled = state.reminderBusy;

  for (const button of ui.reminderList.querySelectorAll(
    '[data-reminder-action="pause"], ' +
    '[data-reminder-action="resume"], ' +
    '[data-reminder-action="cancel"]',
  )) {
    button.disabled = mutationDisabled;
  }
}

function invalidateReminderReads() {
  state.reminderReadGeneration += 1;
  for (const controller of state.reminderReadControllers) {
    controller.abort();
  }
  state.reminderReadControllers.clear();
  return state.reminderReadGeneration;
}

function reminderMutationOutcomeIsUncertain(error) {
  if (error?.payload?.mutation_outcome === "uncertain") {
    return true;
  }

  if (
    error?.status === 503 &&
    error?.payload?.error === "reminders_unavailable"
  ) {
    return false;
  }

  return !Number.isInteger(error?.status) || error.status >= 500;
}

async function reconcileUncertainReminderMutation(label) {
  const token = ++state.reminderUncertaintySequence;
  state.reminderUncertaintyToken = token;
  state.reminderMutationBlocked = true;
  invalidateReminderReads();
  syncReminderMutationControls();

  const reconciled = await refreshReminders({
    reconciliationToken: token,
  });
  const message = reconciled
    ? `${label} outcome uncertain // Hermes state refreshed; verify before retrying`
    : `${label} outcome uncertain // Hermes state not confirmed; do not retry until confirmed`;

  setReminderWorkspaceStatus(message, "error");
  return message;
}

function formatReminderTimestamp(value) {
  const raw = String(value || "").trim();
  if (!raw) return "—";

  const date = new Date(raw);
  if (Number.isNaN(date.getTime())) return raw;

  return date.toLocaleString([], {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function renderReminderEmpty(message, countText = "0") {
  ui.reminderList.replaceChildren();

  const empty = document.createElement("div");
  empty.className = "reminder-empty";
  empty.textContent = message;

  ui.reminderList.append(empty);
  ui.reminderCount.textContent = countText;
}

function appendReminderFact(list, label, value) {
  const row = document.createElement("div");
  const term = document.createElement("dt");
  const detail = document.createElement("dd");

  term.textContent = label;
  detail.textContent = String(value || "—");

  row.append(term, detail);
  list.append(row);
}

function reminderButton(label, action, reminderId) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "reminder-action";
  button.textContent = label;
  button.dataset.reminderAction = action;
  button.dataset.reminderId = reminderId;
  return button;
}

function renderReminderRuns(container, payload) {
  container.replaceChildren();

  const runs = Array.isArray(payload?.runs)
    ? payload.runs
    : [];

  if (!runs.length) {
    const empty = document.createElement("div");
    empty.className = "reminder-run-empty";
    empty.textContent = "No durable execution evidence yet.";
    container.append(empty);
    return;
  }

  for (const run of runs.slice(0, 10)) {
    const item = document.createElement("div");
    item.className = "reminder-run";

    const status = document.createElement("strong");
    status.textContent =
      String(run?.status || "unknown").toUpperCase();

    const when = document.createElement("span");
    when.textContent =
      formatReminderTimestamp(
        run?.finished_at ||
        run?.started_at ||
        run?.claimed_at ||
        run?.scheduled_at,
      );

    const detail = document.createElement("span");
    const parts = [];

    if (run?.id) parts.push(`Run ${run.id}`);
    if (run?.scheduled_at) parts.push(`due ${formatReminderTimestamp(run.scheduled_at)}`);
    if (run?.started_at) parts.push(`started ${formatReminderTimestamp(run.started_at)}`);
    if (run?.missed_count) parts.push(`${run.missed_count} missed`);
    if (!run?.delivery_outcome) parts.push("delivery not observed");
    if (run?.delivery_outcome) {
      parts.push(`delivery ${run.delivery_outcome}`);
    }

    if (run?.error_class) {
      parts.push(`error ${run.error_class}`);
    }

    detail.textContent =
      parts.length
        ? parts.join(" // ")
        : "No additional terminal detail.";

    item.append(status, when, detail);
    container.append(item);
  }
}

async function loadReminderRuns(
  reminderId,
  container,
  button,
) {
  button.disabled = true;
  button.textContent = "LOADING";

  try {
    const payload = await api(
      `/api/orion/reminders/${encodeURIComponent(reminderId)}/runs`,
    );
    renderReminderRuns(container, payload);
    container.hidden = false;
    button.textContent = "HIDE HISTORY";
    button.dataset.historyOpen = "true";
  } catch (error) {
    container.replaceChildren();

    const failure = document.createElement("div");
    failure.className = "reminder-run-error";
    failure.textContent =
      `History unavailable: ${error.message}`;

    container.append(failure);
    container.hidden = false;
    button.textContent = "HIDE HISTORY";
    button.dataset.historyOpen = "true";
  } finally {
    button.disabled = false;
  }
}

async function performReminderAction(
  reminder,
  action,
  button,
) {
  const reminderId = String(reminder?.id || "");
  if (
    !reminderId ||
    state.reminderBusy ||
    state.reminderMutationBlocked
  ) return;

  if (
    action === "cancel" &&
    !window.confirm(
      `Cancel reminder "${String(reminder?.title || reminderId)}"?`,
    )
  ) {
    return;
  }

  invalidateReminderReads();
  state.reminderBusy = true;
  button.disabled = true;
  syncReminderMutationControls();

  try {
    if (action === "cancel") {
      await api(
        `/api/orion/reminders/${encodeURIComponent(reminderId)}`,
        { method: "DELETE" },
      );
    } else {
      await api(
        `/api/orion/reminders/${encodeURIComponent(reminderId)}/${action}`,
        {
          method: "POST",
          body: JSON.stringify({}),
        },
      );
    }

    invalidateReminderReads();
    setReminderWorkspaceStatus(
      `Hermes ${action} accepted // refreshing authority`,
      "success",
    );

    await refreshReminders();
  } catch (error) {
    if (reminderMutationOutcomeIsUncertain(error)) {
      const label =
        action.charAt(0).toUpperCase() + action.slice(1);
      await reconcileUncertainReminderMutation(label);
    } else {
      invalidateReminderReads();
      setReminderWorkspaceStatus(
        `${action} failed // ${error.message}`,
        "error",
      );
    }
  } finally {
    state.reminderBusy = false;
    button.disabled = false;
    syncReminderMutationControls();
  }
}

function renderReminders(payload) {
  const reminders = Array.isArray(payload?.reminders)
    ? payload.reminders
    : [];

  ui.reminderList.replaceChildren();
  ui.reminderCount.textContent = String(reminders.length);

  const authority = String(
    payload?.authority || "hermes"
  ).toUpperCase();

  ui.reminderAuthorityBadge.textContent =
    `${authority} AUTHORITATIVE`;

  let schedulerLabel = "scheduler state unknown";
  let schedulerTone = "neutral";

  if (payload?.scheduler_active === true) {
    schedulerLabel = "scheduler active";
    schedulerTone = "success";
  } else if (payload?.scheduler_active === false) {
    schedulerLabel = "scheduler inactive";
    schedulerTone = "offline";
  }

  setReminderWorkspaceStatus(
    `${reminders.length} Orion reminder${
      reminders.length === 1 ? "" : "s"
    } observed from Hermes // ${schedulerLabel}`,
    schedulerTone,
  );

  if (!reminders.length) {
    renderReminderEmpty("No Orion reminders observed.");
    return;
  }

  for (const reminder of reminders) {
    const reminderId = String(reminder?.id || "");
    if (!reminderId) continue;

    const entry = document.createElement("article");
    entry.className = "reminder-entry";
    entry.dataset.reminderState =
      String(reminder?.state || "unknown");
    entry.dataset.reminderAttention =
      String(reminder?.attention || "none");

    const header = document.createElement("div");
    header.className = "reminder-entry-header";

    const titleWrap = document.createElement("div");

    const stateBadge = document.createElement("span");
    stateBadge.className = "reminder-state";
    stateBadge.textContent =
      String(reminder?.state || "unknown").toUpperCase();

    const title = document.createElement("h2");
    title.textContent =
      String(reminder?.title || "Untitled reminder");

    titleWrap.append(stateBadge, title);

    if (
      reminder?.attention &&
      reminder.attention !== "none"
    ) {
      const attention = document.createElement("span");
      attention.className = "reminder-attention";
      attention.textContent =
        String(reminder.attention).replaceAll("_", " ").toUpperCase() +
        (reminder.missed_count ? ` ×${reminder.missed_count}` : "");
      header.append(titleWrap, attention);
    } else {
      header.append(titleWrap);
    }

    const facts = document.createElement("dl");
    facts.className = "reminder-facts";

    appendReminderFact(
      facts,
      "Schedule",
      reminder?.schedule,
    );
    appendReminderFact(
      facts,
      "Next",
      formatReminderTimestamp(
        reminder?.next_scheduled_time,
      ),
    );
    appendReminderFact(
      facts,
      "Last run",
      reminder?.last_run_outcome || "not observed",
    );
    appendReminderFact(
      facts,
      "Delivery",
      reminder?.delivery_outcome || "not observed",
    );

    if (reminder?.error_class) {
      appendReminderFact(
        facts,
        "Error class",
        reminder.error_class,
      );
    }

    const actions = document.createElement("div");
    actions.className = "reminder-actions";

    const enabled = Boolean(reminder?.enabled);
    const mutable = reminder?.mutable !== false;
    const stateAction = enabled ? "pause" : "resume";

    const stateButton = reminderButton(
      enabled ? "PAUSE" : "RESUME",
      stateAction,
      reminderId,
    );

    const historyButton = reminderButton(
      "HISTORY",
      "history",
      reminderId,
    );

    const cancelButton = reminderButton(
      "CANCEL",
      "cancel",
      reminderId,
    );
    cancelButton.classList.add("danger");

    const history = document.createElement("div");
    history.className = "reminder-runs";
    history.hidden = true;

    stateButton.addEventListener("click", () => {
      performReminderAction(
        reminder,
        stateAction,
        stateButton,
      );
    });

    cancelButton.addEventListener("click", () => {
      performReminderAction(
        reminder,
        "cancel",
        cancelButton,
      );
    });

    historyButton.addEventListener("click", async () => {
      if (
        historyButton.dataset.historyOpen === "true"
      ) {
        history.hidden = true;
        historyButton.dataset.historyOpen = "false";
        historyButton.textContent = "HISTORY";
        return;
      }

      await loadReminderRuns(
        reminderId,
        history,
        historyButton,
      );
    });

    if (mutable) {
      actions.append(stateButton);
    }
    actions.append(historyButton);
    if (mutable) {
      actions.append(cancelButton);
    }

    entry.append(
      header,
      facts,
      actions,
      history,
    );

    ui.reminderList.append(entry);
  }
}

async function refreshReminders({ reconciliationToken = null } = {}) {
  const generation = state.reminderReadGeneration;
  const isReconciliation = Number.isInteger(reconciliationToken);

  if (state.reminderMutationBlocked && !isReconciliation) {
    setReminderWorkspaceStatus(
      "Mutation outcome uncertain // explicit Refresh required before retrying",
      "error",
    );
    syncReminderMutationControls();
    return false;
  }

  const readSequence = ++state.reminderReadSequence;
  const controller = new AbortController();
  state.reminderReadControllers.add(controller);

  try {
    const payload = await api("/api/orion/reminders", {
      cache: "no-store",
      signal: controller.signal,
    });

    if (generation !== state.reminderReadGeneration) {
      return false;
    }
    if (!isReconciliation && readSequence !== state.reminderReadSequence) {
      return false;
    }
    if (
      isReconciliation &&
      state.reminderUncertaintyToken !== reconciliationToken
    ) {
      return false;
    }

    state.reminderCreateAvailable = payload?.create_available === true;
    $("reminderDestination").textContent = state.reminderCreateAvailable
      ? "Delivery to the configured Discord channel."
      : "Creation unavailable. No Discord destination configured.";
    renderReminders(payload);

    if (isReconciliation) {
      state.reminderMutationBlocked = false;
      state.reminderUncertaintyToken = null;
    }

    syncReminderMutationControls();
    return true;
  } catch (error) {
    if (error?.name === "AbortError") {
      return false;
    }
    if (generation !== state.reminderReadGeneration) {
      return false;
    }
    if (!isReconciliation && readSequence !== state.reminderReadSequence) {
      return false;
    }
    if (
      isReconciliation &&
      state.reminderUncertaintyToken !== reconciliationToken
    ) {
      return false;
    }

    const unavailable = error?.status === 503;
    state.reminderCreateAvailable = false;
    $("reminderDestination").textContent = "Delivery destination unavailable.";

    setReminderWorkspaceStatus(
      unavailable
        ? "Reminder adapter unavailable // Hermes remains scheduler authority"
        : `Reminder refresh failed // ${error.message}`,
      unavailable ? "offline" : "error",
    );

    renderReminderEmpty(
      unavailable
        ? "Reminder controls are unavailable in this bridge host."
        : "Unable to refresh reminders.",
      "—",
    );
    syncReminderMutationControls();
    return false;
  } finally {
    state.reminderReadControllers.delete(controller);
  }
}

async function submitReminder(event) {
  event.preventDefault();

  if (!state.reminderCreateAvailable || state.reminderBusy || state.reminderMutationBlocked) return;

  const body = {
    title: ui.reminderTitleInput.value.trim(),
    message: ui.reminderMessageInput.value.trim(),
    schedule: ui.reminderScheduleInput.value.trim(),
  };

  if (!body.title || !body.message || !body.schedule) {
    setReminderFormStatus(
      "Title, reminder text, and schedule are required.",
      "error",
    );
    return;
  }

  invalidateReminderReads();
  state.reminderBusy = true;
  syncReminderMutationControls();

  setReminderFormStatus(
    "Creating with Hermes...",
    "working",
  );

  try {
    await api("/api/orion/reminders", {
      method: "POST",
      body: JSON.stringify(body),
    });

    ui.reminderCreateForm.reset();

    invalidateReminderReads();
    setReminderFormStatus(
      "Reminder created. Hermes is authoritative.",
      "success",
    );

    await refreshReminders();
  } catch (error) {
    if (reminderMutationOutcomeIsUncertain(error)) {
      const message =
        await reconcileUncertainReminderMutation("Create");
      setReminderFormStatus(message, "error");
    } else {
      invalidateReminderReads();
      setReminderFormStatus(
        `Create failed: ${error.message}`,
        "error",
      );
    }
  } finally {
    state.reminderBusy = false;
    syncReminderMutationControls();
  }
}

function messageText(message) {
  const content = message?.content;
  if (typeof content === "string") return content;
  if (Array.isArray(content)) {
    return content
      .map((part) => {
        if (typeof part === "string") return part;
        return part?.text || part?.content || "";
      })
      .filter(Boolean)
      .join("\n");
  }
  return String(message?.text || "");
}

function clearTranscript() {
  ui.transcript.replaceChildren();
}

function showTranscriptEmpty(text, title = "Your conversation starts here") {
  clearTranscript();
  const wrap = document.createElement("div");
  wrap.className = state.sessionId ? "empty-state" : "empty-state no-session";
  const strong = document.createElement("strong");
  strong.textContent = state.sessionId ? title : "A place to think things through.";
  const span = document.createElement("span");
  span.textContent = text;
  wrap.append(strong, span);
  ui.transcript.append(wrap);
}

function formatMessageTime(value) {
  if (typeof value !== "string" || !value.trim()) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });
}

function appendInlineFormatting(parent, value) {
  const text = String(value || "");
  // Bold, code, then *italic* only where the stars hug the words, so "2 * 3" stays as typed.
  const pattern = /(\*\*[^*\n]+\*\*|\`[^\`\n]+\`|(?<![\w*])\*(?![\s*])[^*\n]*[^*\s]\*(?![\w*]))/g;
  let cursor = 0;
  let match;
  while ((match = pattern.exec(text)) !== null) {
    if (match.index > cursor) {
      parent.append(document.createTextNode(text.slice(cursor, match.index)));
    }
    const token = match[0];
    const bold = token.startsWith("**");
    const tag = bold ? "strong" : token.startsWith("*") ? "em" : "code";
    const node = document.createElement(tag);
    node.textContent = bold ? token.slice(2, -2) : token.slice(1, -1);
    parent.append(node);
    cursor = match.index + token.length;
  }
  if (cursor < text.length) {
    parent.append(document.createTextNode(text.slice(cursor)));
  }
}

function renderMessageContent(container, value) {
  container.replaceChildren();
  const lines = String(value || "").replace(/\r\n?/g, "\n").split("\n");
  let paragraph = [];
  let list = null;

  function flushParagraph() {
    if (!paragraph.length) return;
    const p = document.createElement("p");
    p.className = "message-plain-line";
    appendInlineFormatting(p, paragraph.join("\n"));
    container.append(p);
    paragraph = [];
  }

  function closeList() {
    list = null;
  }

  for (const line of lines) {
    const heading = line.match(/^(#{2,3})\s+(.+)$/);
    const divider = /^\s*([-*_])(?:\s*\1){2,}\s*$/.test(line);
    const bullet = !divider && line.match(/^\s*[-*]\s+(.+)$/);
    const numbered = line.match(/^\s*(\d{1,6})\.\s+(.+)$/);

    if (divider) {
      flushParagraph();
      closeList();
      container.append(document.createElement("hr"));
      continue;
    }

    if (heading) {
      flushParagraph();
      closeList();
      const h = document.createElement(
        heading[1].length === 2 ? "h2" : "h3",
      );
      appendInlineFormatting(h, heading[2]);
      container.append(h);
      continue;
    }

    if (bullet || numbered) {
      flushParagraph();
      const ordered = Boolean(numbered);
      const tag = ordered ? "ol" : "ul";
      if (!list || list.tagName.toLowerCase() !== tag) {
        list = document.createElement(tag);
        // Text or sub-points between items split a list. Keep its own numbers.
        if (ordered && Number(numbered[1]) !== 1) {
          list.setAttribute("start", String(Number(numbered[1])));
        }
        container.append(list);
      }
      const item = document.createElement("li");
      appendInlineFormatting(item, ordered ? numbered[2] : bullet[1]);
      list.append(item);
      continue;
    }

    if (!line.trim()) {
      // A blank line between two items does not end their list.
      flushParagraph();
      continue;
    }

    closeList();
    paragraph.push(line);
  }

  flushParagraph();
}

function appendMessage(role, text = "", meta = {}) {
  // Every message entry path (including an incoming stream) ends the welcome state.
  ui.transcript.querySelectorAll(".empty-state").forEach((empty) => empty.remove());
  const isUser = role === "user";
  const article = document.createElement("article");
  article.className = `message ${isUser ? "user" : "assistant"}`;

  const avatar = document.createElement("span");
  avatar.className = "message-avatar";
  avatar.setAttribute("aria-hidden", "true");
  avatar.textContent = "";
  avatar.dataset.speaker = isUser ? "user" : "orion";

  const content = document.createElement("div");
  content.className = "message-content";

  const header = document.createElement("div");
  header.className = "message-header";

  const label = document.createElement("span");
  label.className = "message-role";
  label.textContent = isUser ? "You" : "Orion";

  const time = document.createElement("time");
  time.className = "message-time";
  const displayTime = formatMessageTime(meta.createdAt);
  time.textContent = displayTime;
  if (!displayTime) time.hidden = true;

  header.append(label, time);

  const body = document.createElement("div");
  body.className = "message-body";
  renderMessageContent(body, text);

  content.append(header, body);
  article.append(avatar, content);
  ui.transcript.append(article);
  ui.transcript.scrollTop = ui.transcript.scrollHeight;
  return body;
}

function renderMessages(payload) {
  const messages = arrayFrom(payload, ["messages", "items", "data"]);
  const visible = messages
    .filter((m) => m && (m.role === "user" || m.role === "assistant"))
    .map((m) => ({
      role: m.role,
      text: messageText(m),
      createdAt:
        m.created_at ||
        m.createdAt ||
        "",
    }))
    .filter((m) => m.text.trim().length > 0);

  if (!visible.length) {
    showTranscriptEmpty("Session is ready. Send the first message.");
    return;
  }

  clearTranscript();
  for (const message of visible) {
    appendMessage(
      message.role,
      message.text,
      { createdAt: message.createdAt },
    );
  }
}

function sessionTitle(item) {
  return String(item?.title || item?.name || item?.id || "Hermes session");
}

async function refreshSessions({ loadCurrent = true } = {}) {
  const requestedSessionId = state.sessionId;
  try {
    const payload = await api("/api/orion/sessions");
    // A discovery response must not unlink a session selected or started since
    // the request, nor replace controls belonging to a live streamed turn.
    if (state.sessionId !== requestedSessionId || state.streaming) return;
    const sessions = arrayFrom(payload, ["sessions", "items", "data"]);
    const previous = state.sessionId;
    ui.sessionSelect.replaceChildren();
    const none = document.createElement("option");
    none.value = "";
    none.textContent = "No session selected";
    ui.sessionSelect.append(none);

    for (const item of sessions) {
      const id = String(item?.id || item?.session_id || "");
      if (!id) continue;
      const option = document.createElement("option");
      option.value = id;
      option.textContent = sessionTitle(item);
      ui.sessionSelect.append(option);
    }

    if (previous && [...ui.sessionSelect.options].some((o) => o.value === previous)) {
      ui.sessionSelect.value = previous;
    } else if (previous) {
      state.sessionId = "";
      state.activeRunId = "";
      clearRunLocator();
      clearActionProjection();
      hideApproval();
      state.provenance = createProvenanceState();
      syncProvenancePresentation();
      localStorage.removeItem("orion.hermesSession");
      showTranscriptEmpty("Choose a conversation in Session, or use + to start a new one.");
      updateRunControls();
    }

    syncSessionLabels();
    if (loadCurrent && state.sessionId) await loadMessages();
  } catch (error) {
    if (state.sessionId !== requestedSessionId || state.streaming) return;
    ui.sessionMeta.textContent = `Session list unavailable: ${error.message}`;
  }
}

function syncSessionLabels() {
  ui.footerSession.textContent = state.sessionId ? `SESSION ${state.sessionId}` : "NO SESSION";
  ui.sessionMeta.textContent = state.sessionId
    ? `Hermes SessionDB // ${state.sessionId}`
    : "Hermes SessionDB is authoritative.";
  syncSystemWorkspace();
}

const ACTION_TECHNICAL_FIELDS = [
  ["schema_version", "SCHEMA"],
  ["source", "SOURCE"],
  ["durability", "DURABILITY"],
  ["run_id", "RUN ID"],
  ["tool_name", "TOOL"],
  ["plan_token", "PLAN TOKEN"],
  ["recovery_id", "RECOVERY ID"],
  ["origin_recovery_id", "ORIGIN RECOVERY"],
  ["target_canonical_path", "TARGET CANONICAL"],
  ["source_canonical_path", "SOURCE CANONICAL"],
  ["reference_target_canonical_path", "REFERENCE TARGET"],
  ["original_sha256", "ORIGINAL SHA"],
  ["proposed_sha256", "PROPOSED SHA"],
  ["source_sha256", "SOURCE SHA"],
  ["target_sha256", "TARGET SHA"],
  ["before_sha256", "BEFORE SHA"],
  ["after_sha256", "AFTER SHA"],
  ["current_sha256", "CURRENT SHA"],
  ["restore_sha256", "RESTORE SHA"],
  ["target_file_id", "TARGET FILE ID"],
  ["source_file_id", "SOURCE FILE ID"],
  ["error", "ERROR CLASS"],
  ["reason", "EVIDENCE NOTE"],
];

function actionStatePresentation(projection) {
  const stateName = String(projection?.state || "unknown");
  const map = {
    preview_ready: {
      label: "PREVIEW READY",
      summary: "Exact preview is available for review. No mutation is claimed.",
      execution: "NOT EXECUTED",
      tone: "ready",
    },
    approval_requested: {
      label: "DECISION REQUIRED",
      summary: "Hermes is waiting for an operator approval decision.",
      execution: "AWAITING DECISION",
      tone: "attention",
    },
    approval_accepted: {
      label: "DECISION ACCEPTED",
      summary: "Hermes accepted the decision. Protected execution remains unproven.",
      execution: "UNPROVEN",
      tone: "attention",
    },
    approval_denied: {
      label: "DENIED",
      summary: "The approval was denied. No protected action success is claimed.",
      execution: "NOT EXECUTED",
      tone: "neutral",
    },
    succeeded: {
      label: "SUCCEEDED",
      summary: "Authoritative protected-action result reports successful execution.",
      execution: "SUCCEEDED",
      tone: "success",
    },
    stale_plan: {
      label: "STALE",
      summary: "The protected plan became stale and mutation was not performed.",
      execution: "NOT PERFORMED",
      tone: "attention",
    },
    refused: {
      label: "REFUSED",
      summary: "The protected action was refused before mutation.",
      execution: "NOT PERFORMED",
      tone: "attention",
    },
    failed: {
      label: "FAILED",
      summary: "Authoritative protected-action evidence reports failure.",
      execution: "FAILED",
      tone: "failure",
    },
    unavailable: {
      label: "UNAVAILABLE",
      summary: "Current actionability cannot be established from authoritative evidence.",
      execution: "UNAVAILABLE",
      tone: "neutral",
    },
    unknown: {
      label: "UNKNOWN",
      summary: "Protected-action outcome cannot be established from available evidence.",
      execution: "UNKNOWN",
      tone: "neutral",
    },
  };
  return map[stateName] || map.unknown;
}

function actionOperation(projection) {
  return String(
    projection?.action ||
    projection?.command ||
    projection?.tool_name ||
    "—"
  );
}

function actionPrimaryTarget(projection) {
  const source = String(
    projection?.source_canonical_path ||
    projection?.source_draft ||
    ""
  );
  const target = String(
    projection?.target_canonical_path ||
    projection?.target_relative_path ||
    ""
  );
  if (source && target) return `${source} → ${target}`;
  return target || source || "—";
}

function actionRecoveryLabel(projection) {
  if (projection?.recovery_required === true) return "REQUIRED";
  if (projection?.recovery_state) {
    return String(projection.recovery_state).toUpperCase();
  }
  if (projection?.recovery_id) return "LINKED // STATUS UNAVAILABLE";
  return "UNOBSERVED";
}

function technicalEvidenceRows(projection) {
  if (!projection || typeof projection !== "object") return [];
  const rows = [];
  for (const [key, label] of ACTION_TECHNICAL_FIELDS) {
    if (!(key in projection)) continue;
    const value = projection[key];
    if (value === null || value === undefined || value === "") continue;
    rows.push([
      label,
      typeof value === "boolean" ? String(value) : String(value),
    ]);
  }
  return rows;
}

function appendDefinitionRow(list, label, value) {
  const row = document.createElement("div");
  const term = document.createElement("dt");
  const detail = document.createElement("dd");
  term.textContent = label;
  detail.textContent = value;
  row.append(term, detail);
  list.append(row);
}

function renderActionEvidenceHistory() {
  ui.actionEvidenceList.replaceChildren();
  const recent = state.actionEvidence.slice(-5).reverse();
  if (!recent.length) {
    const empty = document.createElement("div");
    empty.className = "muted-line";
    empty.textContent = "No completed protected-action evidence in this session.";
    ui.actionEvidenceList.append(empty);
    return;
  }
  for (const evidence of recent) {
    const meta = actionStatePresentation(evidence);
    const item = document.createElement("div");
    item.className = "action-evidence-item";
    item.dataset.actionState = String(evidence?.state || "unknown");
    const stateLine = document.createElement("strong");
    stateLine.textContent = meta.label;
    const detail = document.createElement("span");
    detail.textContent =
      `${actionOperation(evidence)} // ${actionPrimaryTarget(evidence)}`;
    item.append(stateLine, detail);
    ui.actionEvidenceList.append(item);
  }
}

function renderActionWorkspace(projection) {
  if (!projection || typeof projection !== "object") {
    ui.actionEvidencePanel.classList.add("hidden");
    ui.actionEvidencePanel.dataset.actionState = "none";
    ui.actionStateBadge.textContent = "UNKNOWN";
    ui.actionStateBadge.dataset.actionState = "unknown";
    ui.actionSummary.textContent = "No protected action evidence selected.";
    ui.actionOperation.textContent = "—";
    ui.actionTarget.textContent = "—";
    ui.actionExecution.textContent = "UNKNOWN";
    ui.actionRecovery.textContent = "UNOBSERVED";
    ui.actionDiff.textContent = "";
    ui.actionDiffWrap.classList.add("hidden");
    ui.actionEvidenceList.replaceChildren();
    ui.actionTechnicalList.replaceChildren();
    ui.actionTechnical.open = false;
    return;
  }

  const meta = actionStatePresentation(projection);
  const stateName = String(projection.state || "unknown");
  ui.actionEvidencePanel.classList.remove("hidden");
  ui.actionEvidencePanel.dataset.actionState = stateName;
  ui.actionStateBadge.textContent = meta.label;
  ui.actionStateBadge.dataset.actionState = stateName;
  ui.actionSummary.textContent = meta.summary;
  ui.actionOperation.textContent = actionOperation(projection);
  ui.actionTarget.textContent = actionPrimaryTarget(projection);
  ui.actionExecution.textContent = meta.execution;
  ui.actionRecovery.textContent = actionRecoveryLabel(projection);

  const diff = typeof projection.diff === "string" ? projection.diff : "";
  ui.actionDiff.textContent = diff;
  ui.actionDiffWrap.classList.toggle("hidden", !diff);

  renderActionEvidenceHistory();

  ui.actionTechnicalList.replaceChildren();
  for (const [label, value] of technicalEvidenceRows(projection)) {
    appendDefinitionRow(ui.actionTechnicalList, label, value);
  }
  if (!ui.actionTechnicalList.children.length) {
    appendDefinitionRow(
      ui.actionTechnicalList,
      "EVIDENCE",
      "No additional allowlisted technical fields.",
    );
  }
}

function rememberActionProjection(projection) {
  if (!projection || typeof projection !== "object") return null;
  const value = String(projection.state || "");
  if (!value) return null;
  state.actionProjection = projection;
  renderActionWorkspace(projection);
  return projection;
}

function presentActionProjection(projection, { hydrated = false } = {}) {
  const observed = rememberActionProjection(projection);
  if (!observed) return false;
  const suffix = hydrated ? " // persisted Hermes evidence" : "";

  switch (observed.state) {
    case "approval_requested":
      setCore("WAITING", `Operator approval required${suffix}`);
      return true;
    case "approval_accepted":
      setCore(
        "THINKING",
        "Approval accepted by Hermes // awaiting execution evidence",
      );
      return true;
    case "approval_denied":
      setCore(
        "READY",
        "Approval denied // no protected action success claimed",
      );
      return true;
    case "succeeded":
      setCore("READY", `Protected action succeeded${suffix}`);
      return true;
    case "stale_plan":
      setCore(
        "READY",
        `Plan stale // protected mutation not performed${suffix}`,
      );
      return true;
    case "refused":
      setCore(
        "READY",
        `Protected action refused // mutation not performed${suffix}`,
      );
      return true;
    case "failed":
      setCore(
        hydrated ? "READY" : "ERROR",
        `${hydrated ? "Last protected action failed" : "Protected action failed"}` +
          `${observed.recovery_required ? " // recovery required" : ""}${suffix}`,
      );
      return true;
    case "unavailable":
      setCore(
        "READY",
        `Action evidence unavailable for current actionability${suffix}`,
      );
      return true;
    case "unknown":
      setCore("READY", `Protected action outcome unknown${suffix}`);
      return true;
    default:
      return false;
  }
}

function clearActionProjection(detail = "") {
  state.actionEvidence = [];
  state.actionProjection = null;
  renderActionWorkspace(null);
  if (detail && !state.streaming && !state.approvalEvent) {
    setCore("READY", detail);
  }
}

function renderReconnectUnavailable(reason, runId = "") {
  state.actionProjection = null;
  renderActionWorkspace({
    schema_version: "orion.action-projection.v1",
    state: "unavailable",
    source: "hermes_run_status",
    durability: "presentation_only",
    ...(runId ? { run_id: runId } : {}),
    reason,
  });
}

async function reconcileReconnectState() {
  const requestId = ++state.reconnectRequestId;
  if (!state.sessionId || state.streaming || state.approvalEvent) {
    return false;
  }

  const locator = readRunLocator();
  if (!locator) {
    if (state.reconnectInterlockRunId) {
      state.reconnectInterlockRunId = "";
      updateRunControls();
    }
    return false;
  }
  if (!state.activeRunId) {
    armReconnectInterlockFromLocator();
    updateRunControls();
  }
  const isCurrent = () => {
    const current = readRunLocator();
    return requestId === state.reconnectRequestId
      && state.sessionId === locator.sessionId
      && !state.streaming && !state.approvalEvent
      && current?.sessionId === locator.sessionId
      && current?.runId === locator.runId;
  };

  let payload;
  try {
    payload = await api(
      `/api/orion/runs/${encodeURIComponent(locator.runId)}`,
    );
  } catch (error) {
    if (!isCurrent()) return false;
    const expired = error?.status === 404 || error?.status === 410;
    // A 404/410 is authoritative negative evidence for this run locator.
    // Other lookup failures are uncertainty, not evidence that the run ended.
    // Preserve an already-authoritative STOP target; on a fresh reload keep
    // only the locator-derived interlock so competing turns remain blocked
    // without granting STOP or active-run authority.
    if (expired) {
      state.activeRunId = "";
      state.reconnectInterlockRunId = "";
      updateRunControls();
    } else if (!state.activeRunId) {
      state.reconnectInterlockRunId = locator.runId;
      updateRunControls();
    }
    await refreshActionEvidence();
    if (!isCurrent()) return false;

    if (expired) {
      clearRunLocator(locator.runId);
      if (state.actionProjection?.durability === "completed_record") {
        return true;
      }
      renderReconnectUnavailable(
        "run_locator_expired_without_persisted_action_result",
        locator.runId,
      );
      setCore(
        "READY",
        "Reconnect: run expired // protected action outcome unavailable",
      );
      return true;
    }

    if (state.actionProjection?.durability !== "completed_record") {
      renderReconnectUnavailable("run_status_unavailable", locator.runId);
    }
    setCore(
      "DEGRADED",
      "Reconnect: run status unavailable // new turns blocked until run state is authoritative",
    );
    return true;
  }

  if (!isCurrent()) {
    return false;
  }

  const observed = classifyReconnectRunStatus(
    payload,
    locator.sessionId,
    locator.runId,
  );

  if (observed.kind === "active") {
    state.reconnectInterlockRunId = "";
    state.activeRunId = locator.runId;
    hideApproval();
    renderReconnectUnavailable(
      "active_run_action_state_unobserved",
      locator.runId,
    );
    updateRunControls();
    setCore(
      "THINKING",
      `Reconnect observed Hermes run ${locator.runId} active // protected action state unobserved`,
    );
    return true;
  }

  state.reconnectInterlockRunId = "";
  state.activeRunId = "";
  updateRunControls();

  if (observed.kind === "terminal") {
    await refreshActionEvidence();
    if (!isCurrent()) return false;
    // Authoritative terminal run state ends the locator's run-control role.
    // Protected-action evidence remains a separate claim and may still be
    // unavailable without keeping an already-terminal locator alive.
    clearRunLocator(locator.runId);
    if (state.actionProjection?.durability === "completed_record") {
      return true;
    }
    renderReconnectUnavailable(
      "terminal_run_without_persisted_action_result",
      locator.runId,
    );
    setCore(
      "READY",
      "Reconnect observed terminal Hermes run // protected action outcome unavailable",
    );
    return true;
  }

  await refreshActionEvidence();
  if (!isCurrent()) return false;
  clearRunLocator(locator.runId);
  if (state.actionProjection?.durability === "completed_record") {
    return true;
  }
  renderReconnectUnavailable(
    observed.reason || "run_status_unavailable",
    locator.runId,
  );
  setCore(
    "READY",
    "Reconnect could not establish protected action outcome",
  );
  return true;
}

async function refreshActionEvidence() {
  const requestId = ++state.evidenceRequestId;
  if (state.streaming || state.approvalEvent) return;
  if (!state.sessionId) {
    clearActionProjection("No protected action evidence selected");
    return;
  }
  const requestedSessionId = state.sessionId;
  try {
    const payload = await api(
      `/api/orion/sessions/${encodeURIComponent(requestedSessionId)}/action-evidence`,
    );
    if (state.sessionId !== requestedSessionId) return;
    if (requestId !== state.evidenceRequestId || state.streaming || state.approvalEvent) return;
    const items = arrayFrom(payload, ["items", "data"]);
    state.actionEvidence = items;
    const latest = items.length ? items[items.length - 1] : null;
    if (latest && !state.streaming && !state.approvalEvent) {
      presentActionProjection(latest, { hydrated: true });
    } else if (!latest) {
      clearActionProjection("No protected action evidence in selected session");
    }
  } catch {
    if (state.sessionId === requestedSessionId) {
      if (requestId !== state.evidenceRequestId || state.streaming || state.approvalEvent) return;
      clearActionProjection("Action evidence unavailable for selected session");
    }
  }
}

async function loadMessages() {
  const requestId = ++state.historyRequestId;
  const requestedSessionId = state.sessionId;
  const isCurrent = () => requestId === state.historyRequestId
    && state.sessionId === requestedSessionId && !state.streaming;
  if (state.streaming) return;
  if (!state.sessionId) {
    showTranscriptEmpty("Choose a conversation in Session, or use + to start a new one.");
    clearActionProjection();
    return;
  }
  try {
    const payload = await api(`/api/orion/sessions/${encodeURIComponent(requestedSessionId)}/messages`);
    if (!isCurrent()) return;
    renderMessages(payload);
  } catch (error) {
    if (!isCurrent()) return;
    showTranscriptEmpty(`Session history unavailable: ${error.message}`, "Unable to load this conversation");
  }
  await refreshActionEvidence();
}

async function createSession() {
  if (
    state.streaming ||
    state.activeRunId ||
    state.reconnectInterlockRunId
  ) return;
  try {
    setCore("LINKING", "Creating persisted Hermes session...");
    const payload = await api("/api/orion/sessions", {
      method: "POST",
      // Hermes rejects reuse of a title held by an existing session.
      body: JSON.stringify({ title: `Orion chat · ${new Date().toISOString()}` }),
    });
    const id = extractId(payload);
    if (!id) throw new Error("Hermes created a session without an id");
    state.sessionId = id;
    clearRunLocator();
    state.provenance = createProvenanceState();
    syncProvenancePresentation();
    localStorage.setItem("orion.hermesSession", id);
    await refreshSessions({ loadCurrent: true });
    ui.sessionSelect.value = id;
    syncSessionLabels();
    setCore("READY", "Persistent Hermes session linked");
  } catch (error) {
    setCore("ERROR", `Session creation failed: ${error.message}`);
  }
}

function clearActivity() {
  ui.activity.replaceChildren();
  const empty = document.createElement("div");
  empty.className = "muted-line";
  empty.textContent = "No active tool use.";
  ui.activity.append(empty);
}

function addActivity(name, preview, event = "running") {
  if (ui.activity.querySelector(".muted-line")) ui.activity.replaceChildren();
  const item = document.createElement("div");
  item.className = "activity-item";
  item.dataset.tool = name || "tool";
  item.dataset.event = event;
  const nameEl = document.createElement("div");
  nameEl.className = "activity-name";
  nameEl.textContent = name || "tool";
  const previewEl = document.createElement("div");
  previewEl.className = "activity-preview";
  previewEl.textContent = String(preview || "").slice(0, 240);
  const statusEl = document.createElement("div");
  statusEl.className = "activity-state";
  statusEl.textContent = event.toUpperCase();
  item.append(nameEl, previewEl, statusEl);
  ui.activity.prepend(item);
  while (ui.activity.children.length > 10) ui.activity.lastElementChild?.remove();
}

function finishActivity(name, failed = false) {
  const items = [...ui.activity.querySelectorAll(".activity-item")];
  const item = items.find((node) => node.dataset.tool === (name || "tool"));
  if (!item) return;
  const status = item.querySelector(".activity-state");
  if (status) status.textContent = failed ? "FAILED" : "COMPLETED";
  item.dataset.event = failed ? "failed" : "completed";
  item.classList.toggle("failed", failed);
}

function hideApproval() {
  state.approvalEvent = null;
  document.body.classList.remove("approval-active");
  syncProvenancePresentation();
  workspaceController.setApprovalFocus(false);
  ui.approvalPanel.classList.add("hidden");
  ui.approvalTitle.textContent = "Protected action approval";
  ui.approvalEffect.textContent =
    "Hermes requires an operator decision before protected execution.";
  ui.approvalTarget.textContent = "—";
  ui.approvalCommand.textContent = "";
  ui.approvalDetail.textContent = "";
  ui.approvalActions.replaceChildren();
}

function showApproval(data) {
  state.approvalEvent = data;
  document.body.classList.add("approval-active");
  rememberActionProjection(data?.projection);
  syncProvenancePresentation();
  workspaceController.setApprovalFocus(true);
  ui.approvalPanel.classList.remove("hidden");
  if (typeof ui.approvalPanel.scrollIntoView === "function") {
    ui.approvalPanel.scrollIntoView({
      block: "start",
      behavior: "smooth",
    });
  }
  // Structured display metadata is optional. It may improve hierarchy, but
  // it never replaces the canonical command or exact approval description.
  const projection =
    data?.projection && typeof data.projection === "object"
      ? data.projection
      : {};

  const command = String(
    data.command ||
    data.tool_name ||
    projection.command ||
    data.reason ||
    "Hermes protected action"
  );
  ui.approvalCommand.textContent = command;

  ui.approvalTitle.textContent = String(
    data.action_title ||
    projection.action_title ||
    "Protected action approval"
  );
  ui.approvalEffect.textContent = String(
    data.effect ||
    projection.effect ||
    "Hermes requires an operator decision before protected execution."
  );
  ui.approvalTarget.textContent = String(
    data.target ||
    projection.target ||
    "—"
  );

  const description = String(
    data.description ||
    data.reason ||
    projection.description ||
    "Hermes requires an operator decision."
  );
  ui.approvalDetail.textContent = description;
  ui.approvalDetail.scrollTop = 0;
  ui.approvalActions.replaceChildren();

  const canonical = ["once", "session", "always", "deny"];
  const advertised = Array.isArray(data.choices) ? data.choices : canonical;
  const choices = canonical.filter((choice) => advertised.includes(choice));

  const labels = {
    once: "ALLOW ONCE",
    session: "ALLOW SESSION",
    always: "ALWAYS ALLOW",
    deny: "DENY",
  };

  for (const choice of choices) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = labels[choice];
    if (choice === "deny") button.classList.add("deny");
    button.addEventListener("click", () => decideApproval(choice));
    ui.approvalActions.append(button);
  }
  corePresence.lookAt(ui.approvalPanel, 2);
}

async function decideApproval(choice) {
  const event = state.approvalEvent;
  const runId = event?.run_id;
  if (
    !runId ||
    state.approvalEvent !== event ||
    state.activeRunId !== runId
  ) {
    hideApproval();
    setCore(
      "ERROR",
      "Approval no longer active // decision controls withheld",
    );
    return;
  }
  for (const button of ui.approvalActions.querySelectorAll("button")) button.disabled = true;
  try {
    const response = await api(
      `/api/orion/runs/${encodeURIComponent(runId)}/approval`,
      {
        method: "POST",
        body: JSON.stringify({ choice }),
      },
    );
    if (
      state.approvalEvent !== event ||
      state.activeRunId !== runId
    ) {
      return;
    }
    const projection = rememberActionProjection(response?.projection);
    hideApproval();
    if (!presentActionProjection(projection)) {
      setCore(
        "READY",
        "Approval decision acknowledged // execution outcome unknown",
      );
    }
  } catch (error) {
    if (
      state.approvalEvent !== event ||
      state.activeRunId !== runId
    ) {
      return;
    }
    setCore("ERROR", `Approval reconciliation: ${error.message}`);
    for (const button of ui.approvalActions.querySelectorAll("button")) button.disabled = false;
  }
}

function capabilityFlag(payload, names) {
  const features = payload?.features || {};
  const endpoints = payload?.endpoints || {};
  for (const name of names) {
    if (features[name] === true || endpoints[name]) return true;
  }
  return false;
}

function renderCapabilities(payload) {
  ui.capSessions.textContent = capabilityFlag(payload, ["sessions", "session_list", "session_chat", "session_chat_stream"]) ? "YES" : "—";
  ui.capStop.textContent = capabilityFlag(payload, ["run_stop"]) ? "YES" : "—";
  ui.capApproval.textContent = capabilityFlag(payload, ["run_approval"]) ? "YES" : "—";
  ui.capStream.textContent = capabilityFlag(payload, ["run_events_sse", "session_chat_stream"]) ? "YES" : "—";
  syncSystemWorkspace();
}

async function refreshDiscovery() {
  const results = await Promise.allSettled([
    api("/api/orion/capabilities"),
    api("/api/orion/skills"),
    api("/api/orion/jobs"),
  ]);

  if (results[0].status === "fulfilled") renderCapabilities(results[0].value);
  if (results[1].status === "fulfilled") {
    ui.skillCount.textContent = String(arrayFrom(results[1].value, ["skills", "items", "data"]).length);
  }
  ui.jobCount.textContent = results[2].status === "fulfilled"
    ? String(results[2].value.count) : "—";
  syncSystemWorkspace();
}

async function refreshMemoryVersion() {
  let payload = null;
  try {
    payload = await api("/api/orion/iai-version");
  } catch {
    // Shown as "not available"; memory itself does not depend on this.
  }
  renderMemoryVersion(payload);
}

async function refreshStatus(loadCurrentSession = false) {
  try {
    const payload = await api("/api/orion/status");
    const online = Boolean(payload?.hermes?.online);
    const detailedStatus = String(payload?.hermes?.detailed?.status || "").toLowerCase();
    const degraded = online && detailedStatus !== "ok";

    ui.workspaceReadiness.textContent =
      detailedStatus || "unavailable";

    setHermesOnline(online, degraded);
    ui.bridgeValue.textContent = payload?.bridge?.status || "online";
    ui.credentialValue.textContent = payload?.hermes?.credentials_available ? "available" : "missing";
    syncSystemWorkspace();

    // A slow jobs endpoint must not delay session recovery or typed chat.
    if (!state.reminderBusy) void refreshReminders();

    if (online) {
      await Promise.all([
        refreshDiscovery(),
        refreshSessions({ loadCurrent: loadCurrentSession }),
      ]);

      if (!state.streaming && !state.approvalEvent) {
        const selectedSessionId = state.sessionId;
        const reconnected = await reconcileReconnectState();
        if (state.sessionId !== selectedSessionId || state.streaming || state.approvalEvent) return;
        if (reconnected) {
          return;
        }
        if (
          state.sessionId &&
          state.actionProjection?.durability === "completed_record"
        ) {
          presentActionProjection(
            state.actionProjection,
            { hydrated: true },
          );
        } else if (degraded) {
          const readiness = detailedStatus || "unavailable";
          setCore("DEGRADED", `Hermes online // detailed readiness ${readiness}`);
        } else {
          setCore("READY", "Hermes link online // persistent session transport available");
        }
      }
    } else {
      if (!state.streaming) {
        setCore("OFFLINE", "Manual-off preserved // HUD did not start Hermes");
      }
    }
  } catch (error) {
    setHermesOnline(false);
    ui.hermesValue.textContent = "unavailable";
    ui.workspaceReadiness.textContent = "unavailable";
    syncSystemWorkspace();
    invalidateReminderReads();
    state.reminderCreateAvailable = false;
    renderReminderEmpty("Unable to verify reminder state.", "—");
    syncReminderMutationControls();
    setReminderWorkspaceStatus(
      "Bridge unavailable // reminder state not refreshed",
      "error",
    );
    if (!state.streaming) setCore("ERROR", `Bridge status failed: ${error.message}`);
  }
}

function parseSSEFrame(frame) {
  let eventName = "";
  const dataLines = [];
  for (const line of frame.split(/\r?\n/)) {
    if (line.startsWith("event:")) eventName = line.slice(6).trim();
    else if (line.startsWith("data:")) dataLines.push(line.slice(5).trimStart());
  }
  if (!dataLines.length) return null;
  const raw = dataLines.join("\n");
  let data;
  try {
    data = JSON.parse(raw);
  } catch {
    return null;
  }
  return { event: eventName || data?.event || "message", data };
}

function ensureAssistantBody(holder) {
  if (!holder.body) {
    holder.body = appendMessage("assistant", "");
  }

  return holder.body;
}

function handleStreamEvent(eventName, data, assistant) {
  const runId =
    typeof data?.run_id === "string" ? data.run_id : "";

  switch (eventName) {
    case "run.started":
      if (
        !runId ||
        (state.activeRunId && runId !== state.activeRunId)
      ) {
        setCore(
          "ERROR",
          "Run identity mismatch // stream state not adopted",
        );
        break;
      }
      state.provenance = createProvenanceState();
      clearActionProjection();
      state.activeRunId = runId;
      rememberRunLocator(state.sessionId, runId);
      setCore("THINKING", runId ? `Hermes run ${runId}` : "Hermes run started");
      updateRunControls();
      if (state.startingTurn?.session === state.sessionId && state.startingTurn.interrupt) {
        ui.composer.dataset.interruptedSession = state.sessionId;
        void stopRun();
      }
      state.startingTurn = null;
      break;
    case "message.started":
      setCore("THINKING", "Generating response...");
      break;
    case "assistant.delta": {
      const delta = String(data?.delta || "");

      if (delta) {
        const assistantBody = ensureAssistantBody(assistant);
        const firstDelta = !assistantBody.textContent;
        assistantBody.textContent += delta;
        if (state.activeRunId && (!runId || runId === state.activeRunId)) {
          assistant.speech?.(delta, false);
        }
        ui.transcript.scrollTop = ui.transcript.scrollHeight;
        if (firstDelta && !state.approvalEvent) corePresence.lookAt(ui.transcript);
        livingFace.speak();
      }

      break;
    }
    case "tool.progress":
      setCore("THINKING", String(data?.delta || data?.preview || "Reasoning...").slice(0, 160));
      break;
    case "tool.started":
      setCore("ACTING", `Tool: ${data?.tool_name || "tool"}`);
      addActivity(String(data?.tool_name || "tool"), data?.preview, "running");
      break;
    case "tool.completed":
      finishActivity(String(data?.tool_name || "tool"), false);
      setCore("THINKING", "Tool complete // composing response");
      break;
    case "tool.failed":
      finishActivity(String(data?.tool_name || "tool"), true);
      setCore("THINKING", "Tool failed // Hermes is reconciling");
      if (!state.approvalEvent) corePresence.lookAt(ui.activity);
      break;
    case "approval.request":
      if (
        !runId ||
        !state.activeRunId ||
        runId !== state.activeRunId
      ) {
        setCore(
          "ERROR",
          "Approval run mismatch // current decision controls preserved",
        );
        break;
      }
      if (data?.projection?.state !== "approval_requested") {
        hideApproval();
        setCore(
          "ERROR",
          "Approval content unavailable // decision controls withheld",
        );
        break;
      }
      setCore("WAITING", "Operator approval required");
      showApproval(data || {});
      break;
    case "assistant.completed":
      state.provenance = observeCompletionRuntime(
        state.provenance,
        data?.runtime,
      );
      syncProvenancePresentation();
      if (typeof data?.content === "string" && data.content) {
        const assistantBody = ensureAssistantBody(assistant);
        renderMessageContent(assistantBody, data.content);
      }

      setCore("FINALIZING", "Reconciling Hermes session...");
      if (!state.approvalEvent) corePresence.lookAt(ui.transcript);
      break;
    case "run.completed": {
      if (
        !runId ||
        !state.activeRunId ||
        runId !== state.activeRunId
      ) {
        break;
      }
      state.provenance = observeCompletionRuntime(
        state.provenance,
        data?.runtime,
      );
      syncProvenancePresentation();
      assistant.speech?.("", true);
      assistant.speech = null;
      state.activeRunId = "";
      clearRunLocator(runId);
      hideApproval();
      const evidence = Array.isArray(data?.action_evidence)
        ? data.action_evidence
        : [];
      state.actionEvidence = evidence;
      const latest = evidence.length ? evidence[evidence.length - 1] : null;
      if (!presentActionProjection(latest)) {
        if (state.actionProjection?.state === "approval_accepted") {
          state.actionProjection = null;
          renderActionWorkspace(null);
          setCore(
            "READY",
            "Turn complete // approval accepted; protected execution outcome unavailable",
          );
        } else {
          setCore("READY", "Turn complete");
        }
      }
      updateRunControls();
      break;
    }
    case "run.cancelled":
      if (
        !runId ||
        !state.activeRunId ||
        runId !== state.activeRunId
      ) {
        break;
      }
      state.activeRunId = "";
      clearRunLocator(runId);
      hideApproval();
      if (state.actionProjection?.durability !== "completed_record") {
        state.actionProjection = null;
        renderActionWorkspace(null);
      }
      setCore("READY", "Run cancelled");
      updateRunControls();
      break;
    case "run.failed":
      if (
        !runId ||
        !state.activeRunId ||
        runId !== state.activeRunId
      ) {
        break;
      }
      state.activeRunId = "";
      clearRunLocator(runId);
      hideApproval();
      if (state.actionProjection?.durability !== "completed_record") {
        state.actionProjection = null;
        renderActionWorkspace(null);
      }
      setCore(
        "ERROR",
        "Hermes run failed // protected action truth preserved separately",
      );
      updateRunControls();
      break;
    case "error":
      if (
        runId &&
        (!state.activeRunId || runId !== state.activeRunId)
      ) {
        break;
      }
      if (runId && runId === state.activeRunId) {
        state.activeRunId = "";
        hideApproval();
        if (state.actionProjection?.durability !== "completed_record") {
          state.actionProjection = null;
        }
      }
      setCore(
        "ERROR",
        "Hermes stream error // protected action truth preserved separately",
      );
      updateRunControls();
      break;
    default:
      break;
  }
}

async function streamTurn(input, speech) {
  const submittedSession = state.sessionId;
  const response = await fetch(`/api/orion/sessions/${encodeURIComponent(state.sessionId)}/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ input }),
  });

  if (!response.ok || !response.body) {
    const text = await response.text();
    let message = text.slice(0, 400) || `HTTP ${response.status}`;
    try {
      const payload = JSON.parse(text);
      message = payload.message || payload.error || message;
    } catch {
      // text fallback already bounded
    }
    throw new Error(message);
  }

  if (ui.composer.dataset.interruptedSession === submittedSession) {
    delete ui.composer.dataset.interruptedSession;
  }
  const assistant = { body: null, speech };
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
    let splitAt;
    while ((splitAt = buffer.search(/\r?\n\r?\n/)) >= 0) {
      const match = buffer.match(/\r?\n\r?\n/);
      const delimiterLength = match ? match[0].length : 2;
      const frame = buffer.slice(0, splitAt);
      buffer = buffer.slice(splitAt + delimiterLength);
      const parsed = parseSSEFrame(frame);
      if (parsed) handleStreamEvent(parsed.event, parsed.data, assistant);
    }
    if (done) break;
  }

  if (buffer.trim()) {
    const parsed = parseSSEFrame(buffer);
    if (parsed) handleStreamEvent(parsed.event, parsed.data, assistant);
  }
}

async function sendMessage(event) {
  event.preventDefault();
  if (
    state.streaming ||
    state.activeRunId ||
    state.reconnectInterlockRunId
  ) return;
  let input = ui.messageInput.value.trim();
  if (!input) return;
  if (!state.sessionId) {
    setCore("WAITING", "Create or select a Hermes session first");
    return;
  }

  // Keep this visible in both the transcript and the ordinary Hermes user turn.
  if (ui.composer.dataset.interruptedSession === state.sessionId) {
    input = "[Orion HUD: Reply interrupted. The end may not have been heard.]\n" + input;
  }
  state.streaming = true;
  state.startingTurn = { session: state.sessionId, interrupt: false };
  // Invalidate pre-turn reads even if they arrive after this turn has ended.
  state.historyRequestId += 1;
  state.evidenceRequestId += 1;
  state.reconnectRequestId += 1;
  state.activeRunId = "";
  hideApproval();
  updateRunControls();
  appendMessage("user", input);
  ui.messageInput.value = "";
  setCore("THINKING", "Submitting typed turn to Hermes...");
  corePresence.lookAt(ui.transcript);

  try {
    await streamTurn(input, event.detail?.speech);
  } catch (error) {
    setCore("ERROR", `Turn failed: ${error.message}`);
  } finally {
    const unterminatedRunId = state.activeRunId;
    state.startingTurn = null;
    state.streaming = false;
    state.activeRunId = "";
    if (unterminatedRunId || state.approvalEvent) {
      hideApproval();
      if (state.actionProjection?.durability !== "completed_record") {
        state.actionProjection = null;
        renderActionWorkspace(null);
      }
      setCore(
        "ERROR",
        "Hermes stream ended before terminal run state // approval controls withheld",
      );
    }
    // A matching stream error may clear activeRunId while intentionally
    // leaving the run locator. Arm from any remaining matching locator before
    // controls are re-enabled or history/reconnect reconciliation can block.
    armReconnectInterlockFromLocator();
    updateRunControls();
    await loadMessages();
    await reconcileReconnectState();
  }
}

async function stopRun() {
  if (!state.activeRunId) {
    setCore("READY", "No active run to stop");
    updateRunControls();
    return;
  }
  const runId = state.activeRunId;
  ui.stopButton.disabled = true;
  setCore("STOPPING", `Requesting safe stop for ${runId}`);
  try {
    await api(`/api/orion/runs/${encodeURIComponent(runId)}/stop`, {
      method: "POST",
      body: JSON.stringify({}),
    });
  } catch (error) {
    setCore("ERROR", `Stop failed: ${error.message}`);
    updateRunControls();
  }
}

ui.reminderCreateForm.addEventListener(
  "submit",
  submitReminder,
);
ui.reminderRefreshButton.addEventListener(
  "click",
  () => {
    const reconciliationToken = state.reminderMutationBlocked
      ? state.reminderUncertaintyToken
      : null;
    void refreshReminders({ reconciliationToken });
  },
);

ui.newSession.addEventListener("click", createSession);
ui.composer.addEventListener("submit", sendMessage);
ui.composer.addEventListener("orion-interrupt", () => {
  if (state.startingTurn?.session === state.sessionId) state.startingTurn.interrupt = true;
});
ui.stopButton.addEventListener("click", stopRun);
ui.sessionSelect.addEventListener("change", async () => {
  if (
    state.streaming ||
    state.activeRunId ||
    state.reconnectInterlockRunId
  ) {
    ui.sessionSelect.value = state.sessionId;
    updateRunControls();
    return;
  }
  state.sessionId = ui.sessionSelect.value;
  clearRunLocator();
  clearActionProjection();
  state.provenance = createProvenanceState();
  syncProvenancePresentation();
  if (state.sessionId) localStorage.setItem("orion.hermesSession", state.sessionId);
  else localStorage.removeItem("orion.hermesSession");
  syncSessionLabels();
  await loadMessages();
});
ui.messageInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    ui.composer.requestSubmit();
  }
});

function syncVisualViewportHeight() {
  const viewport = window.visualViewport;
  const height = viewport && Number.isFinite(viewport.height)
    ? viewport.height
    : window.innerHeight;
  document.documentElement.style.setProperty(
    "--orion-visual-viewport-height",
    `${Math.max(320, Math.round(height))}px`,
  );
}

syncVisualViewportHeight();
window.addEventListener("resize", syncVisualViewportHeight);
if (window.visualViewport) {
  window.visualViewport.addEventListener(
    "resize",
    syncVisualViewportHeight,
  );
}
ui.messageInput.addEventListener("focus", () => {
  syncVisualViewportHeight();
  window.requestAnimationFrame(() => {
    ui.composer.scrollIntoView({
      block: "nearest",
      behavior: "smooth",
    });
  });
});

formatClock();
setInterval(formatClock, 1000);
clearActivity();
syncSessionLabels();
armReconnectInterlockFromLocator();
updateRunControls();
refreshStatus(true);
setInterval(refreshStatus, 15000);
refreshMemoryVersion();
setInterval(refreshMemoryVersion, 60 * 60 * 1000);
