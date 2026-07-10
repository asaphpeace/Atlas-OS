<script setup>
import { computed, nextTick, ref } from 'vue'
import { useAppStore } from '../store'
import { decorateAgent } from '../lib/tone'
import { hhmm } from '../lib/format'
import FeedbackForm from './FeedbackForm.vue'

const store = useAppStore()
const executingTaskId = ref(null)
const executeError = ref('')
const autoExecuteError = ref('')

const agent = computed(() => (store.agentDetail ? decorateAgent(store.agentDetail) : null))

// Real tasks for this agent, not the static tasks_today/week_actions columns
// on the Agent row itself (never updated when work is actually assigned or
// completed) — this is what was missing that made "manage agent" show no
// tasks at all.
const agentTasks = computed(() => {
  if (!agent.value) return []
  return store.tasks
    .filter((t) => t.agent_id === agent.value.id)
    .map((t) => ({
      ...t,
      projectName: store.projects.find((p) => p.id === t.project_id)?.name || 'General',
      dot: t.status === 'done' ? 'var(--grn)' : t.status === 'doing' ? 'var(--work)' : 'var(--mut2)',
    }))
})
const openTaskCount = computed(() => agentTasks.value.filter((t) => t.status !== 'done').length)

// Real completion rate (done / total of this agent's actual tasks) instead
// of the static success_rate column, which is always "—" and never updates.
// Dash when nothing's been assigned yet — 0% would misleadingly read as a
// track record of failure rather than "no data."
const completionRate = computed(() => {
  const total = agentTasks.value.length
  if (!total) return '—'
  const done = agentTasks.value.filter((t) => t.status === 'done').length
  return `${Math.round((done / total) * 100)}%`
})

// Real "this week" — audit events actually attributed to this agent in the
// last 7 days, not the static week_actions column (never updated).
const thisWeekCount = computed(() => {
  if (!agent.value) return 0
  const weekAgo = Date.now() - 7 * 24 * 60 * 60 * 1000
  return store.audit.filter((a) => a.agent_id === agent.value.id && new Date(a.created_at).getTime() >= weekAgo).length
})

const metrics = computed(() => (agent.value ? [
  { label: 'open tasks', value: `${openTaskCount.value}` },
  { label: 'completion rate', value: completionRate.value },
  { label: 'this week', value: `${thisWeekCount.value}` },
] : []))
const pauseLabel = computed(() => (agent.value?.paused ? 'Resume agent' : 'Pause agent'))

async function directViaLogos() {
  const name = agent.value.name
  store.closeAgent()
  await store.openLogos('cos')
  await store.ask(`Direct ${name} on my behalf`)
}

// Done tasks may have a real output note attached (via complete_task) — jump
// to it. AgentDetailPanel spans tasks across arbitrary projects, so notes
// aren't preloaded the way they are on a single Project Detail screen;
// fetch them on demand by opening that task's project.
async function viewTaskOutput(task) {
  if (task.status !== 'done' || !task.project_id) return
  const taskId = task.id
  store.closeAgent()
  await store.openProject(task.project_id)
  store.setTab('notes')
  await nextTick()
  const note = store.projectNotes.find((n) => n.task_id === taskId)
  if (note) {
    nextTick(() => document.getElementById(`note-${note.id}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' }))
  }
}

// Real model call — takes a few seconds, so the button shows a loading
// state rather than looking unresponsive.
async function startTask(task) {
  executeError.value = ''
  executingTaskId.value = task.id
  try {
    await store.executeTask(task.id)
  } catch (e) {
    executeError.value = e.response?.data?.detail || `${task.title}: execution failed.`
  } finally {
    executingTaskId.value = null
  }
}

async function onToggleAutoExecute() {
  autoExecuteError.value = ''
  try {
    await store.toggleAutoExecute(agent.value.id)
  } catch (e) {
    autoExecuteError.value = e.response?.data?.detail || 'Could not change auto-execute.'
  }
}
</script>

<template>
  <div v-if="agent">
    <div @click="store.closeAgent()" style="position:fixed;inset:0;background:rgba(6,7,12,.55);backdrop-filter:blur(2px);z-index:42"></div>
    <div style="position:fixed;top:0;right:0;bottom:0;width:460px;max-width:92vw;z-index:43;display:flex;flex-direction:column;background:var(--panel);border-left:1px solid var(--border2);box-shadow:-24px 0 60px rgba(0,0,0,.5);animation:slideIn .28s ease both">
      <div style="display:flex;align-items:center;gap:13px;padding:20px;border-bottom:1px solid var(--border)">
        <div style="width:44px;height:44px;border-radius:12px;flex-shrink:0;display:flex;align-items:center;justify-content:center;font-family:var(--mono);font-size:13px;font-weight:600" :style="{ background: agent.avBg, color: agent.avColor }">{{ agent.mono }}</div>
        <div style="flex:1;line-height:1.3"><div style="font-size:16px;font-weight:600">{{ agent.name }}</div><div style="font-family:var(--mono);font-size:11px;color:var(--mut)">{{ agent.role }}</div></div>
        <span style="font-family:var(--mono);font-size:10.5px;display:flex;align-items:center;gap:6px" :style="{ color: agent.statusColor }"><span style="width:7px;height:7px;border-radius:50%" :style="{ background: agent.dot }"></span>{{ agent.status }}</span>
        <button class="close-btn" @click="store.closeAgent()">×</button>
      </div>
      <div style="flex:1;overflow-y:auto;padding:20px;display:flex;flex-direction:column;gap:20px">
        <p style="margin:0;font-size:14px;line-height:1.55;color:#cfd3e4">{{ agent.desc }}</p>
        <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px">
          <div v-for="m in metrics" :key="m.label" style="border:1px solid var(--border);border-radius:12px;background:var(--bg2);padding:13px">
            <div style="font-size:20px;font-weight:600">{{ m.value }}</div>
            <div style="font-family:var(--mono);font-size:10px;color:var(--mut);margin-top:3px">{{ m.label }}</div>
          </div>
        </div>
        <div style="display:flex;flex-direction:column;gap:10px">
          <div style="display:flex;align-items:center;justify-content:space-between;padding:12px 14px;border-radius:11px;border:1px solid var(--border);background:var(--bg2)">
            <div>
              <div style="font-family:var(--mono);font-size:12px;color:var(--mut)">autonomy level</div>
              <div style="font-size:11px;color:var(--mut2);margin-top:2px;max-width:280px">"high" is required before auto-execute can be turned on.</div>
            </div>
            <button class="autonomy-badge" :class="{ high: agent.autonomy === 'high' }" @click="store.toggleAutonomy(agent.id)" :title="`Click to switch to ${agent.autonomy === 'high' ? 'supervised' : 'high'}`">{{ agent.autonomy }}</button>
          </div>
          <div style="display:flex;align-items:center;justify-content:space-between;padding:12px 14px;border-radius:11px;border:1px solid var(--border);background:var(--bg2)"><span style="font-family:var(--mono);font-size:12px;color:var(--mut)">powered by</span><span style="font-family:var(--mono);font-size:11.5px;color:var(--tx);font-weight:500">▲ {{ agent.plugin }}</span></div>
          <div style="display:flex;align-items:center;justify-content:space-between;padding:12px 14px;border-radius:11px;border:1px solid var(--border);background:var(--bg2)">
            <div>
              <div style="font-family:var(--mono);font-size:12px;color:var(--mut)">auto-execute new tasks</div>
              <div style="font-size:11px;color:var(--mut2);margin-top:2px;max-width:280px">
                <template v-if="agent.autonomy === 'high'">Real model call, real cost, the moment a task is assigned — off means you click "Start task" yourself.</template>
                <template v-else>Requires "high" autonomy — raise it above to enable.</template>
              </div>
            </div>
            <button class="toggle-switch" :class="{ on: agent.auto_execute }" :disabled="agent.autonomy !== 'high'" @click="onToggleAutoExecute">{{ agent.auto_execute ? 'ON' : 'OFF' }}</button>
          </div>
          <div v-if="autoExecuteError" style="font-size:12px;color:var(--red)">{{ autoExecuteError }}</div>
        </div>
        <div>
          <div class="section-label">TASKS ({{ agentTasks.length }})</div>
          <div v-if="executeError" style="font-size:12px;color:var(--red);padding:6px 2px 10px">{{ executeError }}</div>
          <div style="display:flex;flex-direction:column;gap:8px">
            <div v-for="t in agentTasks" :key="t.id" class="task-row" :class="{ clickable: t.status === 'done' }" @click="viewTaskOutput(t)">
              <span style="width:7px;height:7px;border-radius:50%;flex-shrink:0" :style="{ background: t.dot }"></span>
              <div style="flex:1;min-width:0">
                <div style="font-size:13px;font-weight:500;line-height:1.35">{{ t.title }}</div>
                <div style="font-family:var(--mono);font-size:10.5px;color:var(--mut2);display:flex;align-items:center;gap:8px">
                  <span>#{{ t.id }} · {{ t.status }} · {{ t.projectName }}</span>
                  <span class="task-audit-link" @click.stop="store.viewTaskAudit(t.id)">audit →</span>
                </div>
              </div>
              <span v-if="t.status === 'done'" style="font-family:var(--mono);font-size:10px;color:var(--work2);flex-shrink:0">view output →</span>
              <button v-else-if="t.status === 'todo'" class="start-task-btn" :disabled="executingTaskId === t.id" @click.stop="startTask(t)">
                {{ executingTaskId === t.id ? 'Working…' : 'Start task' }}
              </button>
            </div>
            <div v-if="agentTasks.length === 0" style="font-size:12.5px;color:var(--mut2);padding:8px 2px">Nothing assigned yet.</div>
          </div>
        </div>
        <div>
          <div style="display:flex;align-items:baseline;justify-content:space-between">
            <div class="section-label">RECENT ACTIVITY</div>
            <span class="view-audit-link" @click="store.viewAgentAudit(agent.id)">full audit trail →</span>
          </div>
          <div style="display:flex;flex-direction:column">
            <div v-for="ev in agent.activity" :key="ev.id" style="display:flex;gap:14px;padding:10px 2px;border-bottom:1px solid var(--border)">
              <span style="font-family:var(--mono);font-size:11px;color:var(--mut2);width:44px;flex-shrink:0">{{ hhmm(ev.created_at) }}</span>
              <span style="font-size:13px;color:var(--mut)">{{ ev.text }}</span>
            </div>
          </div>
        </div>

        <FeedbackForm :agent-id="agent.id" :feedback="agent.feedback" />
      </div>
      <div style="padding:16px 20px;border-top:1px solid var(--border);display:flex;gap:10px">
        <button class="btn-pause" @click="store.togglePause(agent.id)">{{ pauseLabel }}</button>
        <button class="btn-direct" @click="directViaLogos">Direct via Logos</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.section-label{font-family:var(--mono);font-size:10.5px;letter-spacing:.12em;color:var(--mut2);margin-bottom:9px}
.task-row{display:flex;align-items:center;gap:10px;padding:10px 12px;border-radius:10px;border:1px solid var(--border);background:var(--bg2)}
.task-row.clickable{cursor:pointer}
.task-row.clickable:hover{border-color:var(--work)}
.start-task-btn{flex-shrink:0;font-family:var(--sans);font-size:11px;font-weight:600;padding:6px 11px;border-radius:8px;border:1px solid var(--orgbd);background:var(--orgbg);color:var(--org2);cursor:pointer}
.start-task-btn:hover{filter:brightness(1.15)}
.start-task-btn:disabled{opacity:.6;cursor:default}
.toggle-switch{flex-shrink:0;font-family:var(--mono);font-size:10.5px;font-weight:600;padding:5px 12px;border-radius:20px;border:1px solid var(--border2);background:var(--panel2);color:var(--mut);cursor:pointer}
.toggle-switch.on{border-color:var(--workbd);background:var(--workbg);color:var(--work2)}
.toggle-switch:disabled{opacity:.45;cursor:not-allowed}
.autonomy-badge{flex-shrink:0;font-family:var(--mono);font-size:11.5px;font-weight:600;padding:3px 10px;border-radius:20px;border:1px solid var(--border2);background:var(--panel2);color:var(--mut);cursor:pointer}
.autonomy-badge:hover{filter:brightness(1.2)}
.autonomy-badge.high{border-color:var(--orgbd);background:var(--orgbg);color:var(--org2)}
.task-audit-link{color:var(--mut2);cursor:pointer;text-decoration:underline;text-decoration-style:dotted}
.task-audit-link:hover{color:var(--tx)}
.view-audit-link{font-family:var(--mono);font-size:10.5px;color:var(--mut);cursor:pointer}
.view-audit-link:hover{color:var(--tx)}
.btn-pause{flex:1;height:42px;border-radius:11px;border:1px solid var(--border2);background:var(--panel2);color:var(--tx);font-family:var(--sans);font-size:13px;font-weight:600;cursor:pointer}
.btn-pause:hover{border-color:var(--amb);color:var(--amb)}
.btn-direct{flex:1;height:42px;border-radius:11px;border:1px solid var(--orgbd);background:linear-gradient(150deg,var(--org),#6f5ff0);color:#0d0f16;font-family:var(--sans);font-size:13px;font-weight:600;cursor:pointer}
.btn-direct:hover{filter:brightness(1.08)}
</style>
