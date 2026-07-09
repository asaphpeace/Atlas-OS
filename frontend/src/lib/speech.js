// Browser-native TTS (Web Speech API) — free, no backend, no API key. Voice
// quality depends entirely on what's installed on this OS/browser, which
// varies wildly, so agent differentiation leans on pitch/rate (always
// supported) rather than picking a specific named voice (often unavailable
// or inconsistent across machines). A distinct voice is used on top of that
// when the browser actually offers more than one, as a best-effort bonus.

const AGENT_TUNING = {
  logos: { pitch: 1.05, rate: 1.02 },
  atlas: { pitch: 0.85, rate: 0.95 },
  pmm: { pitch: 1.15, rate: 1.08 },
}
const DEFAULT_TUNING = { pitch: 1, rate: 1 }

function pickVoice(agentId) {
  const voices = window.speechSynthesis.getVoices().filter((v) => v.lang.startsWith('en'))
  if (voices.length < 2) return voices[0] || null
  // Deterministic pick from agent id so the same agent always gets the same
  // voice on a given machine, without depending on any specific voice name.
  let hash = 0
  for (const ch of agentId) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0
  return voices[hash % voices.length]
}

export function speak(text, agentId) {
  if (!('speechSynthesis' in window) || !text) return
  window.speechSynthesis.cancel() // don't overlap with whatever's already playing
  const utterance = new SpeechSynthesisUtterance(text)
  const tuning = AGENT_TUNING[agentId] || DEFAULT_TUNING
  utterance.pitch = tuning.pitch
  utterance.rate = tuning.rate
  const voice = pickVoice(agentId)
  if (voice) utterance.voice = voice
  window.speechSynthesis.speak(utterance)
}

export function stopSpeaking() {
  if ('speechSynthesis' in window) window.speechSynthesis.cancel()
}

export function speechSupported() {
  return 'speechSynthesis' in window
}
