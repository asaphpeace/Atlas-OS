<script setup>
import { computed } from 'vue'
import { useAppStore } from '../store'

const store = useAppStore()

const navTop = computed(() => [
  { key: 'command', label: 'Command Center' },
  { key: 'portfolio', label: 'Portfolio' },
  { key: 'office', label: 'Project Office' },
  { key: 'approvals', label: 'Approvals', badge: store.approvals.length },
].map((n) => ({
  ...n,
  bg: store.screen === n.key ? 'var(--panel2)' : 'transparent',
  color: store.screen === n.key ? 'var(--tx)' : 'var(--mut)',
  bar: store.screen === n.key ? (n.key === 'office' ? 'var(--work)' : 'var(--org)') : 'transparent',
  badgeBg: 'var(--redbg)', badgeColor: 'var(--red)',
})))

const navOrg = computed(() => [
  { key: 'org', label: 'Org & Agents' },
  { key: 'supervise', label: 'Supervise' },
  { key: 'market', label: 'Marketplace', badge: store.market.filter((m) => !m.installed).length },
  { key: 'audit', label: 'Audit log' },
].map((n) => ({
  ...n,
  bg: store.screen === n.key ? 'var(--panel2)' : 'transparent',
  color: store.screen === n.key ? 'var(--tx)' : 'var(--mut)',
  bar: store.screen === n.key ? 'var(--org)' : 'transparent',
  badgeBg: 'var(--orgbg)', badgeColor: 'var(--org2)',
})))

const sideProjects = computed(() => store.projects.map((p) => ({
  id: p.id, name: p.name, pct: p.pct, dot: p.blocked > 0 ? 'var(--red)' : 'var(--work)',
})))
</script>

<template>
  <aside style="width:272px;flex-shrink:0;height:100%;display:flex;flex-direction:column;border-right:1px solid var(--border);background:linear-gradient(180deg, rgba(35,40,56,.55), rgba(22,26,39,.5));backdrop-filter:blur(8px)">
    <div style="display:flex;align-items:center;gap:12px;padding:20px 20px 16px">
      <div style="width:38px;height:38px;border-radius:11px;background:linear-gradient(150deg,var(--org),var(--work));display:flex;align-items:center;justify-content:center;font-weight:700;font-size:17px;color:#0d0f16;box-shadow:0 6px 20px rgba(154,140,255,.4)">◈</div>
      <div style="line-height:1.2">
        <div style="font-weight:600;font-size:15px;letter-spacing:-.01em">Atlas OS</div>
        <div style="font-family:var(--mono);font-size:10.5px;color:var(--mut2)">Foundation Craft · agent-run</div>
      </div>
    </div>

    <div class="border-hover" @click="store.openLogos('cos')" style="margin:0 14px 8px;padding:12px;border:1px solid var(--orgbd);border-radius:13px;background:linear-gradient(150deg, rgba(154,140,255,.18), rgba(58,217,201,.05));cursor:pointer">
      <div style="display:flex;align-items:center;gap:10px">
        <div style="width:31px;height:31px;border-radius:9px;background:#12141d;border:1px solid var(--orgbd);display:flex;align-items:center;justify-content:center;font-family:var(--mono);font-size:12px;font-weight:600;color:var(--org2);animation:ring 2.6s ease-out infinite">LO</div>
        <div style="line-height:1.25;flex:1">
          <div style="font-size:13px;font-weight:600">Logos</div>
          <div style="font-family:var(--mono);font-size:10px;color:var(--work);display:flex;align-items:center;gap:5px"><span style="width:6px;height:6px;border-radius:50%;background:var(--work);animation:pulse 2s infinite"></span>online · chief of staff</div>
        </div>
      </div>
    </div>

    <div style="flex:1;overflow-y:auto;padding:10px 14px 8px">
      <div style="font-family:var(--mono);font-size:9.5px;letter-spacing:.16em;color:var(--mut2);padding:8px 8px 6px">MISSION CONTROL</div>
      <div v-for="item in navTop" :key="item.key" class="nav-row" @click="store.go(item.key)"
           :style="{ color: item.color, background: item.bg }">
        <span class="nav-bar" :style="{ background: item.bar }"></span>
        <span style="font-weight:500">{{ item.label }}</span>
        <span v-if="item.badge" class="nav-badge" :style="{ background: item.badgeBg, color: item.badgeColor }">{{ item.badge }}</span>
      </div>

      <div style="font-family:var(--mono);font-size:9.5px;letter-spacing:.16em;color:var(--mut2);padding:16px 8px 6px">ORGANIZATION</div>
      <div v-for="item in navOrg" :key="item.key" class="nav-row" @click="store.go(item.key)"
           :style="{ color: item.color, background: item.bg }">
        <span class="nav-bar" :style="{ background: item.bar }"></span>
        <span style="font-weight:500">{{ item.label }}</span>
        <span v-if="item.badge" class="nav-badge" :style="{ background: item.badgeBg, color: item.badgeColor }">{{ item.badge }}</span>
      </div>

      <div style="font-family:var(--mono);font-size:9.5px;letter-spacing:.16em;color:var(--mut2);padding:16px 8px 6px">ACTIVE PROJECTS</div>
      <div v-for="p in sideProjects" :key="p.id" class="proj-row" @click="store.openProject(p.id)">
        <span style="width:7px;height:7px;border-radius:2px;flex-shrink:0" :style="{ background: p.dot }"></span>
        <span style="font-size:13px;color:var(--mut);flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ p.name }}</span>
        <span style="font-family:var(--mono);font-size:10px;color:var(--mut2)">{{ p.pct }}%</span>
      </div>
    </div>

    <div style="padding:12px 18px;border-top:1px solid var(--border);display:flex;align-items:center;gap:10px">
      <div style="width:30px;height:30px;border-radius:50%;background:linear-gradient(135deg,#3d4460,#262b3d);display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:600">A</div>
      <div style="line-height:1.2;flex:1">
        <div style="font-size:12.5px;font-weight:500">Asaph</div>
        <div style="font-family:var(--mono);font-size:10px;color:var(--mut2)">founder · owner</div>
      </div>
    </div>
  </aside>
</template>

<style scoped>
.nav-row{position:relative;display:flex;align-items:center;justify-content:space-between;padding:9px 11px;margin-bottom:2px;border-radius:9px;cursor:pointer;font-size:13.5px}
.nav-row:hover{background:var(--panel2)}
.nav-bar{position:absolute;left:0;top:8px;bottom:8px;width:2.5px;border-radius:3px}
.nav-badge{font-family:var(--mono);font-size:10.5px;min-width:19px;height:19px;padding:0 6px;border-radius:20px;display:inline-flex;align-items:center;justify-content:center;font-weight:600}
.proj-row{display:flex;align-items:center;gap:10px;padding:7px 10px;border-radius:9px;cursor:pointer}
.proj-row:hover{background:var(--panel2)}
</style>
