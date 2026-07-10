<script setup>
import { computed, nextTick, onUnmounted, ref, watch } from 'vue'
import { useAppStore } from '../store'
import { speak, speechSupported, stopSpeaking } from '../lib/speech'

const store = useAppStore()
const chatRef = ref(null)
const autoSpeak = ref(false)

const pm = computed(() => store.chatContext === 'pm')
const speakerAgentId = computed(() => (pm.value ? 'atlas' : 'logos'))
const chatName = computed(() => (pm.value ? 'Atlas' : 'Logos'))
const chatStatus = computed(() => (pm.value
  ? `program manager · ${store.projects.length} project threads`
  : `chief of staff · orchestrating ${store.agents.filter((a) => !a.is_orchestrator).length} agents`))
const chatAvatar = computed(() => (pm.value ? 'AT' : 'LO'))
const chatAvColor = computed(() => (pm.value ? 'var(--work2)' : 'var(--org2)'))
const chatAvBd = computed(() => (pm.value ? 'var(--workbd)' : 'var(--orgbd)'))

const messages = computed(() => store.messages.map((m) => {
  const u = m.role === 'user'
  return {
    ...m,
    align: u ? 'flex-end' : 'flex-start',
    bg: u ? 'var(--orgbg)' : 'var(--panel2)',
    color: u ? 'var(--tx)' : '#d8dbe8',
    bd: u ? 'var(--orgbd)' : 'var(--border)',
    corner: u ? 'right' : 'left',
    who: u ? 'you' : (pm.value ? 'Atlas' : 'Logos'),
  }
}))

const prompts = computed(() => (pm.value
  ? ['Give me a status on Sentinel', 'Which project is blocked?', 'What needs my attention today?']
  : ['What needs my attention today?', 'What happened overnight?', 'Which agent is my biggest risk?']))

function onKey(e) {
  if (e.key === 'Enter') store.send()
}

function feedback(messageId, rating) {
  store.submitFeedback({ agentId: speakerAgentId.value, rating, contextType: 'chat_message', contextId: String(messageId) })
}

function speakMessage(text) {
  speak(text, speakerAgentId.value)
}

watch(() => store.messages.length, () => {
  nextTick(() => { if (chatRef.value) chatRef.value.scrollTop = chatRef.value.scrollHeight })
  const latest = store.messages[store.messages.length - 1]
  if (autoSpeak.value && latest && latest.role !== 'user') speakMessage(latest.text)
})

watch(() => store.chatContext, stopSpeaking) // don't let Atlas talk over Logos mid-switch
onUnmounted(stopSpeaking)
</script>

<template>
  <div @click="store.closeLogos()" style="position:fixed;inset:0;background:rgba(6,7,12,.55);backdrop-filter:blur(2px);z-index:40"></div>
  <div style="position:fixed;top:0;right:0;bottom:0;width:440px;max-width:92vw;z-index:41;display:flex;flex-direction:column;background:var(--panel);border-left:1px solid var(--border2);box-shadow:-24px 0 60px rgba(0,0,0,.5);animation:slideIn .28s ease both">
    <div style="display:flex;align-items:center;gap:12px;padding:18px 20px;border-bottom:1px solid var(--border)">
      <div style="width:36px;height:36px;border-radius:10px;background:#12141d;display:flex;align-items:center;justify-content:center;font-family:var(--mono);font-weight:600" :style="{ border: `1px solid ${chatAvBd}`, color: chatAvColor }">{{ chatAvatar }}</div>
      <div style="line-height:1.3;flex:1">
        <div style="font-size:15px;font-weight:600">{{ chatName }}</div>
        <div style="font-family:var(--mono);font-size:11px;color:var(--work);display:flex;align-items:center;gap:6px"><span style="width:6px;height:6px;border-radius:50%;background:var(--work);animation:pulse 2s infinite"></span>{{ chatStatus }}</div>
      </div>
      <button v-if="speechSupported()" class="voice-toggle" :class="{ active: autoSpeak }" :title="autoSpeak ? 'Auto-speak on — click to mute' : 'Auto-speak off — click to hear replies aloud'" @click="autoSpeak = !autoSpeak; if (!autoSpeak) stopSpeaking()">{{ autoSpeak ? '🔊' : '🔇' }}</button>
      <button class="close-btn" @click="store.closeLogos()">×</button>
    </div>
    <div ref="chatRef" style="flex:1;overflow-y:auto;padding:20px;display:flex;flex-direction:column;gap:14px">
      <div v-for="m in messages" :key="m.id" style="display:flex;flex-direction:column;gap:4px;animation:fadeUp .25s ease both" :style="{ alignItems: m.align }">
        <div style="max-width:88%;padding:11px 14px;border-radius:14px;font-size:14px;line-height:1.55"
             :style="{ background: m.bg, color: m.color, border: `1px solid ${m.bd}`, [`borderBottom${m.corner === 'right' ? 'Right' : 'Left'}Radius`]: '4px' }">{{ m.text }}</div>
        <div style="display:flex;align-items:center;gap:8px;padding:0 4px">
          <span style="font-family:var(--mono);font-size:9.5px;color:var(--mut2)">{{ m.who }}</span>
          <span v-if="m.role !== 'user'" style="display:flex;gap:4px">
            <button v-if="speechSupported()" class="fb-btn" title="Read aloud" @click="speakMessage(m.text)">🔊</button>
            <button class="fb-btn" title="Good response" @click="feedback(m.id, 'up')">👍</button>
            <button class="fb-btn" title="Needs improvement" @click="feedback(m.id, 'down')">👎</button>
          </span>
        </div>
      </div>
    </div>
    <div style="padding:12px 16px 8px;display:flex;gap:8px;flex-wrap:wrap;border-top:1px solid var(--border)">
      <button v-for="p in prompts" :key="p" class="prompt-btn" @click="store.ask(p)">{{ p }}</button>
    </div>
    <div style="padding:8px 16px 18px;display:flex;gap:10px;align-items:center">
      <input v-model="store.chatInput" @keydown="onKey" placeholder="Tell Logos what to do…" class="chat-input">
      <button class="send-btn" @click="store.send()">↑</button>
    </div>
  </div>
</template>

<style scoped>
.fb-btn{border:none;background:none;cursor:pointer;font-size:11px;opacity:.55;line-height:1;padding:2px}
.fb-btn:hover{opacity:1}
.voice-toggle{border:1px solid var(--border2);background:var(--panel2);border-radius:9px;width:32px;height:32px;cursor:pointer;font-size:14px;opacity:.6;flex-shrink:0}
.voice-toggle:hover{opacity:1}
.voice-toggle.active{opacity:1;border-color:var(--work)}
.prompt-btn{font-family:var(--sans);font-size:12px;padding:7px 12px;border-radius:20px;border:1px solid var(--border2);background:var(--panel2);color:var(--mut);cursor:pointer}
.prompt-btn:hover{color:var(--tx);border-color:var(--org)}
.chat-input{flex:1;height:44px;padding:0 15px;border-radius:12px;border:1px solid var(--border2);background:var(--bg2);color:var(--tx);font-family:var(--sans);font-size:14px;outline:none}
.chat-input:focus{border-color:var(--org)}
.send-btn{width:44px;height:44px;border-radius:12px;border:1px solid var(--orgbd);background:linear-gradient(150deg,var(--org),#6f5ff0);color:#0d0f16;font-size:17px;cursor:pointer;flex-shrink:0}
.send-btn:hover{filter:brightness(1.08)}
</style>
