<script setup>
import { computed } from 'vue'
import { useAppStore } from '../store'
import { decorateAgent } from '../lib/tone'

const store = useAppStore()

const agents = computed(() => store.agents.filter((a) => !a.is_orchestrator).map((a) => {
  const d = decorateAgent(a)
  return { ...d, loadStr: `${a.paused ? 0 : a.load_pct}%` }
}))
</script>

<template>
  <div style="max-width:1120px;margin:0 auto">
    <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:16px">
      <div v-for="ag in agents" :key="ag.id" class="agent-card" @click="store.openAgent(ag.id)">
        <div style="display:flex;align-items:center;gap:12px">
          <div style="width:40px;height:40px;border-radius:11px;flex-shrink:0;display:flex;align-items:center;justify-content:center;font-family:var(--mono);font-size:12px;font-weight:600" :style="{ background: ag.avBg, color: ag.avColor }">{{ ag.mono }}</div>
          <div style="flex:1;line-height:1.3">
            <div style="font-size:15px;font-weight:600">{{ ag.name }}</div>
            <div style="font-family:var(--mono);font-size:11px;color:var(--mut)">{{ ag.role }}</div>
          </div>
          <span style="font-family:var(--mono);font-size:10.5px;display:flex;align-items:center;gap:6px" :style="{ color: ag.statusColor }"><span style="width:7px;height:7px;border-radius:50%" :style="{ background: ag.dot }"></span>{{ ag.status }}</span>
        </div>
        <div style="display:flex;flex-direction:column;gap:8px;padding:11px 12px;border-radius:10px;background:var(--bg2);border:1px solid var(--border)">
          <div style="display:flex;align-items:center;gap:8px">
            <span style="width:6px;height:6px;border-radius:50%;flex-shrink:0;animation:pulse 2s infinite" :style="{ background: ag.dot }"></span>
            <span style="font-family:var(--mono);font-size:10px;letter-spacing:.1em;color:var(--mut2)">NOW</span>
            <span style="font-size:12.5px;color:#c3c8dc;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ ag.current_task }}</span>
          </div>
          <div style="height:4px;border-radius:3px;background:rgba(255,255,255,.06);overflow:hidden"><div style="height:100%;border-radius:3px" :style="{ width: ag.loadStr, background: ag.dot }"></div></div>
        </div>
        <div style="display:flex;align-items:center;gap:8px">
          <span style="width:16px;height:16px;border-radius:5px;background:var(--orgbg);color:var(--org2);display:flex;align-items:center;justify-content:center;font-family:var(--mono);font-size:8px;font-weight:600">▲</span>
          <span style="font-family:var(--mono);font-size:11.5px;color:var(--mut)">{{ ag.plugin }}</span>
        </div>
        <div style="display:flex;align-items:center;justify-content:space-between;border-top:1px solid var(--border);padding-top:12px">
          <span style="font-family:var(--mono);font-size:11.5px;color:var(--mut)">{{ ag.tasks_today }} today · {{ ag.success_rate }}</span>
          <span style="font-family:var(--sans);font-size:12.5px;font-weight:600;color:var(--org2)">Manage →</span>
        </div>
      </div>
      <div class="hire-card" @click="store.go('market')">
        <div style="width:40px;height:40px;border-radius:11px;border:1px solid var(--border2);display:flex;align-items:center;justify-content:center;font-size:22px;font-weight:300">+</div>
        <div style="font-size:14px;font-weight:600">Hire an agent</div>
        <div style="font-family:var(--mono);font-size:11.5px">install a role from the marketplace</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.agent-card{border:1px solid var(--border);border-radius:16px;background:var(--panel);padding:20px;display:flex;flex-direction:column;gap:13px;cursor:pointer;animation:fadeUp .3s ease both}
.agent-card:hover{border-color:var(--border2)}
.hire-card{border:1px dashed var(--border2);border-radius:16px;padding:20px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;cursor:pointer;min-height:180px;color:var(--mut)}
.hire-card:hover{border-color:var(--org);color:var(--tx)}
</style>
