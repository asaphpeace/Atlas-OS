// Ported verbatim from the original mockup's `toneMap` + decoration helpers.
export const toneMap = {
  org:   { avBg: 'rgba(154,140,255,.16)', avColor: '#b8adff', dot: '#9a8cff', tagBg: 'rgba(154,140,255,.14)', tagColor: '#b8adff' },
  work:  { avBg: 'rgba(58,217,201,.15)',  avColor: '#77e8dd', dot: '#3ad9c9', tagBg: 'rgba(58,217,201,.14)',  tagColor: '#77e8dd' },
  grn:   { avBg: 'rgba(75,217,154,.15)',  avColor: '#4bd99a', dot: '#4bd99a', tagBg: 'rgba(75,217,154,.14)',  tagColor: '#4bd99a' },
  amber: { avBg: 'rgba(245,196,81,.15)',  avColor: '#f5c451', dot: '#f5c451', tagBg: 'rgba(245,196,81,.14)',  tagColor: '#f5c451' },
  red:   { avBg: 'rgba(255,122,122,.15)', avColor: '#ff7a7a', dot: '#ff7a7a', tagBg: 'rgba(255,122,122,.16)', tagColor: '#ff7a7a' },
  blue:  { avBg: 'rgba(110,170,255,.15)', avColor: '#8fbaff', dot: '#8fbaff', tagBg: 'rgba(110,170,255,.14)', tagColor: '#8fbaff' },
  mut:   { avBg: 'rgba(255,255,255,.06)', avColor: '#a2a8c0', dot: '#71779a', tagBg: 'rgba(255,255,255,.06)', tagColor: '#a2a8c0' },
}

export function tone(key) {
  return toneMap[key] || toneMap.mut
}

export const phaseOrder = ['idea', 'definition', 'build', 'launch', 'operate']
export const phaseNames = { idea: 'Idea', definition: 'Definition', build: 'Build', launch: 'Launch', operate: 'Operate' }

const roleTone = { PM: 'work', Dev: 'grn', Mkt: 'amber', Sec: 'red', Fin: 'amber', People: 'blue', Sup: 'grn' }
export function roleColors(role) {
  return tone(roleTone[role] || 'mut')
}

export function decorateApproval(ap) {
  const t = tone(ap.tone)
  return {
    ...ap,
    avBg: t.avBg, avColor: t.avColor, tagBg: t.tagBg, tagColor: t.tagColor,
    border: ap.urgent ? 'var(--redbd)' : 'var(--border)',
    bg: ap.urgent ? 'var(--redbg)' : 'var(--panel)',
  }
}

export function decorateAgent(agent) {
  const t = tone(agent.tone)
  const status = agent.paused ? 'paused' : agent.status
  const dot = agent.paused ? 'var(--mut2)'
    : status === 'needs you' ? 'var(--red)'
    : status === 'idle' ? 'var(--mut2)'
    : status === 'onboarding' ? 'var(--org)'
    : t.dot
  const statusColor = agent.paused ? 'var(--mut)'
    : status === 'needs you' ? 'var(--red)'
    : status === 'idle' ? 'var(--mut)'
    : status === 'onboarding' ? 'var(--org2)'
    : 'var(--grn)'
  return { ...agent, status, avBg: t.avBg, avColor: t.avColor, dot, statusColor }
}

// Was hardcoded as the literal 80 independently in Portfolio.vue and
// ProjectOffice.vue — one shared threshold instead of two copies that could
// silently drift apart. Not a full Milestone entity: that's more machinery
// than a single-founder tool needs right now for what is, today, just a
// rough "getting close" heuristic.
export const PHASE_GATE_THRESHOLD = 80
export function nearPhaseGate(pct) {
  return pct >= PHASE_GATE_THRESHOLD
}

export function phaseVisuals(phase) {
  const dot = phase === 'launch' ? 'var(--amb)' : phase === 'operate' ? 'var(--grn)' : phase === 'build' ? 'var(--org)' : phase === 'definition' ? 'var(--work)' : 'var(--mut2)'
  const bg = phase === 'launch' ? 'rgba(245,196,81,.14)' : phase === 'build' ? 'var(--orgbg)' : phase === 'definition' ? 'var(--workbg)' : 'rgba(255,255,255,.06)'
  const color = phase === 'launch' ? 'var(--amb)' : phase === 'build' ? 'var(--org2)' : phase === 'definition' ? 'var(--work2)' : 'var(--mut)'
  return { dot, bg, color }
}
