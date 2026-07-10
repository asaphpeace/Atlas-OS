<script setup>
import { computed, ref } from 'vue'
import { useAppStore } from '../store'
import { tone } from '../lib/tone'
import { hhmm } from '../lib/format'
import { api } from '../api'

const store = useAppStore()

const TAGS = ['approved', 'rejected', 'self-report', 'assigned', 'status', 'chat', 'clean', 'auto', 'phase', 'gated']

// Manually-maintained approximation, not a live FX feed — this is an
// internal cost-visibility tool, not a billing system, so a periodically
// updated constant is enough. Update if the rand moves meaningfully.
const ZAR_PER_USD = 18.5

function formatUsd(v) {
  return `$${(v ?? 0).toFixed(4)}`
}

function formatZar(v) {
  return `R${((v ?? 0) * ZAR_PER_USD).toFixed(2)}`
}

const audit = computed(() => store.audit.map((e) => {
  const t = tone(e.tone)
  return { ...e, avBg: t.avBg, avColor: t.avColor, tagBg: t.tagBg, tagColor: t.tagColor, timeLabel: hhmm(e.created_at) }
}))

const expandedId = ref(null)
const linkedApproval = ref(null)
const loadingDetail = ref(false)
const usageModalEvent = ref(null)

function agentName(id) {
  return store.agentById(id)?.name || null
}

function openUsage(ev) {
  usageModalEvent.value = ev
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
          <button v-if="ev.usage" class="usage-btn" @click.stop="openUsage(ev)">Usage</button>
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

    <div v-if="usageModalEvent" class="modal-overlay" @click.self="usageModalEvent = null">
      <div class="modal-box usage-modal">
        <div style="font-size:16px;font-weight:600;margin-bottom:2px">Model usage</div>
        <div style="font-family:var(--mono);font-size:11.5px;color:var(--mut2);margin-bottom:16px">{{ usageModalEvent.text }}</div>
        <div class="usage-cost-row">
          <div class="usage-tile usage-cost-tile"><span class="detail-label">COST (USD)</span><div class="usage-num usage-cost-num">{{ formatUsd(usageModalEvent.usage.usd_cost) }}</div></div>
          <div class="usage-tile usage-cost-tile"><span class="detail-label">COST (ZAR, approx.)</span><div class="usage-num usage-cost-num">{{ formatZar(usageModalEvent.usage.usd_cost) }}</div></div>
        </div>
        <div style="font-family:var(--mono);font-size:9.5px;color:var(--mut2);margin:-8px 0 14px">at ~R{{ ZAR_PER_USD.toFixed(2) }}/$ — not live FX, real Anthropic rate card</div>
        <div class="usage-grid">
          <div class="usage-tile"><span class="detail-label">INPUT TOKENS</span><div class="usage-num">{{ usageModalEvent.usage.input_tokens }}</div></div>
          <div class="usage-tile"><span class="detail-label">OUTPUT TOKENS</span><div class="usage-num">{{ usageModalEvent.usage.output_tokens }}</div></div>
          <div class="usage-tile"><span class="detail-label">CACHE READ</span><div class="usage-num">{{ usageModalEvent.usage.cache_read_input_tokens }}</div></div>
          <div class="usage-tile"><span class="detail-label">CACHE WRITE</span><div class="usage-num">{{ usageModalEvent.usage.cache_creation_input_tokens }}</div></div>
          <div class="usage-tile"><span class="detail-label">EFFORT</span><div class="usage-num">{{ usageModalEvent.usage.effort }}</div></div>
          <div class="usage-tile"><span class="detail-label">TOOL ITERATIONS</span><div class="usage-num">{{ usageModalEvent.usage.iterations }}</div></div>
        </div>
        <div style="font-family:var(--mono);font-size:10.5px;color:var(--mut2);margin:14px 0 4px">MODEL: {{ usageModalEvent.usage.model }}</div>
        <template v-if="usageModalEvent.usage.thinking_preview">
          <span class="detail-label" style="margin-top:10px">THINKING (PREVIEW — {{ usageModalEvent.usage.thinking_chars }} CHARS TOTAL)</span>
          <div class="thinking-preview">{{ usageModalEvent.usage.thinking_preview }}</div>
        </template>
        <div v-else style="color:var(--mut);font-size:12.5px;margin-top:10px">No thinking tokens were spent on this run.</div>
        <button class="usage-close-btn" @click="usageModalEvent = null">Close</button>
      </div>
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
.usage-btn{height:fit-content;padding:2px 10px;border-radius:6px;border:1px solid var(--border2);background:var(--bg2);color:var(--mut);font-family:var(--mono);font-size:10.5px;cursor:pointer}
.usage-btn:hover{color:var(--tx);border-color:var(--mut)}
.modal-overlay{position:fixed;inset:0;background:rgba(0,0,0,.5);display:flex;align-items:center;justify-content:center;z-index:100}
.modal-box{width:420px;max-width:90vw;border:1px solid var(--border2);border-radius:16px;background:var(--panel);padding:22px 24px;box-shadow:0 20px 60px rgba(0,0,0,.4)}
.usage-modal{width:480px}
.usage-cost-row{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:8px}
.usage-cost-tile{background:var(--workbg);border-color:var(--workbd)}
.usage-cost-num{font-size:19px;color:var(--work2)}
.usage-grid{display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px}
.usage-tile{border:1px solid var(--border);border-radius:9px;background:var(--bg2);padding:9px 10px}
.usage-num{font-family:var(--mono);font-size:15px;font-weight:600;margin-top:2px}
.thinking-preview{font-family:var(--mono);font-size:11.5px;color:#c3c8dc;line-height:1.5;white-space:pre-wrap;max-height:200px;overflow-y:auto;border:1px solid var(--border);border-radius:9px;background:var(--bg2);padding:10px 12px;margin-top:4px}
.usage-close-btn{margin-top:18px;width:100%;padding:9px;border-radius:9px;border:1px solid var(--border2);background:var(--bg2);color:var(--tx);font-family:var(--sans);font-size:13px;font-weight:600;cursor:pointer}
.usage-close-btn:hover{filter:brightness(1.1)}
</style>
