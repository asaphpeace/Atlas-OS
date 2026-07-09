<script setup>
import { computed, ref } from 'vue'
import { useAppStore } from '../store'
import { decorateApproval } from '../lib/tone'
import { timeAgo } from '../lib/format'

const props = defineProps({ approval: { type: Object, required: true } })
const store = useAppStore()

const agent = computed(() => store.agentById(props.approval.agent_id))
const deco = computed(() => decorateApproval(props.approval))

const deciding = ref(null) // 'approve' | 'reject' | null
const note = ref('')

function startDecide(verb) {
  deciding.value = verb
  note.value = ''
}

async function confirmDecide() {
  if (deciding.value === 'approve') await store.approve(props.approval.id, note.value.trim() || null)
  else await store.reject(props.approval.id, note.value.trim() || null)
}
</script>

<template>
  <div class="approval-card" :style="{ borderColor: deco.border, background: deco.bg }">
    <div class="av" :style="{ background: deco.avBg, color: deco.avColor }">{{ agent?.mono || '?' }}</div>
    <div style="flex:1;min-width:0">
      <div style="display:flex;align-items:center;gap:9px;margin-bottom:6px;flex-wrap:wrap">
        <span class="tag" :style="{ background: deco.tagBg, color: deco.tagColor }">{{ approval.tag }}</span>
        <span style="font-family:var(--mono);font-size:11px;color:var(--mut)">{{ timeAgo(approval.created_at) }}</span>
      </div>
      <div style="font-size:15.5px;font-weight:600;margin-bottom:4px">{{ approval.title }}</div>
      <div style="font-size:13px;color:var(--mut)">{{ agent?.name || 'Agent' }} · {{ approval.sub }}</div>
      <div v-if="approval.justification" class="justification">
        <span style="font-family:var(--mono);font-size:9.5px;letter-spacing:.08em;color:var(--mut2)">WHY {{ agent?.name?.toUpperCase() || 'THE AGENT' }} IS ASKING</span>
        <div style="margin-top:4px">{{ approval.justification }}</div>
      </div>

      <div v-if="deciding" class="decide-box">
        <textarea v-model="note" class="decide-note" :placeholder="`Why are you ${deciding === 'approve' ? 'approving' : 'rejecting'} this? (optional, but you'll thank yourself later)`"></textarea>
        <div style="display:flex;gap:8px;margin-top:8px">
          <button :class="deciding === 'approve' ? 'btn-approve' : 'btn-reject'" @click="confirmDecide">Confirm {{ deciding === 'approve' ? 'approve' : 'reject' }}</button>
          <button class="btn-cancel" @click="deciding = null">Cancel</button>
        </div>
      </div>
    </div>
    <div v-if="!deciding" style="display:flex;gap:8px;flex-shrink:0">
      <button class="btn-approve" @click="startDecide('approve')">Approve</button>
      <button class="btn-reject" @click="startDecide('reject')">Reject</button>
    </div>
  </div>
</template>

<style scoped>
.approval-card{display:flex;align-items:flex-start;gap:16px;border:1px solid;border-radius:14px;padding:16px 18px;animation:fadeUp .3s ease both}
.av{width:34px;height:34px;border-radius:9px;flex-shrink:0;display:flex;align-items:center;justify-content:center;font-family:var(--mono);font-size:10px;font-weight:600}
.tag{font-family:var(--mono);font-size:10.5px;padding:2px 8px;border-radius:6px;font-weight:600}
.justification{margin-top:10px;padding:10px 12px;border-radius:10px;background:var(--bg2);border:1px solid var(--border);font-size:12.5px;color:#c3c8dc;line-height:1.5}
.decide-box{margin-top:12px}
.decide-note{width:100%;min-height:52px;border-radius:9px;border:1px solid var(--border2);background:var(--bg2);color:var(--tx);font-family:var(--sans);font-size:13px;padding:9px;resize:vertical;outline:none;box-sizing:border-box}
.decide-note:focus{border-color:var(--org)}
.btn-approve{padding:8px 15px;border-radius:9px;border:1px solid rgba(75,217,154,.35);background:rgba(75,217,154,.13);color:var(--grn);font-family:var(--sans);font-size:13px;font-weight:600;cursor:pointer}
.btn-approve:hover{background:rgba(75,217,154,.22)}
.btn-reject{padding:8px 15px;border-radius:9px;border:1px solid var(--border2);background:transparent;color:var(--mut);font-family:var(--sans);font-size:13px;font-weight:600;cursor:pointer}
.btn-reject:hover{color:var(--tx);border-color:var(--red)}
.btn-cancel{padding:8px 15px;border-radius:9px;border:1px solid var(--border2);background:transparent;color:var(--mut);font-family:var(--sans);font-size:12.5px;cursor:pointer}
</style>
