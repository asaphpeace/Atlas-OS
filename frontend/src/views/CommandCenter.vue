<script setup>
import { computed } from 'vue'
import { useAppStore } from '../store'
import ApprovalCard from '../components/ApprovalCard.vue'

const store = useAppStore()
const approvalsTop = computed(() => store.approvals.slice(0, 3))
const deptAgents = computed(() => store.agents.filter((a) => !a.is_orchestrator))
const deptAgentCount = computed(() => deptAgents.value.length)
const deptAgentNames = computed(() => deptAgents.value.map((a) => a.name).join(', '))
</script>

<template>
  <div style="max-width:1120px;margin:0 auto;display:flex;flex-direction:column;gap:22px">
    <section style="position:relative;overflow:hidden;border:1px solid var(--border);border-radius:18px;background:linear-gradient(155deg, rgba(154,140,255,.12), var(--panel) 42%);padding:24px 26px">
      <div style="position:absolute;top:-60px;right:-40px;width:300px;height:210px;background:radial-gradient(circle, rgba(58,217,201,.16), transparent 70%);pointer-events:none"></div>
      <div style="display:flex;align-items:center;gap:12px;margin-bottom:16px">
        <div style="width:34px;height:34px;border-radius:10px;background:#12141d;border:1px solid var(--orgbd);display:flex;align-items:center;justify-content:center;font-family:var(--mono);font-weight:600;color:var(--org2)">LO</div>
        <div style="font-weight:600;font-size:16px">Morning briefing</div>
        <span style="font-family:var(--mono);font-size:10.5px;padding:2px 8px;border-radius:6px;background:var(--orgbg);color:var(--org2)">CHIEF OF STAFF</span>
        <button class="discuss-btn" @click="store.openLogos('cos')" style="margin-left:auto">discuss →</button>
      </div>
      <p style="margin:0;font-size:16.5px;line-height:1.62;color:#cfd3e4;max-width:82ch">
        <b style="color:var(--tx)">{{ deptAgentCount }} agent{{ deptAgentCount === 1 ? '' : 's' }}</b> active<template v-if="deptAgentCount"> — {{ deptAgentNames }}</template>.
        Everything else in the org chart is sitting in the Marketplace, not yet installed.
        <span v-if="store.waiting > 0"><b style="color:var(--tx)">{{ store.waiting }} gated action{{ store.waiting === 1 ? '' : 's' }}</b> need your sign-off.</span>
        <span v-else>No gated actions queued — nothing to approve because nothing risky has run yet.</span>
      </p>
    </section>

    <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">
      <div style="border:1px solid var(--orgbd);border-radius:16px;background:linear-gradient(160deg,rgba(154,140,255,.08),var(--panel));padding:20px 22px">
        <div style="display:flex;align-items:center;gap:9px;margin-bottom:16px"><span style="width:9px;height:9px;border-radius:3px;background:var(--org)"></span><span style="font-family:var(--mono);font-size:11px;letter-spacing:.1em;color:var(--org2)">ORG HEALTH</span></div>
        <div style="display:flex;gap:22px">
          <div><div style="font-size:30px;font-weight:600">{{ deptAgentCount }}</div><div style="font-family:var(--mono);font-size:11px;color:var(--mut);margin-top:4px">agents active</div></div>
          <div><div style="font-size:30px;font-weight:600">{{ store.audit.length }}</div><div style="font-family:var(--mono);font-size:11px;color:var(--mut);margin-top:4px">actions logged</div></div>
          <div><div style="font-size:30px;font-weight:600;color:var(--red)">{{ store.waiting }}</div><div style="font-family:var(--mono);font-size:11px;color:var(--red);opacity:.85;margin-top:4px">need your call</div></div>
        </div>
      </div>
      <div class="border-hover" @click="store.go('portfolio')" style="border:1px solid var(--workbd);border-radius:16px;background:linear-gradient(160deg,rgba(58,217,201,.08),var(--panel));padding:20px 22px;cursor:pointer">
        <div style="display:flex;align-items:center;gap:9px;margin-bottom:16px"><span style="width:9px;height:9px;border-radius:3px;background:var(--work)"></span><span style="font-family:var(--mono);font-size:11px;letter-spacing:.1em;color:var(--work2)">PORTFOLIO</span></div>
        <div style="display:flex;gap:22px">
          <div><div style="font-size:30px;font-weight:600">{{ store.portfolioPct }}%</div><div style="font-family:var(--mono);font-size:11px;color:var(--mut);margin-top:4px">avg completion</div></div>
          <div><div style="font-size:30px;font-weight:600">{{ store.projects.length }}</div><div style="font-family:var(--mono);font-size:11px;color:var(--mut);margin-top:4px">live projects</div></div>
          <div><div style="font-size:30px;font-weight:600;color:var(--amb)">{{ store.blockedTotal }}</div><div style="font-family:var(--mono);font-size:11px;color:var(--amb);opacity:.85;margin-top:4px">blocked tasks</div></div>
        </div>
      </div>
    </div>

    <section>
      <div style="display:flex;align-items:center;gap:12px;margin-bottom:14px">
        <h2 style="margin:0;font-size:17px;font-weight:600">Needs you</h2>
        <span style="font-family:var(--mono);font-size:11px;padding:2px 9px;border-radius:20px;background:var(--redbg);color:var(--red);border:1px solid var(--redbd)">{{ store.waiting }} pending</span>
        <span class="view-all" @click="store.go('approvals')" style="margin-left:auto">view all →</span>
      </div>
      <div style="display:flex;flex-direction:column;gap:12px">
        <ApprovalCard v-for="ap in approvalsTop" :key="ap.id" :approval="ap" />
        <div v-if="store.approvals.length === 0" style="border:1px dashed var(--border2);border-radius:14px;padding:32px;text-align:center;color:var(--mut);font-size:14px">✓ Inbox zero. The org is fully autonomous right now.</div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.discuss-btn{font-family:var(--mono);font-size:12px;color:var(--mut);background:none;border:1px solid var(--border);padding:6px 12px;border-radius:8px;cursor:pointer}
.discuss-btn:hover{color:var(--tx);border-color:var(--border2)}
.view-all{font-family:var(--mono);font-size:12px;color:var(--mut);cursor:pointer}
.view-all:hover{color:var(--tx)}
</style>
