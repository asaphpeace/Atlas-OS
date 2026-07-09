<script setup>
import { computed } from 'vue'
import { useAppStore } from '../store'
import { phaseNames, phaseVisuals, tone, nearPhaseGate } from '../lib/tone'

const store = useAppStore()

const atGate = computed(() => store.projects.filter((p) => nearPhaseGate(p.pct)).length)

const projects = computed(() => store.projects.map((p) => {
  const pv = phaseVisuals(p.phase)
  return {
    ...p,
    dot: p.blocked > 0 ? 'var(--red)' : pv.dot,
    phaseLabel: phaseNames[p.phase],
    phaseBg: pv.bg,
    phaseColor: pv.color,
    tasksLabel: `${p.done}/${p.total}`,
    staff: p.staff_ids.map((id) => {
      const a = store.agentById(id)
      const t = tone(a?.tone)
      return { mono: a?.mono || '?', avBg: t.avBg, avColor: t.avColor }
    }),
  }
}))

async function askAtlas(project) {
  await store.openLogos('pm')
  await store.ask(`Give me a status on ${project.name}`)
}
</script>

<template>
  <div style="max-width:1120px;margin:0 auto;display:flex;flex-direction:column;gap:22px">
    <div style="position:relative;overflow:hidden;border:1px solid var(--workbd);border-radius:18px;background:linear-gradient(150deg, rgba(58,217,201,.13), var(--panel) 55%);padding:22px 24px;display:flex;align-items:center;gap:20px;flex-wrap:wrap">
      <div style="position:absolute;top:-70px;right:-30px;width:280px;height:200px;background:radial-gradient(circle, rgba(58,217,201,.2), transparent 70%);pointer-events:none"></div>
      <div style="width:54px;height:54px;border-radius:15px;flex-shrink:0;background:#12141d;border:1px solid var(--workbd);display:flex;align-items:center;justify-content:center;font-family:var(--mono);font-size:15px;font-weight:600;color:var(--work2);animation:ringw 2.6s ease-out infinite">AT</div>
      <div style="flex:1;min-width:240px;line-height:1.4">
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
          <span style="font-size:18px;font-weight:600">Atlas</span>
          <span style="font-family:var(--mono);font-size:10.5px;padding:2px 8px;border-radius:6px;background:var(--workbg);color:var(--work2)">PROGRAM MANAGER</span>
        </div>
        <p style="margin:6px 0 0;font-size:13.5px;color:var(--mut);max-width:74ch">One PM brain across the whole portfolio — keeps a live summary of every project and opens a focused thread per project. Staffs department agents onto tasks, moves phases forward, escalates only what needs you.</p>
      </div>
      <div style="display:flex;gap:22px;flex-shrink:0">
        <div style="text-align:center"><div style="font-size:26px;font-weight:600">{{ store.projects.length }}</div><div style="font-family:var(--mono);font-size:10.5px;color:var(--mut)">projects</div></div>
        <div style="text-align:center"><div style="font-size:26px;font-weight:600;color:var(--amb)">{{ store.blockedTotal }}</div><div style="font-family:var(--mono);font-size:10.5px;color:var(--mut)">blockers</div></div>
        <div style="text-align:center"><div style="font-size:26px;font-weight:600;color:var(--work2)">{{ atGate }}</div><div style="font-family:var(--mono);font-size:10.5px;color:var(--mut)">at a gate</div></div>
      </div>
    </div>

    <div style="font-family:var(--mono);font-size:10.5px;letter-spacing:.14em;color:var(--mut2)">PROJECT THREADS · MANAGED BY ATLAS</div>
    <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:16px">
      <div v-for="p in projects" :key="p.id" style="border:1px solid var(--border);border-radius:16px;background:var(--panel);padding:20px;display:flex;flex-direction:column;gap:14px;animation:fadeUp .3s ease both">
        <div style="display:flex;align-items:center;gap:11px">
          <span style="width:9px;height:9px;border-radius:3px" :style="{ background: p.dot }"></span>
          <span style="font-size:15px;font-weight:600;flex:1">{{ p.name }}</span>
          <span style="font-family:var(--mono);font-size:10px;padding:2px 8px;border-radius:6px" :style="{ background: p.phaseBg, color: p.phaseColor }">{{ p.phaseLabel }}</span>
        </div>
        <div style="display:flex;gap:10px;padding:12px;border-radius:11px;background:var(--bg2);border:1px solid var(--border)">
          <div style="width:22px;height:22px;border-radius:6px;flex-shrink:0;background:#12141d;border:1px solid var(--workbd);display:flex;align-items:center;justify-content:center;font-family:var(--mono);font-size:8px;font-weight:600;color:var(--work2)">AT</div>
          <div style="font-size:12.5px;color:#c3c8dc;line-height:1.5">{{ p.pm_note }}</div>
        </div>
        <div style="display:flex;align-items:center;justify-content:space-between">
          <div style="display:flex;align-items:center;gap:9px">
            <span style="font-family:var(--mono);font-size:10.5px;color:var(--mut)">staffed</span>
            <div style="display:flex">
              <div v-for="(s, i) in p.staff" :key="i" style="width:24px;height:24px;border-radius:7px;margin-left:-6px;border:2px solid var(--panel);display:flex;align-items:center;justify-content:center;font-family:var(--mono);font-size:8.5px;font-weight:600" :style="{ background: s.avBg, color: s.avColor }">{{ s.mono }}</div>
            </div>
          </div>
          <span style="font-family:var(--mono);font-size:11px;color:var(--mut)">{{ p.pct }}% · {{ p.tasksLabel }}</span>
        </div>
        <div style="display:flex;gap:8px;border-top:1px solid var(--border);padding-top:13px">
          <button class="btn-open" @click="store.openProject(p.id)">Open project</button>
          <button class="btn-ask" @click="askAtlas(p)">Ask Atlas</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.btn-open{flex:1;padding:9px;border-radius:9px;border:1px solid var(--border2);background:var(--panel2);color:var(--tx);font-family:var(--sans);font-size:12.5px;font-weight:600;cursor:pointer}
.btn-open:hover{border-color:var(--work)}
.btn-ask{flex:1;padding:9px;border-radius:9px;border:1px solid var(--workbd);background:var(--workbg);color:var(--work2);font-family:var(--sans);font-size:12.5px;font-weight:600;cursor:pointer}
.btn-ask:hover{filter:brightness(1.1)}
</style>
