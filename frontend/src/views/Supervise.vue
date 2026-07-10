<script setup>
import { computed, ref } from 'vue'
import { useAppStore } from '../store'
import { decorateAgent } from '../lib/tone'
import { timeAgo } from '../lib/format'

const store = useAppStore()

const agents = computed(() => store.agents.filter((a) => !a.is_orchestrator || a.id === 'founder').map(decorateAgent))

const columns = computed(() => agents.value.map((a) => ({
  agent: a,
  tasks: store.tasks
    .filter((t) => t.agent_id === a.id)
    .sort((x, y) => (x.status === y.status ? 0 : x.status === 'done' ? 1 : y.status === 'done' ? -1 : 0)),
})))

const openForm = ref(null) // agent id currently showing the assign form
const draftTitle = ref('')
const draftProject = ref('')
const draftDueDate = ref('') // optional, human-set only — never defaulted or inferred

function toggleForm(agentId) {
  openForm.value = openForm.value === agentId ? null : agentId
  draftTitle.value = ''
  draftProject.value = ''
  draftDueDate.value = ''
}

async function submitAssign(agentId) {
  const title = draftTitle.value.trim()
  if (!title) return
  await store.assignTask({ title, agentId, projectId: draftProject.value || null, dueDate: draftDueDate.value || null })
  toggleForm(null)
}

function projectName(id) {
  return store.projects.find((p) => p.id === id)?.name || 'General'
}

function cycleStatus(task) {
  const next = { todo: 'doing', doing: 'done', done: 'todo' }[task.status]
  store.updateTaskStatus(task.id, { status: next })
}

const statusDot = { todo: 'var(--mut2)', doing: 'var(--work)', done: 'var(--grn)' }
</script>

<template>
  <div style="max-width:1400px;margin:0 auto">
    <div v-if="columns.length === 0" style="border:1px dashed var(--border2);border-radius:14px;padding:44px;text-align:center;color:var(--mut);font-size:14px">
      No active agents yet — install one from the Marketplace to start assigning work.
    </div>
    <div style="display:grid;grid-auto-flow:column;grid-auto-columns:minmax(280px,1fr);gap:16px;overflow-x:auto;padding-bottom:8px">
      <div v-for="col in columns" :key="col.agent.id" style="border:1px solid var(--border);border-radius:14px;background:var(--bg2);padding:14px;display:flex;flex-direction:column;gap:10px;min-height:120px">
        <div style="display:flex;align-items:center;gap:10px">
          <div style="width:28px;height:28px;border-radius:8px;display:flex;align-items:center;justify-content:center;font-family:var(--mono);font-size:9px;font-weight:600" :style="{ background: col.agent.avBg, color: col.agent.avColor }">{{ col.agent.mono }}</div>
          <div style="flex:1;min-width:0">
            <div style="font-size:13.5px;font-weight:600">{{ col.agent.name }}</div>
            <div style="font-family:var(--mono);font-size:10px;color:var(--mut)">{{ col.tasks.length }} task{{ col.tasks.length === 1 ? '' : 's' }}</div>
          </div>
        </div>

        <div style="display:flex;flex-direction:column;gap:8px">
          <div v-for="t in col.tasks" :key="t.id" class="task-card" @click="cycleStatus(t)">
            <div style="font-size:12.5px;font-weight:500;line-height:1.4">{{ t.title }}</div>
            <div style="display:flex;align-items:center;gap:8px;margin-top:6px">
              <span style="width:6px;height:6px;border-radius:50%" :style="{ background: statusDot[t.status] }"></span>
              <span style="font-family:var(--mono);font-size:9.5px;color:var(--mut2)">{{ t.status }} · {{ projectName(t.project_id) }}</span>
            </div>
          </div>
          <div v-if="col.tasks.length === 0" style="font-size:12px;color:var(--mut2);padding:8px 2px">Nothing assigned.</div>
        </div>

        <div v-if="openForm === col.agent.id" class="assign-form">
          <input v-model="draftTitle" placeholder="Task title…" class="assign-input" @keydown.enter="submitAssign(col.agent.id)">
          <select v-model="draftProject" class="assign-select">
            <option value="">General (no project)</option>
            <option v-for="p in store.projects" :key="p.id" :value="p.id">{{ p.name }}</option>
          </select>
          <input v-model="draftDueDate" type="date" class="assign-input" title="Due date (optional)">
          <div style="display:flex;gap:6px">
            <button class="assign-submit" @click="submitAssign(col.agent.id)">Assign</button>
            <button class="assign-cancel" @click="toggleForm(null)">Cancel</button>
          </div>
        </div>
        <button v-else class="add-task-btn" @click="toggleForm(col.agent.id)">+ Assign task</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.task-card{border:1px solid var(--border);border-radius:10px;background:var(--panel);padding:10px 11px;cursor:pointer}
.task-card:hover{border-color:var(--border2)}
.add-task-btn{font-family:var(--sans);font-size:12px;padding:8px;border-radius:9px;border:1px dashed var(--border2);background:transparent;color:var(--mut);cursor:pointer}
.add-task-btn:hover{color:var(--tx);border-color:var(--org)}
.assign-form{display:flex;flex-direction:column;gap:6px;border:1px solid var(--orgbd);border-radius:10px;background:var(--panel);padding:10px}
.assign-input{width:100%;height:32px;padding:0 9px;border-radius:7px;border:1px solid var(--border2);background:var(--bg2);color:var(--tx);font-family:var(--sans);font-size:12.5px;outline:none;box-sizing:border-box}
.assign-input:focus{border-color:var(--org)}
.assign-select{width:100%;height:32px;padding:0 9px;border-radius:7px;border:1px solid var(--border2);background:var(--bg2);color:var(--tx);font-family:var(--sans);font-size:12px;outline:none}
.assign-submit{flex:1;padding:7px;border-radius:7px;border:1px solid var(--orgbd);background:linear-gradient(150deg,var(--org),#6f5ff0);color:#0d0f16;font-family:var(--sans);font-size:12px;font-weight:600;cursor:pointer}
.assign-cancel{flex:1;padding:7px;border-radius:7px;border:1px solid var(--border2);background:transparent;color:var(--mut);font-family:var(--sans);font-size:12px;cursor:pointer}
</style>
