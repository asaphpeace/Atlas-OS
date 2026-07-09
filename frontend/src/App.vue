<script setup>
import { onMounted } from 'vue'
import { useAppStore } from './store'
import Sidebar from './components/Sidebar.vue'
import Header from './components/Header.vue'
import LogosPanel from './components/LogosPanel.vue'
import AgentDetailPanel from './components/AgentDetailPanel.vue'
import CommandCenter from './views/CommandCenter.vue'
import Portfolio from './views/Portfolio.vue'
import ProjectOffice from './views/ProjectOffice.vue'
import ProjectDetail from './views/ProjectDetail.vue'
import OrgAgents from './views/OrgAgents.vue'
import Supervise from './views/Supervise.vue'
import Marketplace from './views/Marketplace.vue'
import Approvals from './views/Approvals.vue'
import AuditLog from './views/AuditLog.vue'

const store = useAppStore()
onMounted(() => store.fetchAll())
</script>

<template>
  <div style="display:flex;height:100vh;overflow:hidden;background:radial-gradient(1200px 700px at 8% -10%, rgba(154,140,255,.12), transparent 55%), radial-gradient(1000px 600px at 100% 0%, rgba(58,217,201,.08), transparent 55%), var(--bg)">
    <Sidebar />
    <main style="flex:1;height:100%;display:flex;flex-direction:column;overflow:hidden;min-width:0">
      <Header />
      <div style="flex:1;overflow-y:auto;padding:26px 32px 64px">
        <template v-if="store.loaded">
          <CommandCenter v-if="store.screen === 'command'" />
          <Portfolio v-else-if="store.screen === 'portfolio'" />
          <ProjectOffice v-else-if="store.screen === 'office'" />
          <ProjectDetail v-else-if="store.screen === 'project'" />
          <OrgAgents v-else-if="store.screen === 'org'" />
          <Supervise v-else-if="store.screen === 'supervise'" />
          <Marketplace v-else-if="store.screen === 'market'" />
          <Approvals v-else-if="store.screen === 'approvals'" />
          <AuditLog v-else-if="store.screen === 'audit'" />
        </template>
      </div>
    </main>

    <LogosPanel v-if="store.logosOpen" />
    <AgentDetailPanel v-if="store.selectedAgent" />
  </div>
</template>
