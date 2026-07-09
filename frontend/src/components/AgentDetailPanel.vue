<script setup>
import { computed } from 'vue'
import { useAppStore } from '../store'
import { decorateAgent } from '../lib/tone'
import { hhmm } from '../lib/format'
import FeedbackForm from './FeedbackForm.vue'

const store = useAppStore()

const agent = computed(() => (store.agentDetail ? decorateAgent(store.agentDetail) : null))
const metrics = computed(() => (agent.value ? [
  { label: 'tasks today', value: `${agent.value.tasks_today}` },
  { label: 'success rate', value: agent.value.success_rate },
  { label: 'this week', value: `${agent.value.week_actions}` },
] : []))
const pauseLabel = computed(() => (agent.value?.paused ? 'Resume agent' : 'Pause agent'))

async function directViaLogos() {
  const name = agent.value.name
  store.closeAgent()
  await store.openLogos('cos')
  await store.ask(`Direct ${name} on my behalf`)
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
          <div style="display:flex;align-items:center;justify-content:space-between;padding:12px 14px;border-radius:11px;border:1px solid var(--border);background:var(--bg2)"><span style="font-family:var(--mono);font-size:12px;color:var(--mut)">autonomy level</span><span style="font-family:var(--mono);font-size:11.5px;padding:3px 10px;border-radius:20px;background:var(--orgbg);color:var(--org2);font-weight:600">{{ agent.autonomy }}</span></div>
          <div style="display:flex;align-items:center;justify-content:space-between;padding:12px 14px;border-radius:11px;border:1px solid var(--border);background:var(--bg2)"><span style="font-family:var(--mono);font-size:12px;color:var(--mut)">powered by</span><span style="font-family:var(--mono);font-size:11.5px;color:var(--tx);font-weight:500">▲ {{ agent.plugin }}</span></div>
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
.view-audit-link{font-family:var(--mono);font-size:10.5px;color:var(--mut);cursor:pointer}
.view-audit-link:hover{color:var(--tx)}
.btn-pause{flex:1;height:42px;border-radius:11px;border:1px solid var(--border2);background:var(--panel2);color:var(--tx);font-family:var(--sans);font-size:13px;font-weight:600;cursor:pointer}
.btn-pause:hover{border-color:var(--amb);color:var(--amb)}
.btn-direct{flex:1;height:42px;border-radius:11px;border:1px solid var(--orgbd);background:linear-gradient(150deg,var(--org),#6f5ff0);color:#0d0f16;font-family:var(--sans);font-size:13px;font-weight:600;cursor:pointer}
.btn-direct:hover{filter:brightness(1.08)}
</style>
