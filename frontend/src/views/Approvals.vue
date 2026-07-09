<script setup>
import { useAppStore } from '../store'
import ApprovalCard from '../components/ApprovalCard.vue'

const store = useAppStore()
</script>

<template>
  <div style="max-width:1000px;margin:0 auto;display:flex;flex-direction:column;gap:12px">
    <ApprovalCard v-for="ap in store.approvals" :key="ap.id" :approval="ap" />
    <div v-if="store.approvals.length === 0" style="border:1px dashed var(--border2);border-radius:14px;padding:44px;text-align:center;color:var(--mut);font-size:14px">✓ Inbox zero. Logos will surface the next gated action here.</div>
  </div>
</template>
