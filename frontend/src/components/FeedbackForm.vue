<script setup>
import { ref } from 'vue'
import { useAppStore } from '../store'
import { timeAgo } from '../lib/format'

const props = defineProps({
  agentId: { type: String, required: true },
  feedback: { type: Array, default: () => [] },
})
const store = useAppStore()
const comment = ref('')
const submitting = ref(false)

async function submit(rating) {
  submitting.value = true
  try {
    await store.submitFeedback({ agentId: props.agentId, rating, comment: comment.value, contextType: 'general' })
    comment.value = ''
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div>
    <div class="section-label">FEEDBACK</div>
    <div class="feedback-list">
      <div v-for="f in feedback" :key="f.id" class="feedback-item">
        <span>{{ f.rating === 'up' ? '👍' : '👎' }}</span>
        <div style="flex:1;min-width:0">
          <div v-if="f.comment" style="font-size:12.5px;color:var(--tx)">{{ f.comment }}</div>
          <div style="font-family:var(--mono);font-size:10px;color:var(--mut2);margin-top:2px">{{ timeAgo(f.created_at) }} · {{ f.context_type }}</div>
        </div>
      </div>
      <div v-if="feedback.length === 0" style="font-size:12.5px;color:var(--mut);padding:8px 0">No feedback yet — the next correction you give lands here.</div>
    </div>
    <textarea v-model="comment" placeholder="What should this agent do differently?" class="feedback-textarea"></textarea>
    <div style="display:flex;gap:8px;margin-top:8px">
      <button class="fb-submit fb-up" :disabled="submitting" @click="submit('up')">👍 Good</button>
      <button class="fb-submit fb-down" :disabled="submitting" @click="submit('down')">👎 Needs work</button>
    </div>
  </div>
</template>

<style scoped>
.section-label{font-family:var(--mono);font-size:10.5px;letter-spacing:.12em;color:var(--mut2);margin-bottom:9px}
.feedback-list{display:flex;flex-direction:column;gap:8px;margin-bottom:10px;max-height:160px;overflow-y:auto}
.feedback-item{display:flex;gap:10px;padding:9px 10px;border-radius:9px;background:var(--bg2);border:1px solid var(--border)}
.feedback-textarea{width:100%;min-height:60px;border-radius:10px;border:1px solid var(--border2);background:var(--bg2);color:var(--tx);font-family:var(--sans);font-size:13px;padding:10px;resize:vertical;outline:none;box-sizing:border-box}
.feedback-textarea:focus{border-color:var(--org)}
.fb-submit{flex:1;padding:8px;border-radius:9px;font-family:var(--sans);font-size:12.5px;font-weight:600;cursor:pointer}
.fb-up{border:1px solid rgba(75,217,154,.35);background:rgba(75,217,154,.13);color:var(--grn)}
.fb-up:hover{background:rgba(75,217,154,.22)}
.fb-down{border:1px solid var(--border2);background:transparent;color:var(--mut)}
.fb-down:hover{color:var(--tx);border-color:var(--red)}
</style>
