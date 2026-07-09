<script setup>
import { computed } from 'vue'
import { useAppStore } from '../store'
import { phaseNames } from '../lib/tone'

const store = useAppStore()

function greeting() {
  const h = new Date().getHours()
  const word = h < 12 ? 'GOOD MORNING' : h < 18 ? 'GOOD AFTERNOON' : 'GOOD EVENING'
  const date = new Date().toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: '2-digit' }).toUpperCase().replace(',', '')
  return `${word} · ${date}`
}

const titles = computed(() => ({
  command: [greeting(), 'Command Center', `${store.approvals.length} need you · portfolio status below`, 'cos'],
  portfolio: ['PORTFOLIO', 'All projects', `${store.portfolioPct}% avg completion · ${store.blockedTotal} blocked · ${store.projects.length} live`, 'work'],
  office: ['PROJECT OFFICE', 'Project Office', 'one Program Manager across every project', 'work'],
  org: ['ORGANIZATION', 'Your org', `${store.agents.filter((a) => !a.is_orchestrator).length} agent(s) active · Logos orchestrating all of them`, 'org'],
  supervise: ['ORGANIZATION', 'Supervise', `${store.tasks.length} task${store.tasks.length === 1 ? '' : 's'} assigned across the org`, 'org'],
  market: ['ORGANIZATION', 'Plugin marketplace', 'install a plugin, get an agent Logos can run', 'org'],
  approvals: ['NEEDS YOU', 'Approvals', 'gated actions — your sign-off required', 'red'],
  audit: ['ORGANIZATION', 'Audit log', 'every autonomous action, in order', 'org'],
}))

const header = computed(() => {
  const pr = store.currentProject
  if (store.screen === 'project' && pr) {
    return {
      eyebrow: `${phaseNames[pr.phase].toUpperCase()} · ${pr.pct}%`,
      title: pr.name,
      sub: `managed by Atlas · ${pr.staff_ids.length} agents staffed`,
      key: 'work',
    }
  }
  const tt = titles.value[store.screen] || titles.value.command
  return { eyebrow: tt[0], title: tt[1], sub: tt[2], key: tt[3] }
})

const eyebrowColor = computed(() => {
  const key = header.value.key
  return key === 'work' ? 'var(--work2)' : key === 'org' ? 'var(--org2)' : key === 'red' ? 'var(--red)' : 'var(--mut)'
})
</script>

<template>
  <header style="flex-shrink:0;display:flex;align-items:flex-start;justify-content:space-between;gap:20px;padding:22px 32px 18px;border-bottom:1px solid var(--border)">
    <div style="min-width:0">
      <div style="font-family:var(--mono);font-size:11px;letter-spacing:.14em;margin-bottom:7px" :style="{ color: eyebrowColor }">{{ header.eyebrow }}</div>
      <h1 style="margin:0;font-size:23px;font-weight:600;letter-spacing:-.02em">{{ header.title }}</h1>
      <div style="font-family:var(--mono);font-size:12px;color:var(--mut);margin-top:6px">{{ header.sub }}</div>
    </div>
    <div style="display:flex;align-items:center;gap:10px;flex-shrink:0">
      <div style="display:flex;align-items:center;gap:8px;height:38px;padding:0 12px;border:1px solid var(--border);border-radius:10px;background:var(--panel);color:var(--mut2);min-width:200px">
        <span style="font-size:13px">Search…</span>
        <span style="margin-left:auto;font-family:var(--mono);font-size:11px;border:1px solid var(--border);border-radius:5px;padding:1px 5px">⌘K</span>
      </div>
      <button class="ask-logos-btn" @click="store.openLogos('cos')">
        <span style="width:7px;height:7px;border-radius:50%;background:#0d0f16;animation:pulse 2s infinite"></span>Ask Logos
      </button>
    </div>
  </header>
</template>

<style scoped>
.ask-logos-btn{height:38px;padding:0 16px;border:1px solid var(--orgbd);border-radius:10px;background:linear-gradient(150deg,var(--org),#6f5ff0);color:#0d0f16;font-family:var(--sans);font-size:13px;font-weight:600;cursor:pointer;display:flex;align-items:center;gap:8px;box-shadow:0 4px 16px rgba(154,140,255,.34)}
.ask-logos-btn:hover{filter:brightness(1.07)}
</style>
