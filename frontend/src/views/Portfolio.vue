<script setup>
import { computed, ref } from 'vue'
import { useAppStore } from '../store'
import { tone, roleColors, phaseNames, phaseVisuals, nearPhaseGate } from '../lib/tone'

const store = useAppStore()

const expanded = ref(new Set())
function toggleExpand(id) {
  const next = new Set(expanded.value)
  next.has(id) ? next.delete(id) : next.add(id)
  expanded.value = next
}

function staffDetail(project) {
  return project.staff_ids.map((id) => {
    const a = store.agentById(id)
    const t = tone(a?.tone)
    return { mono: a?.mono || '?', name: a?.name || id, role: a?.role || '', avBg: t.avBg, avColor: t.avColor }
  })
}

function riskDetail(project) {
  return (project.risks || []).map((r) => ({
    title: r.title,
    sev: r.severity === 'high' ? 'high severity' : 'medium severity',
    bg: r.severity === 'high' ? 'var(--redbg)' : 'rgba(245,196,81,.09)',
    bd: r.severity === 'high' ? 'var(--redbd)' : 'rgba(245,196,81,.3)',
    metaColor: r.severity === 'high' ? 'var(--red)' : 'var(--amb)',
  }))
}

const gaugeColor = { work: '#3ad9c9', org: '#9a8cff', red: '#ff7a7a', grn: '#4bd99a' }

const gauges = computed(() => {
  const nearGate = store.projects.filter((p) => nearPhaseGate(p.pct)).length
  const onTrack = store.projects.filter((p) => p.blocked === 0).length
  return [
    { title: 'Portfolio completion', sub: 'all tasks, every project', big: `${store.portfolioPct}%`, pct: store.portfolioPct, tone: 'work' },
    { title: 'Near a phase gate', sub: 'projects about to advance', big: `${nearGate}`, pct: Math.min(nearGate * 30, 100), tone: 'org' },
    { title: 'Blocked', sub: 'tasks stuck right now', big: `${store.blockedTotal}`, pct: Math.min(store.blockedTotal * 12, 100), tone: 'red' },
    { title: 'On track', sub: 'projects with no blockers', big: `${onTrack}`, pct: store.projects.length ? Math.round((onTrack / store.projects.length) * 100) : 0, tone: 'grn' },
  ].map((g) => ({ ...g, gc: gaugeColor[g.tone], pctStr: `${g.pct}%` }))
})

const projects = computed(() => store.projects.map((p) => {
  const pv = phaseVisuals(p.phase)
  return {
    ...p,
    dot: p.blocked > 0 ? 'var(--red)' : pv.dot,
    phaseLabel: phaseNames[p.phase],
    tasksLabel: `${p.done}/${p.total}`,
    pctStr: `${p.pct}%`,
    staff: p.staff_ids.map((id) => {
      const a = store.agentById(id)
      const t = tone(a?.tone)
      return { mono: a?.mono || '?', avBg: t.avBg, avColor: t.avColor }
    }),
  }
}))

const weekTasks = computed(() => {
  const out = []
  store.projects.forEach((p) => {
    p.tasks.filter((t) => t.status !== 'done').slice(0, 2).forEach((t) => {
      const a = store.agentById(t.agent_id)
      const at = tone(a?.tone)
      const r = roleColors(t.role)
      out.push({
        title: t.title, role: t.role, roleBg: r.tagBg, roleColor: r.tagColor,
        mono: a?.mono || '?', avBg: at.avBg, avColor: at.avColor, project: p.name,
        status: t.status === 'doing' ? 'DOING' : 'TODO',
        statusBg: t.blocked ? 'var(--redbg)' : 'rgba(255,255,255,.06)',
        statusColor: t.blocked ? 'var(--red)' : 'var(--mut)',
      })
    })
  })
  return out
})
</script>

<template>
  <div style="max-width:1120px;margin:0 auto;display:flex;flex-direction:column;gap:24px">
    <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:16px">
      <div v-for="g in gauges" :key="g.title" style="border:1px solid var(--border);border-radius:16px;background:var(--panel);padding:20px 22px;display:flex;flex-direction:column;gap:12px">
        <div style="display:flex;align-items:flex-end;gap:8px">
          <span style="font-size:38px;font-weight:600;letter-spacing:-.03em;line-height:.9" :style="{ color: g.gc }">{{ g.big }}</span>
        </div>
        <div style="height:6px;border-radius:5px;background:rgba(255,255,255,.07);overflow:hidden">
          <div style="height:100%;border-radius:5px" :style="{ width: g.pctStr, background: g.gc }"></div>
        </div>
        <div>
          <div style="font-size:14.5px;font-weight:600">{{ g.title }}</div>
          <div style="font-family:var(--mono);font-size:11px;color:var(--mut);margin-top:4px;line-height:1.4">{{ g.sub }}</div>
        </div>
      </div>
    </div>

    <section>
      <div style="display:flex;align-items:baseline;gap:12px;margin-bottom:4px">
        <h2 style="margin:0;font-size:18px;font-weight:600">Projects</h2>
        <span style="font-family:var(--mono);font-size:12px;color:var(--mut)">progress per project · phase shown right</span>
      </div>
      <div style="display:flex;flex-direction:column;gap:10px;margin-top:14px">
        <div v-for="p in projects" :key="p.id" class="project-row" @click="store.openProject(p.id)">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;margin-bottom:11px">
            <div style="display:flex;align-items:center;gap:11px;min-width:0">
              <span style="width:9px;height:9px;border-radius:3px;flex-shrink:0" :style="{ background: p.dot }"></span>
              <span style="font-size:15.5px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ p.name }}</span>
              <span v-if="p.blocked" style="font-family:var(--mono);font-size:10px;padding:2px 7px;border-radius:6px;background:var(--redbg);color:var(--red);flex-shrink:0">{{ p.blocked }} blocked</span>
            </div>
            <span style="font-family:var(--mono);font-size:11.5px;color:var(--mut);flex-shrink:0">{{ p.phaseLabel }} · {{ p.tasksLabel }}</span>
          </div>
          <div style="display:flex;align-items:center;gap:14px">
            <div style="flex:1;height:7px;border-radius:5px;background:rgba(255,255,255,.06);overflow:hidden">
              <div style="height:100%;border-radius:5px;background:linear-gradient(90deg,var(--work),var(--org))" :style="{ width: p.pctStr }"></div>
            </div>
            <span style="font-family:var(--mono);font-size:12px;color:var(--tx);width:38px;text-align:right">{{ p.pct }}%</span>
            <div style="display:flex;margin-left:4px">
              <div v-for="(s, i) in p.staff" :key="i" style="width:24px;height:24px;border-radius:7px;margin-left:-6px;border:2px solid var(--panel);display:flex;align-items:center;justify-content:center;font-family:var(--mono);font-size:8.5px;font-weight:600" :style="{ background: s.avBg, color: s.avColor }">{{ s.mono }}</div>
            </div>
            <span class="expand-toggle" @click.stop="toggleExpand(p.id)">{{ expanded.has(p.id) ? 'hide' : 'charter & overview' }} {{ expanded.has(p.id) ? '▴' : '▾' }}</span>
          </div>

          <div v-if="expanded.has(p.id)" class="charter-block" @click.stop>
            <div class="detail-label">CHARTER · OBJECTIVE</div>
            <p style="margin:4px 0 14px;font-size:13px;line-height:1.55;color:#c3c8dc">{{ p.charter_objective || 'No charter objective recorded yet.' }}</p>

            <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px">
              <div>
                <div class="detail-label">OVERVIEW · STAFFED AGENTS</div>
                <div style="display:flex;flex-direction:column;gap:8px;margin-top:6px">
                  <div v-for="s in staffDetail(p)" :key="s.mono" style="display:flex;align-items:center;gap:10px;padding:8px 10px;border-radius:9px;background:var(--bg2);border:1px solid var(--border)">
                    <div style="width:26px;height:26px;border-radius:7px;flex-shrink:0;display:flex;align-items:center;justify-content:center;font-family:var(--mono);font-size:9px;font-weight:600" :style="{ background: s.avBg, color: s.avColor }">{{ s.mono }}</div>
                    <div style="min-width:0"><div style="font-size:12.5px;font-weight:600">{{ s.name }}</div><div style="font-family:var(--mono);font-size:10px;color:var(--mut)">{{ s.role }}</div></div>
                  </div>
                  <div v-if="p.staff_ids.length === 0" style="font-size:12px;color:var(--mut2);padding:6px 0">No agents staffed on this project yet.</div>
                </div>
              </div>
              <div>
                <div class="detail-label">OVERVIEW · OPEN RISKS</div>
                <div style="display:flex;flex-direction:column;gap:8px;margin-top:6px">
                  <div v-for="(r, i) in riskDetail(p)" :key="i" style="padding:8px 10px;border-radius:9px" :style="{ background: r.bg, border: `1px solid ${r.bd}` }">
                    <div style="font-size:12.5px;font-weight:500">{{ r.title }}</div>
                    <div style="font-family:var(--mono);font-size:10px" :style="{ color: r.metaColor }">{{ r.sev }}</div>
                  </div>
                  <div v-if="!p.risks || p.risks.length === 0" style="font-size:12px;color:var(--mut2);padding:6px 0">No open risks flagged.</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <section>
      <div style="display:flex;align-items:baseline;gap:12px;margin-bottom:14px">
        <h2 style="margin:0;font-size:18px;font-weight:600">This week</h2>
        <span style="font-family:var(--mono);font-size:12px;color:var(--mut)">tasks due across every project</span>
      </div>
      <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px">
        <div v-for="(t, i) in weekTasks" :key="i" style="border:1px solid var(--border);border-radius:12px;background:var(--panel);padding:14px 15px;display:flex;flex-direction:column;gap:9px;animation:fadeUp .3s ease both">
          <div style="display:flex;align-items:center;gap:8px">
            <span style="font-family:var(--mono);font-size:9.5px;font-weight:600;padding:2px 7px;border-radius:5px" :style="{ background: t.roleBg, color: t.roleColor }">{{ t.role }}</span>
            <div style="width:18px;height:18px;border-radius:5px;display:flex;align-items:center;justify-content:center;font-family:var(--mono);font-size:8px;font-weight:600" :style="{ background: t.avBg, color: t.avColor }">{{ t.mono }}</div>
            <span style="margin-left:auto;font-family:var(--mono);font-size:9.5px;padding:1px 7px;border-radius:5px" :style="{ background: t.statusBg, color: t.statusColor }">{{ t.status }}</span>
          </div>
          <div style="font-size:13.5px;font-weight:500;line-height:1.35">{{ t.title }}</div>
          <div style="font-family:var(--mono);font-size:10.5px;color:var(--mut2)">{{ t.project }}</div>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.project-row{border:1px solid var(--border);border-radius:14px;background:var(--panel);padding:16px 20px;cursor:pointer;animation:fadeUp .3s ease both}
.project-row:hover{border-color:var(--border2);background:var(--panel2)}
.expand-toggle{font-family:var(--mono);font-size:10.5px;color:var(--mut);cursor:pointer;flex-shrink:0;white-space:nowrap}
.expand-toggle:hover{color:var(--tx)}
.charter-block{margin-top:14px;padding-top:14px;border-top:1px solid var(--border);cursor:default}
.detail-label{font-family:var(--mono);font-size:9.5px;letter-spacing:.08em;color:var(--mut2)}
</style>
