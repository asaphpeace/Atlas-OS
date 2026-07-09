<script setup>
import { computed, nextTick, ref } from 'vue'
import { useAppStore } from '../store'
import { phaseOrder, phaseNames, roleColors, tone } from '../lib/tone'
import { timeAgo } from '../lib/format'

const store = useAppStore()
const pr = computed(() => store.currentProject)

const phases = computed(() => {
  if (!pr.value) return []
  const ci = phaseOrder.indexOf(pr.value.phase)
  return phaseOrder.map((ph, i) => {
    const done = i < ci
    const cur = i === ci
    return {
      label: phaseNames[ph],
      icon: done ? '✓' : cur ? '●' : '○',
      pct: cur ? `${pr.value.pct}%` : '',
      bd: cur ? 'var(--workbd)' : done ? 'rgba(75,217,154,.3)' : 'var(--border)',
      bg: cur ? 'var(--workbg)' : 'transparent',
      color: cur ? 'var(--work2)' : done ? 'var(--grn)' : 'var(--mut2)',
      connector: i < phaseOrder.length - 1,
    }
  })
})

const tabs = computed(() => [
  { k: 'kanban', l: 'Kanban' }, { k: 'overview', l: 'Overview' }, { k: 'charter', l: 'Charter' },
  { k: 'notes', l: `Notes${store.projectNotes.length ? ` (${store.projectNotes.length})` : ''}` },
  { k: 'support', l: `Support${openCaseCount.value ? ` (${openCaseCount.value})` : ''}` },
  { k: 'voyage', l: 'Voyage' },
].map((tb) => ({
  ...tb,
  bd: store.detailTab === tb.k ? 'var(--workbd)' : 'var(--border)',
  bg: store.detailTab === tb.k ? 'var(--workbg)' : 'var(--panel)',
  color: store.detailTab === tb.k ? 'var(--work2)' : 'var(--mut)',
})))

// Tasks stuck on a decision, not just flagged "blocked" — the audit trail
// already links approval_id/task_id after the fact, but nothing surfaced
// this forward-looking view before: "this task is waiting on you right now."
const pendingApprovalByTask = computed(() => {
  const map = {}
  for (const a of store.briefing?.open_approvals || []) {
    if (a.task_id) map[a.task_id] = a
  }
  return map
})

// Non-orchestrator agents, plus Atlas specifically — its whole job is
// project-level PM work, so unlike Logos (general chief-of-staff) it's a
// legitimate task assignee here, not just someone you ask questions.
const assignableAgents = computed(() => store.agents.filter((a) => !a.is_orchestrator || a.id === 'atlas' || a.id === 'founder'))

async function askAtlas() {
  if (!pr.value) return
  await store.openLogos('pm')
  await store.ask(`Give me a status on ${pr.value.name}`)
}

// A "done" task with nothing attached is just an unverifiable claim — this
// is what lets the Kanban card link straight to the actual output an agent
// produced (via complete_task) instead of you having to hunt the Notes tab.
const outputNoteByTask = computed(() => {
  const map = {}
  for (const n of store.projectNotes) {
    if (n.task_id) map[n.task_id] = n
  }
  return map
})

const severityColor = { low: 'var(--mut2)', medium: 'var(--amb)', high: 'var(--red)', critical: 'var(--red)' }

const showNewBug = ref(false)
const newBug = ref({ title: '', severity: 'medium' })
const creatingBug = ref(false)
async function submitNewBug() {
  if (!pr.value || !newBug.value.title.trim()) return
  creatingBug.value = true
  try {
    await store.createBug({ title: newBug.value.title.trim(), projectId: pr.value.id, severity: newBug.value.severity })
    newBug.value = { title: '', severity: 'medium' }
    showNewBug.value = false
  } finally {
    creatingBug.value = false
  }
}

function mkCard(t) {
  const a = store.agentById(t.agent_id)
  const at = tone(a?.tone)
  const r = roleColors(t.role)
  const pendingApproval = pendingApprovalByTask.value[t.id]
  return {
    id: t.id, status: t.status, title: t.title, role: t.role, roleBg: r.tagBg, roleColor: r.tagColor,
    agentId: t.agent_id || '', agentName: a ? a.name : null, mono: a?.mono || '?', avBg: at.avBg, avColor: at.avColor, blocked: t.blocked,
    dueDate: t.due_date ? new Date(t.due_date).toLocaleDateString() : null,
    pendingApproval: pendingApproval ? pendingApproval.title : null,
    outputNoteId: outputNoteByTask.value[t.id]?.id || null,
    isBug: t.kind === 'bug', severity: t.severity, severityColor: severityColor[t.severity] || 'var(--mut2)',
  }
}

// Support cases — raised by an external MSP/customer, distinct from internal
// tasks (a case has a reporter and its own status lifecycle). Kept as a
// separate tab rather than folded into Kanban since "waiting on the customer"
// isn't a task status and shouldn't be forced into looking like one.
const caseStatuses = ['open', 'investigating', 'waiting', 'resolved']
const openCaseCount = computed(() => store.supportCases.filter((c) => c.status !== 'resolved').length)

const newCase = ref({ reporter: '', title: '', description: '', severity: 'medium' })
const creatingCase = ref(false)
async function submitNewCase() {
  if (!pr.value || !newCase.value.reporter.trim() || !newCase.value.title.trim()) return
  creatingCase.value = true
  try {
    await store.createSupportCase(pr.value.id, { ...newCase.value })
    newCase.value = { reporter: '', title: '', description: '', severity: 'medium' }
  } finally {
    creatingCase.value = false
  }
}
function setCaseStatus(c, status) {
  store.updateSupportCase(c.id, { status })
}
function makeBugFromCase(c) {
  store.createBugFromCase(c.id)
}

function viewOutput(noteId) {
  store.setTab('notes')
  nextTick(() => {
    document.getElementById(`note-${noteId}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  })
}

// Click-to-cycle stays as a quick single-step option alongside drag — native
// HTML5 drag doesn't fire a click on the source afterward, so the two don't
// fight each other.
function cycleStatus(card) {
  const next = { todo: 'doing', doing: 'done', done: 'todo' }[card.status]
  store.updateTaskStatus(card.id, { status: next })
}

function onAssign(card, event) {
  store.updateTaskStatus(card.id, { agent_id: event.target.value || null })
}

// Drag and drop: native HTML5 DnD, no library — dragged task id lives in a
// ref rather than dataTransfer since source and target are the same page.
const draggedTaskId = ref(null)
const dragOverCol = ref(null)

function onDragStart(card) {
  draggedTaskId.value = card.id
}
function onDragEnd() {
  draggedTaskId.value = null
  dragOverCol.value = null
}
function onDragEnterCol(colKey) {
  dragOverCol.value = colKey
}
function onDropCol(colKey) {
  if (draggedTaskId.value != null) {
    store.updateTaskStatus(draggedTaskId.value, { status: colKey })
  }
  draggedTaskId.value = null
  dragOverCol.value = null
}

const columns = computed(() => {
  if (!pr.value) return []
  return [
    { k: 'todo', l: 'TODO', dot: 'var(--mut2)' },
    { k: 'doing', l: 'IN PROGRESS', dot: 'var(--work)' },
    { k: 'done', l: 'DONE', dot: 'var(--grn)' },
  ].map((c) => {
    const cards = pr.value.tasks.filter((t) => t.status === c.k).map(mkCard)
    return { k: c.k, label: c.l, dot: c.dot, count: cards.length, cards }
  })
})

const staff = computed(() => {
  if (!pr.value) return []
  return pr.value.staff_ids.map((id) => {
    const a = store.agentById(id)
    const t = tone(a?.tone)
    const onProject = pr.value.tasks.filter((x) => x.agent_id === id).length
    return { name: a?.name || id, role: a?.role || '', mono: a?.mono || '?', avBg: t.avBg, avColor: t.avColor, onProject }
  })
})

const risks = computed(() => (pr.value?.risks || []).map((r) => ({
  title: r.title,
  sev: r.severity === 'high' ? 'high severity' : 'medium severity',
  bg: r.severity === 'high' ? 'var(--redbg)' : 'rgba(245,196,81,.09)',
  bd: r.severity === 'high' ? 'var(--redbd)' : 'rgba(245,196,81,.3)',
  metaColor: r.severity === 'high' ? 'var(--red)' : 'var(--amb)',
})))

const taskBreakdown = computed(() => {
  if (!pr.value) return { todo: 0, doing: 0, done: 0, blocked: 0 }
  const t = pr.value.tasks
  return {
    todo: t.filter((x) => x.status === 'todo').length,
    doing: t.filter((x) => x.status === 'doing').length,
    done: t.filter((x) => x.status === 'done').length,
    blocked: t.filter((x) => x.blocked).length,
  }
})

const lastUpdated = computed(() => (pr.value ? timeAgo(pr.value.updated_at) : ''))

// Honest by construction: every line here is either the project's own real
// field (objective, pm_note, updated_at) or a real count derived from real
// task/staff data — nothing here is invented flavor text.
const charter = computed(() => {
  if (!pr.value) return []
  const tb = taskBreakdown.value
  const staffLine = staff.value.length
    ? staff.value.map((s) => `${s.name} (${s.role})`).join(', ')
    : 'No agents staffed yet — install one from the Marketplace and assign it via Supervise.'
  return [
    { h: 'Objective', body: pr.value.charter_objective || 'No objective recorded yet.' },
    { h: 'Current status', body: `${pr.value.pm_note || 'No status note recorded yet.'} Last updated ${lastUpdated.value}.` },
    { h: 'Task breakdown', body: `${tb.done} done, ${tb.doing} in progress, ${tb.todo} to do out of ${pr.value.total || tb.done + tb.doing + tb.todo} total${tb.blocked ? `, ${tb.blocked} currently blocked` : ''}.` },
    { h: 'Staffing', body: staffLine },
  ]
})

// Voyage: before = real audit history (real timestamps, oldest first so it
// reads as a chronological log); during = the project's actual current
// phase/pct; after = remaining work in its existing order, showing a real
// due_date when one was actually set (never invented) and "ahead" otherwise.
const voyagePast = computed(() => {
  if (!store.briefing) return []
  return [...store.briefing.recent_audit].reverse().map((a) => ({
    date: new Date(a.created_at).toLocaleDateString(),
    text: a.text,
  }))
})

const voyageAhead = computed(() => {
  if (!store.briefing) return []
  return [...store.briefing.tasks_doing, ...store.briefing.tasks_todo].map((t) => ({
    ...t,
    dateLabel: t.due_date ? new Date(t.due_date).toLocaleDateString() : 'ahead',
  }))
})
</script>

<template>
  <div v-if="pr" style="max-width:1080px;margin:0 auto;display:flex;flex-direction:column;gap:22px">
    <div style="border:1px solid var(--border);border-radius:16px;background:var(--panel);padding:22px 24px">
      <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">
        <template v-for="(ph, i) in phases" :key="i">
          <div style="display:flex;align-items:center;gap:12px">
            <div style="display:flex;align-items:center;gap:8px;padding:7px 14px;border-radius:20px;font-size:13px;font-weight:600" :style="{ border: `1px solid ${ph.bd}`, background: ph.bg, color: ph.color }">
              <span>{{ ph.icon }}</span>{{ ph.label }}<span style="font-family:var(--mono);font-size:11px;opacity:.8">{{ ph.pct }}</span>
            </div>
            <span v-if="ph.connector" style="width:26px;height:1.5px;background:var(--border2)"></span>
          </div>
        </template>
      </div>
    </div>

    <div style="display:flex;gap:8px;align-items:center">
      <button v-for="tb in tabs" :key="tb.k" @click="store.setTab(tb.k)"
              style="padding:8px 16px;border-radius:9px;font-family:var(--sans);font-size:13px;font-weight:600;cursor:pointer"
              :style="{ border: `1px solid ${tb.bd}`, background: tb.bg, color: tb.color }">{{ tb.l }}</button>
      <button v-if="store.detailTab === 'kanban'" class="new-bug-btn" @click="showNewBug = true">+ New bug</button>
      <button class="ask-atlas-btn" :style="store.detailTab === 'kanban' ? '' : 'margin-left:auto'" @click="askAtlas">Ask Atlas</button>
    </div>

    <div v-if="showNewBug" class="modal-overlay" @click.self="showNewBug = false">
      <div class="modal-box">
        <div style="font-size:16px;font-weight:600;margin-bottom:14px">Report a bug</div>
        <label class="field-label">Title</label>
        <input v-model="newBug.title" class="field-input" placeholder="e.g. Sentinel Score not recalculating after DNS change" />
        <label class="field-label">Severity</label>
        <select v-model="newBug.severity" class="field-input">
          <option value="low">Low</option>
          <option value="medium">Medium</option>
          <option value="high">High</option>
          <option value="critical">Critical</option>
        </select>
        <div style="display:flex;gap:8px;margin-top:16px">
          <button class="btn-approve" :disabled="creatingBug" @click="submitNewBug">{{ creatingBug ? 'Creating…' : 'Create bug' }}</button>
          <button class="btn-cancel" @click="showNewBug = false">Cancel</button>
        </div>
      </div>
    </div>

    <div v-if="store.detailTab === 'kanban'" style="display:grid;grid-template-columns:repeat(3,1fr);gap:14px">
      <div v-for="col in columns" :key="col.label" class="kanban-col" :class="{ 'drag-over': dragOverCol === col.k }"
           @dragover.prevent @dragenter.prevent="onDragEnterCol(col.k)" @drop="onDropCol(col.k)">
        <div style="display:flex;align-items:center;gap:8px;padding:0 2px 4px">
          <span style="width:8px;height:8px;border-radius:2px" :style="{ background: col.dot }"></span>
          <span style="font-family:var(--mono);font-size:11px;letter-spacing:.08em;color:var(--mut)">{{ col.label }}</span>
          <span style="margin-left:auto;font-family:var(--mono);font-size:11px;color:var(--mut2)">{{ col.count }}</span>
        </div>
        <div v-for="(c, i) in col.cards" :key="i" class="kanban-card" :class="{ dragging: draggedTaskId === c.id }" title="Click to advance status · drag to move"
             draggable="true" @dragstart="onDragStart(c)" @dragend="onDragEnd" @click="cycleStatus(c)">
          <div style="display:flex;align-items:center;gap:6px">
            <span v-if="c.isBug" style="font-family:var(--mono);font-size:9px;font-weight:600;padding:2px 6px;border-radius:5px;background:var(--redbg)" :style="{ color: c.severityColor }">🐛 {{ c.severity || 'bug' }}</span>
            <div style="font-size:13px;font-weight:500;line-height:1.4">{{ c.title }}</div>
          </div>
          <div v-if="c.pendingApproval" style="font-family:var(--mono);font-size:9.5px;padding:3px 8px;border-radius:6px;background:var(--orgbg);color:var(--org2)">⏳ pending approval: {{ c.pendingApproval }}</div>
          <div v-if="c.outputNoteId" class="output-link" @click.stop="viewOutput(c.outputNoteId)">📄 view output</div>
          <div style="display:flex;align-items:center;gap:8px">
            <span style="font-family:var(--mono);font-size:9px;font-weight:600;padding:2px 6px;border-radius:5px" :style="{ background: c.roleBg, color: c.roleColor }">{{ c.role }}</span>
            <span v-if="c.status === 'done'" style="font-family:var(--mono);font-size:9.5px;color:var(--mut2)">completed by {{ c.agentName || 'you' }}</span>
            <select v-else class="assign-select-sm" :value="c.agentId" @change="onAssign(c, $event)" @click.stop @mousedown.stop>
              <option value="">unassigned</option>
              <option v-for="a in assignableAgents" :key="a.id" :value="a.id">{{ a.name }}</option>
            </select>
            <span v-if="c.dueDate" style="margin-left:auto;font-family:var(--mono);font-size:9px;color:var(--mut2)">due {{ c.dueDate }}</span>
            <span v-if="c.blocked && !c.pendingApproval" :style="{ marginLeft: c.dueDate ? '0' : 'auto' }" style="font-family:var(--mono);font-size:9px;padding:1px 6px;border-radius:5px;background:var(--redbg);color:var(--red)">blocked</span>
          </div>
        </div>
      </div>
    </div>

    <div v-else-if="store.detailTab === 'charter'" style="border:1px solid var(--border);border-radius:16px;background:var(--panel);padding:30px 34px">
      <div style="font-family:var(--mono);font-size:11px;color:var(--mut);display:flex;align-items:center;gap:8px;margin-bottom:18px">Live status — computed from real task and staffing data, not agent-generated.</div>
      <h2 style="margin:0 0 4px;font-size:24px;font-weight:700">Project Charter: {{ pr.name }}</h2>
      <div style="font-family:var(--mono);font-size:12px;color:var(--mut);margin-bottom:24px">{{ phaseNames[pr.phase] }} · {{ pr.pct }}% complete · {{ pr.staff_ids.length }} agents staffed</div>
      <div v-for="sec in charter" :key="sec.h" style="margin-bottom:22px">
        <h3 style="margin:0 0 8px;font-size:16px;font-weight:600;color:var(--work2)">{{ sec.h }}</h3>
        <p style="margin:0;font-size:14.5px;line-height:1.65;color:#cfd3e4">{{ sec.body }}</p>
      </div>
    </div>

    <div v-else-if="store.detailTab === 'overview'" style="display:flex;flex-direction:column;gap:16px">
      <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:12px">
        <div style="border:1px solid var(--border);border-radius:12px;background:var(--panel);padding:14px"><div style="font-size:22px;font-weight:600;color:var(--grn)">{{ taskBreakdown.done }}</div><div style="font-family:var(--mono);font-size:10px;color:var(--mut);margin-top:3px">done</div></div>
        <div style="border:1px solid var(--border);border-radius:12px;background:var(--panel);padding:14px"><div style="font-size:22px;font-weight:600;color:var(--work2)">{{ taskBreakdown.doing }}</div><div style="font-family:var(--mono);font-size:10px;color:var(--mut);margin-top:3px">in progress</div></div>
        <div style="border:1px solid var(--border);border-radius:12px;background:var(--panel);padding:14px"><div style="font-size:22px;font-weight:600;color:var(--mut)">{{ taskBreakdown.todo }}</div><div style="font-family:var(--mono);font-size:10px;color:var(--mut);margin-top:3px">to do</div></div>
        <div style="border:1px solid var(--border);border-radius:12px;background:var(--panel);padding:14px"><div style="font-size:22px;font-weight:600;color:var(--red)">{{ taskBreakdown.blocked }}</div><div style="font-family:var(--mono);font-size:10px;color:var(--mut);margin-top:3px">blocked</div></div>
      </div>
      <div style="font-family:var(--mono);font-size:11px;color:var(--mut2)">last updated {{ lastUpdated }}</div>
      <div style="display:grid;grid-template-columns:1.3fr 1fr;gap:16px">
      <div style="border:1px solid var(--border);border-radius:16px;background:var(--panel);padding:22px">
        <div style="font-family:var(--mono);font-size:11px;letter-spacing:.1em;color:var(--mut);margin-bottom:14px">STAFFED AGENTS</div>
        <div style="display:flex;flex-direction:column;gap:10px">
          <div v-for="s in staff" :key="s.mono" style="display:flex;align-items:center;gap:12px;padding:11px 13px;border-radius:11px;background:var(--bg2);border:1px solid var(--border)">
            <div style="width:32px;height:32px;border-radius:9px;display:flex;align-items:center;justify-content:center;font-family:var(--mono);font-size:10px;font-weight:600" :style="{ background: s.avBg, color: s.avColor }">{{ s.mono }}</div>
            <div style="flex:1"><div style="font-size:13.5px;font-weight:600">{{ s.name }}</div><div style="font-family:var(--mono);font-size:10.5px;color:var(--mut)">{{ s.role }}</div></div>
            <span style="font-family:var(--mono);font-size:11px;color:var(--mut)">{{ s.onProject }} tasks</span>
          </div>
        </div>
      </div>
      <div style="border:1px solid var(--border);border-radius:16px;background:var(--panel);padding:22px">
        <div style="font-family:var(--mono);font-size:11px;letter-spacing:.1em;color:var(--mut);margin-bottom:14px">OPEN RISKS</div>
        <div style="display:flex;flex-direction:column;gap:10px">
          <div v-for="(r, i) in risks" :key="i" style="padding:12px 13px;border-radius:11px" :style="{ background: r.bg, border: `1px solid ${r.bd}` }">
            <div style="font-size:13px;font-weight:500;margin-bottom:4px">{{ r.title }}</div>
            <div style="font-family:var(--mono);font-size:10.5px" :style="{ color: r.metaColor }">{{ r.sev }}</div>
          </div>
          <div v-if="risks.length === 0" style="padding:20px;text-align:center;color:var(--mut);font-size:13px">No open risks flagged.</div>
        </div>
      </div>
      </div>
    </div>

    <div v-else-if="store.detailTab === 'notes'" style="display:flex;flex-direction:column;gap:16px">
      <div v-if="store.projectNotes.length === 0" style="border:1px dashed var(--border2);border-radius:14px;padding:32px;text-align:center;color:var(--mut);font-size:13px">
        No reference documents yet — this is where long-form material (marketing plans, specs) lives once an agent needs something to act on.
      </div>
      <div v-for="n in store.projectNotes" :key="n.id" :id="`note-${n.id}`" style="border:1px solid var(--border);border-radius:16px;background:var(--panel);padding:24px 28px;scroll-margin-top:20px">
        <div style="display:flex;align-items:center;gap:10px;margin-bottom:6px;flex-wrap:wrap">
          <span style="font-family:var(--mono);font-size:10px;padding:2px 8px;border-radius:6px;background:var(--orgbg);color:var(--org2);font-weight:600">{{ n.category }}</span>
          <span v-if="n.task_id" style="font-family:var(--mono);font-size:10px;padding:2px 8px;border-radius:6px;background:var(--workbg);color:var(--work2)">→ output of task #{{ n.task_id }}</span>
          <span style="font-family:var(--mono);font-size:11px;color:var(--mut2)">{{ new Date(n.created_at).toLocaleDateString() }}</span>
        </div>
        <h2 style="margin:0 0 14px;font-size:19px;font-weight:700">{{ n.title }}</h2>
        <div class="note-body">{{ n.body }}</div>
      </div>
    </div>

    <div v-else-if="store.detailTab === 'support'" style="display:flex;flex-direction:column;gap:16px">
      <div class="new-case-box">
        <div style="font-family:var(--mono);font-size:11px;letter-spacing:.1em;color:var(--mut);margin-bottom:12px">LOG A NEW CASE</div>
        <div style="display:grid;grid-template-columns:1fr 2fr auto;gap:10px;align-items:start">
          <input v-model="newCase.reporter" class="field-input" placeholder="Reporting MSP" />
          <input v-model="newCase.title" class="field-input" placeholder="What did they report?" />
          <select v-model="newCase.severity" class="field-input" style="width:120px">
            <option value="low">Low</option>
            <option value="medium">Medium</option>
            <option value="high">High</option>
            <option value="critical">Critical</option>
          </select>
        </div>
        <textarea v-model="newCase.description" class="field-input field-textarea" style="margin-top:10px" placeholder="Description (optional)"></textarea>
        <button class="btn-approve" style="margin-top:10px" :disabled="creatingCase" @click="submitNewCase">{{ creatingCase ? 'Logging…' : 'Log case' }}</button>
      </div>

      <div v-if="store.supportCases.length === 0" style="border:1px dashed var(--border2);border-radius:14px;padding:32px;text-align:center;color:var(--mut);font-size:13px">
        No support cases logged for this project yet.
      </div>
      <div v-for="c in store.supportCases" :key="c.id" class="case-card">
        <div style="display:flex;align-items:center;gap:9px;flex-wrap:wrap">
          <span class="case-severity" :style="{ color: severityColor[c.severity] || 'var(--mut2)' }">{{ c.severity }}</span>
          <span class="case-reporter">{{ c.reporter }}</span>
          <span style="font-family:var(--mono);font-size:11px;color:var(--mut2)">{{ new Date(c.created_at).toLocaleDateString() }}</span>
          <span class="case-status" :class="`status-${c.status}`">{{ c.status }}</span>
        </div>
        <div style="font-size:14px;font-weight:600;margin:8px 0 4px">{{ c.title }}</div>
        <div v-if="c.description" style="font-size:13px;color:#c3c8dc;line-height:1.5;margin-bottom:10px">{{ c.description }}</div>
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
          <select class="assign-select-sm" :value="c.status" @change="setCaseStatus(c, $event.target.value)">
            <option v-for="s in caseStatuses" :key="s" :value="s">{{ s }}</option>
          </select>
          <span v-if="c.linked_task_id" style="font-family:var(--mono);font-size:10.5px;padding:2px 8px;border-radius:6px;background:var(--redbg);color:var(--red)">🐛 bug #{{ c.linked_task_id }} created</span>
          <button v-else class="make-bug-btn" @click="makeBugFromCase(c)">Create bug from this case</button>
        </div>
      </div>
    </div>

    <div v-else-if="store.detailTab === 'voyage'" style="display:flex;flex-direction:column;gap:16px">
      <div style="border:1px solid var(--border);border-radius:16px;background:var(--panel);padding:20px 24px">
        <div style="font-family:var(--mono);font-size:11px;letter-spacing:.1em;color:var(--mut);margin-bottom:6px">VOYAGE — BEFORE, DURING, AFTER</div>
        <div style="font-size:12.5px;color:var(--mut2);line-height:1.5">Ports already visited use real dates from the audit log. The route ahead is ordered, not scheduled — no dates are invented for work that hasn't happened yet.</div>
      </div>

      <div v-if="!store.briefing" style="border:1px dashed var(--border2);border-radius:14px;padding:32px;text-align:center;color:var(--mut);font-size:13px">Loading voyage data…</div>
      <div v-else style="border:1px solid var(--border);border-radius:16px;background:var(--panel);padding:26px 22px;overflow-x:auto">
        <div style="display:flex;align-items:stretch;gap:0;min-width:max-content">
          <div v-for="(w, i) in voyagePast" :key="'past' + i" class="voyage-port">
            <div v-if="i > 0" class="voyage-line past"></div>
            <div class="voyage-dot done">✓</div>
            <div class="voyage-label">
              <div class="voyage-date">{{ w.date }}</div>
              <div class="voyage-text">{{ w.text }}</div>
            </div>
          </div>

          <div class="voyage-port">
            <div v-if="voyagePast.length" class="voyage-line past"></div>
            <div class="voyage-dot current">◉</div>
            <div class="voyage-label">
              <div class="voyage-date" style="color:var(--work2)">now</div>
              <div class="voyage-text" style="font-weight:600">{{ phaseNames[pr.phase] }} · {{ pr.pct }}%</div>
            </div>
          </div>

          <div v-for="(t, i) in voyageAhead" :key="'ahead' + i" class="voyage-port">
            <div class="voyage-line ahead"></div>
            <div class="voyage-dot ahead">○</div>
            <div class="voyage-label">
              <div class="voyage-date" :style="{ color: t.due_date ? 'var(--work2)' : 'var(--mut2)' }">{{ t.dateLabel }}</div>
              <div class="voyage-text">{{ t.title }}<span v-if="t.blocked" style="margin-left:6px;font-family:var(--mono);font-size:9px;padding:1px 6px;border-radius:5px;background:var(--redbg);color:var(--red)">blocked</span></div>
            </div>
          </div>

          <div v-if="!voyagePast.length && !voyageAhead.length" style="padding:20px;color:var(--mut);font-size:13px">No history or remaining work recorded yet.</div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ask-atlas-btn{margin-left:auto;padding:8px 16px;border-radius:9px;font-family:var(--sans);font-size:13px;font-weight:600;cursor:pointer;border:1px solid var(--workbd);background:var(--workbg);color:var(--work2)}
.ask-atlas-btn:hover{filter:brightness(1.1)}
.new-bug-btn{margin-left:auto;padding:8px 16px;border-radius:9px;font-family:var(--sans);font-size:13px;font-weight:600;cursor:pointer;border:1px solid var(--redbd);background:var(--redbg);color:var(--red)}
.new-bug-btn:hover{filter:brightness(1.1)}

.modal-overlay{position:fixed;inset:0;background:rgba(0,0,0,.5);display:flex;align-items:center;justify-content:center;z-index:100}
.modal-box{width:420px;max-width:90vw;border:1px solid var(--border2);border-radius:16px;background:var(--panel);padding:22px 24px;box-shadow:0 20px 60px rgba(0,0,0,.4)}
.field-label{display:block;font-family:var(--mono);font-size:10px;letter-spacing:.06em;color:var(--mut2);margin:14px 0 6px}
.field-label:first-of-type{margin-top:0}
.field-input{width:100%;box-sizing:border-box;border-radius:9px;border:1px solid var(--border2);background:var(--bg2);color:var(--tx);font-family:var(--sans);font-size:13px;padding:9px 11px;outline:none}
.field-input:focus{border-color:var(--org)}
.field-textarea{min-height:60px;resize:vertical;font-family:var(--sans)}
.btn-approve{padding:8px 15px;border-radius:9px;border:1px solid rgba(75,217,154,.35);background:rgba(75,217,154,.13);color:var(--grn);font-family:var(--sans);font-size:13px;font-weight:600;cursor:pointer}
.btn-approve:hover{background:rgba(75,217,154,.22)}
.btn-approve:disabled{opacity:.6;cursor:default}
.btn-cancel{padding:8px 15px;border-radius:9px;border:1px solid var(--border2);background:transparent;color:var(--mut);font-family:var(--sans);font-size:12.5px;cursor:pointer}

.new-case-box{border:1px solid var(--border);border-radius:16px;background:var(--panel);padding:20px 22px}
.case-card{border:1px solid var(--border);border-radius:14px;background:var(--panel);padding:16px 18px}
.case-severity{font-family:var(--mono);font-size:9.5px;font-weight:600;text-transform:uppercase;padding:2px 8px;border-radius:6px;background:rgba(255,255,255,.06)}
.case-reporter{font-size:13.5px;font-weight:600}
.case-status{font-family:var(--mono);font-size:9.5px;padding:2px 8px;border-radius:6px;margin-left:auto;text-transform:uppercase}
.status-open{background:var(--orgbg);color:var(--org2)}
.status-investigating{background:var(--workbg);color:var(--work2)}
.status-waiting{background:rgba(245,196,81,.12);color:var(--amb)}
.status-resolved{background:rgba(75,217,154,.13);color:var(--grn)}
.make-bug-btn{font-family:var(--mono);font-size:10.5px;padding:3px 10px;border-radius:6px;border:1px solid var(--redbd);background:var(--redbg);color:var(--red);cursor:pointer}
.make-bug-btn:hover{filter:brightness(1.15)}
.kanban-col{border:1px solid var(--border);border-radius:14px;background:var(--bg2);padding:14px;display:flex;flex-direction:column;gap:10px;transition:border-color .12s,background .12s}
.kanban-col.drag-over{border-color:var(--work);background:var(--workbg)}
.kanban-card{border:1px solid var(--border);border-radius:11px;background:var(--panel);padding:13px 14px;display:flex;flex-direction:column;gap:9px;cursor:pointer}
.kanban-card:hover{border-color:var(--border2)}
.kanban-card.dragging{opacity:.4}
.assign-select-sm{height:20px;padding:0 4px;border-radius:5px;border:1px solid var(--border2);background:var(--bg2);color:var(--mut);font-family:var(--sans);font-size:10px;outline:none;max-width:110px;cursor:pointer}
.assign-select-sm:hover{border-color:var(--work)}
.output-link{font-family:var(--mono);font-size:9.5px;padding:3px 8px;border-radius:6px;background:var(--workbg);color:var(--work2);cursor:pointer;width:fit-content}
.output-link:hover{filter:brightness(1.15)}
.note-body{white-space:pre-wrap;font-size:13.5px;line-height:1.65;color:#cfd3e4}

.voyage-port{position:relative;display:flex;flex-direction:column;align-items:center;width:180px;flex-shrink:0;padding-top:6px}
.voyage-line{position:absolute;top:17px;right:50%;width:180px;height:2px;background:var(--border2)}
.voyage-line.past{background:var(--grn);opacity:.4}
.voyage-line.ahead{background:var(--border2)}
.voyage-dot{width:34px;height:34px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:14px;font-weight:600;z-index:1;flex-shrink:0}
.voyage-dot.done{background:rgba(75,217,154,.12);border:1.5px solid var(--grn);color:var(--grn)}
.voyage-dot.current{background:var(--workbg);border:1.5px solid var(--workbd);color:var(--work2)}
.voyage-dot.ahead{background:var(--bg2);border:1.5px dashed var(--border2);color:var(--mut2)}
.voyage-label{margin-top:10px;text-align:center;padding:0 8px}
.voyage-date{font-family:var(--mono);font-size:10px;color:var(--mut2);margin-bottom:4px}
.voyage-text{font-size:12px;line-height:1.4;color:var(--mut)}
</style>
