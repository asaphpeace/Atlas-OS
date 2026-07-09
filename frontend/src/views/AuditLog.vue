<script setup>
import { computed, ref } from 'vue'
import { useAppStore } from '../store'
import { tone } from '../lib/tone'
import { hhmm } from '../lib/format'
import { api } from '../api'

const store = useAppStore()

const TAGS = ['approved', 'rejected', 'self-report', 'assigned', 'clean', 'auto', 'phase', 'gated']

const audit = computed(() => store.audit.map((e) => {
  const t = tone(e.tone)
  return { ...e, avBg: t.avBg, avColor: t.avColor, tagBg: t.tagBg, tagColor: t.tagColor, timeLabel: hhmm(e.created_at) }
}))

const expandedId = ref(null)
const linkedApproval = ref(null)
const loadingDetail = ref(false)

function agentName(id) {
  return store.agentById(id)?.name || null
}

async function toggleExpand(ev) {
  if (expandedId.value === ev.id) {
    expandedId.value = null
    return
  }
  expandedId.value = ev.id
  linkedApproval.value = null
  if (ev.approval_id) {
    loadingDetail.value = true
    try {
      const res = await api.get(`/approvals/${ev.approval_id}`)
      linkedApproval.value = res.data
    } finally {
      loadingDetail.value = false
    }
  }
}

function linkedTask(ev) {
  return ev.task_id ? store.tasks.find((t) => t.id === ev.task_id) : null
}
</script>

<template>
  <div style="max-width:880px;margin:0 auto;display:flex;flex-direction:column;gap:14px">
    <div style="display:flex;gap:10px;flex-wrap:wrap">
      <select class="filter-select" :value="store.auditFilter.agentId || ''" @change="store.setAuditFilter({ agentId: $event.target.value || null })">
        <option value="">All agents</option>
        <option v-for="a in store.agents" :key="a.id" :value="a.id">{{ a.name }}</option>
      </select>
      <select class="filter-select" :value="store.auditFilter.tag || ''" @change="store.setAuditFilter({ tag: $event.target.value || null })">
        <option value="">All event types</option>
        <option v-for="t in TAGS" :key="t" :value="t">{{ t }}</option>
      </select>
      <span v-if="store.auditFilter.taskId" class="task-filter-chip">Task #{{ store.auditFilter.taskId }}</span>
      <span v-if="store.auditFilter.agentId || store.auditFilter.tag || store.auditFilter.taskId" class="clear-filter" @click="store.setAuditFilter({ agentId: null, tag: null, taskId: null })">clear filters ×</span>
    </div>

    <div style="border:1px solid var(--border);border-radius:16px;background:var(--panel);overflow:hidden">
      <template v-for="ev in audit" :key="ev.id">
        <div class="audit-row" @click="toggleExpand(ev)">
          <span style="font-family:var(--mono);font-size:11.5px;color:var(--mut2);width:52px;flex-shrink:0;padding-top:2px">{{ ev.timeLabel }}</span>
          <div style="width:26px;height:26px;border-radius:7px;flex-shrink:0;display:flex;align-items:center;justify-content:center;font-family:var(--mono);font-size:9px;font-weight:600" :style="{ background: ev.avBg, color: ev.avColor }">{{ ev.mono }}</div>
          <div style="flex:1"><div style="font-size:14px">{{ ev.text }}</div><div style="font-family:var(--mono);font-size:11px;color:var(--mut2);margin-top:3px">{{ ev.agent_label }}</div></div>
          <span style="font-family:var(--mono);font-size:10.5px;padding:2px 8px;border-radius:6px;height:fit-content" :style="{ background: ev.tagBg, color: ev.tagColor }">{{ ev.tag }}</span>
        </div>
        <div v-if="expandedId === ev.id" class="audit-detail">
          <div v-if="loadingDetail" style="color:var(--mut);font-size:12.5px">Loading…</div>
          <template v-else>
            <div v-if="linkedApproval">
              <div v-if="linkedApproval.justification" class="detail-block">
                <span class="detail-label">AGENT'S JUSTIFICATION</span>
                <div>{{ linkedApproval.justification }}</div>
              </div>
              <div v-if="linkedApproval.resolution_note" class="detail-block">
                <span class="detail-label">YOUR REASONING</span>
                <div>{{ linkedApproval.resolution_note }}</div>
              </div>
              <div v-if="!linkedApproval.justification && !linkedApproval.resolution_note" style="color:var(--mut);font-size:12.5px">No justification or reasoning was recorded for this decision.</div>
            </div>
            <div v-else-if="linkedTask(ev)" class="detail-block">
              <span class="detail-label">LINKED TASK</span>
              <div>#{{ linkedTask(ev).id }} — {{ linkedTask(ev).title }} · {{ linkedTask(ev).status }}</div>
            </div>
            <div v-else-if="ev.task_id" class="detail-block">
              <span class="detail-label">LINKED TASK</span>
              <div>#{{ ev.task_id }} (no longer in the active task list)</div>
            </div>
            <div v-else style="color:var(--mut);font-size:12.5px">No additional detail linked to this event.</div>
          </template>
        </div>
      </template>
      <div v-if="audit.length === 0" style="padding:30px;text-align:center;color:var(--mut);font-size:13px">No events match this filter.</div>
    </div>
  </div>
</template>

<style scoped>
.filter-select{height:34px;padding:0 10px;border-radius:8px;border:1px solid var(--border2);background:var(--panel);color:var(--tx);font-family:var(--sans);font-size:12.5px;outline:none}
.task-filter-chip{display:flex;align-items:center;font-family:var(--mono);font-size:11.5px;color:var(--work2);background:var(--workbg);border:1px solid var(--workbd);padding:0 10px;border-radius:8px}
.clear-filter{display:flex;align-items:center;font-family:var(--mono);font-size:11.5px;color:var(--mut);cursor:pointer}
.clear-filter:hover{color:var(--tx)}
.audit-row{display:flex;gap:16px;padding:15px 20px;border-bottom:1px solid var(--border);cursor:pointer}
.audit-row:hover{background:var(--panel2)}
.audit-detail{padding:14px 20px 16px 88px;border-bottom:1px solid var(--border);background:var(--bg2)}
.detail-block{margin-bottom:10px;font-size:12.5px;color:#c3c8dc;line-height:1.5}
.detail-block:last-child{margin-bottom:0}
.detail-label{font-family:var(--mono);font-size:9.5px;letter-spacing:.08em;color:var(--mut2);display:block;margin-bottom:3px}
</style>
