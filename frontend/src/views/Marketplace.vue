<script setup>
import { computed } from 'vue'
import { useAppStore } from '../store'
import { tone } from '../lib/tone'

const store = useAppStore()

const market = computed(() => store.market.map((p) => {
  const t = tone(p.tone)
  return {
    ...p,
    avBg: t.avBg, avColor: t.avColor,
    cardBd: p.installed ? 'var(--workbd)' : 'var(--border)',
    btnLabel: p.installed ? '✓ Installed' : 'Install',
    btnBg: p.installed ? 'var(--workbg)' : 'linear-gradient(150deg,var(--org),#6f5ff0)',
    btnColor: p.installed ? 'var(--work2)' : '#0d0f16',
    btnBd: p.installed ? 'var(--workbd)' : 'var(--orgbd)',
  }
}))
</script>

<template>
  <div style="max-width:1120px;margin:0 auto">
    <div style="border:1px solid var(--orgbd);border-radius:14px;background:var(--orgbg);padding:14px 18px;margin-bottom:20px;display:flex;align-items:center;gap:12px">
      <span style="font-family:var(--mono);font-size:12px;color:var(--org2)">TIP</span>
      <span style="font-size:13.5px;color:#cfd3e4">Every plugin becomes a real agent Logos can orchestrate and Atlas can staff onto projects. <b style="color:var(--tx)">Billing Ops</b> and <b style="color:var(--tx)">Channel Partner Manager</b> rank highest — failed-payment churn and the MSP motion are where the real money is.</span>
    </div>
    <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px">
      <div v-for="p in market" :key="p.id" style="border-radius:16px;background:var(--panel);padding:20px;display:flex;flex-direction:column;gap:13px;animation:fadeUp .3s ease both" :style="{ border: `1px solid ${p.cardBd}` }">
        <div style="display:flex;align-items:center;gap:12px">
          <div style="width:40px;height:40px;border-radius:11px;flex-shrink:0;display:flex;align-items:center;justify-content:center;font-family:var(--mono);font-size:12px;font-weight:600" :style="{ background: p.avBg, color: p.avColor }">{{ p.mono }}</div>
          <div style="flex:1;line-height:1.3"><div style="font-size:15px;font-weight:600">{{ p.name }}</div><div style="font-family:var(--mono);font-size:11px;color:var(--mut)">{{ p.category }}</div></div>
        </div>
        <p style="margin:0;font-size:13.5px;color:var(--mut);line-height:1.5;flex:1">{{ p.desc }}</p>
        <div style="display:flex;align-items:center;justify-content:space-between;border-top:1px solid var(--border);padding-top:13px">
          <span style="font-family:var(--mono);font-size:11px;color:var(--mut2)">{{ p.meta }}</span>
          <button :disabled="p.installed" style="padding:8px 15px;border-radius:9px;font-family:var(--sans);font-size:12.5px;font-weight:600;cursor:pointer"
                  :style="{ border: `1px solid ${p.btnBd}`, background: p.btnBg, color: p.btnColor, opacity: p.installed ? 0.85 : 1, cursor: p.installed ? 'default' : 'pointer' }"
                  @click="!p.installed && store.install(p.id)">{{ p.btnLabel }}</button>
        </div>
      </div>
    </div>
  </div>
</template>
