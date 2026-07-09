import { defineStore } from 'pinia'
import { api } from './api'

export const useAppStore = defineStore('app', {
  state: () => ({
    screen: 'command',
    selectedProject: null,
    detailTab: 'kanban',
    chatContext: 'cos',
    logosOpen: false,
    selectedAgent: null,
    agentDetail: null,

    agents: [],
    projects: [],
    approvals: [],
    audit: [],
    auditFilter: { agentId: null, tag: null, taskId: null },
    market: [],
    tasks: [],
    projectNotes: [],
    supportCases: [],
    briefing: null,
    messages: [],
    chatInput: '',
    loaded: false,
  }),

  getters: {
    waiting: (s) => s.approvals.length,
    blockedTotal: (s) => s.projects.reduce((n, p) => n + p.blocked, 0),
    portfolioPct: (s) => s.projects.length ? Math.round(s.projects.reduce((n, p) => n + p.pct, 0) / s.projects.length) : 0,
    agentById: (s) => (id) => s.agents.find((a) => a.id === id),
    currentProject: (s) => s.projects.find((p) => p.id === s.selectedProject) || null,
  },

  actions: {
    async fetchAll() {
      const [agents, projects, approvals, audit, market, tasks] = await Promise.all([
        api.get('/agents'), api.get('/projects'), api.get('/approvals'), api.get('/audit'), api.get('/market'), api.get('/tasks'),
      ])
      this.agents = agents.data
      this.projects = projects.data
      this.approvals = approvals.data
      this.audit = audit.data
      this.market = market.data
      this.tasks = tasks.data
      this.loaded = true
    },

    go(screen) {
      this.screen = screen
      this.selectedProject = null
    },
    async openProject(id) {
      this.screen = 'project'
      this.selectedProject = id
      this.detailTab = 'kanban'
      this.projectNotes = []
      this.supportCases = []
      this.briefing = null
      const [notesRes, briefingRes, casesRes] = await Promise.all([
        api.get(`/projects/${id}/notes`),
        api.get(`/projects/${id}/briefing`),
        api.get('/support-cases', { params: { project_id: id } }),
      ])
      this.projectNotes = notesRes.data
      this.briefing = briefingRes.data
      this.supportCases = casesRes.data
    },
    setTab(t) {
      this.detailTab = t
    },

    async openLogos(ctx = 'cos') {
      this.logosOpen = true
      this.chatContext = ctx === 'pm' ? 'pm' : 'cos'
      const res = await api.get(`/chat/${this.chatContext}/messages`)
      this.messages = res.data
    },
    closeLogos() {
      this.logosOpen = false
    },
    async send() {
      const text = this.chatInput.trim()
      if (!text) return
      this.chatInput = ''
      const res = await api.post(`/chat/${this.chatContext}/messages`, { text })
      this.messages.push(...res.data)
    },
    async ask(prompt) {
      this.chatInput = prompt
      await this.send()
    },

    async openAgent(id) {
      this.selectedAgent = id
      const res = await api.get(`/agents/${id}`)
      this.agentDetail = res.data
    },
    closeAgent() {
      this.selectedAgent = null
      this.agentDetail = null
    },
    async togglePause(id) {
      const res = await api.post(`/agents/${id}/toggle-pause`)
      const idx = this.agents.findIndex((a) => a.id === id)
      if (idx !== -1) this.agents[idx] = res.data
      if (this.agentDetail && this.agentDetail.id === id) this.agentDetail = { ...this.agentDetail, ...res.data }
    },
    async toggleAutoExecute(id) {
      const res = await api.post(`/agents/${id}/toggle-auto-execute`)
      const idx = this.agents.findIndex((a) => a.id === id)
      if (idx !== -1) this.agents[idx] = res.data
      if (this.agentDetail && this.agentDetail.id === id) this.agentDetail = { ...this.agentDetail, ...res.data }
    },
    async toggleAutonomy(id) {
      const res = await api.post(`/agents/${id}/toggle-autonomy`)
      const idx = this.agents.findIndex((a) => a.id === id)
      if (idx !== -1) this.agents[idx] = res.data
      if (this.agentDetail && this.agentDetail.id === id) this.agentDetail = { ...this.agentDetail, ...res.data }
    },

    async approve(id, resolutionNote = null) {
      await api.post(`/approvals/${id}/approve`, { resolution_note: resolutionNote })
      this.approvals = this.approvals.filter((a) => a.id !== id)
      await this.fetchAudit()
    },
    async reject(id, resolutionNote = null) {
      await api.post(`/approvals/${id}/reject`, { resolution_note: resolutionNote })
      this.approvals = this.approvals.filter((a) => a.id !== id)
      await this.fetchAudit()
    },

    async fetchAudit() {
      const params = {}
      if (this.auditFilter.agentId) params.agent_id = this.auditFilter.agentId
      if (this.auditFilter.tag) params.tag = this.auditFilter.tag
      if (this.auditFilter.taskId) params.task_id = this.auditFilter.taskId
      const res = await api.get('/audit', { params })
      this.audit = res.data
    },
    setAuditFilter(filter) {
      this.auditFilter = { ...this.auditFilter, ...filter }
      this.fetchAudit()
    },
    viewAgentAudit(agentId) {
      this.auditFilter = { agentId, tag: null, taskId: null }
      this.go('audit')
      this.closeAgent()
      this.fetchAudit()
    },
    viewTaskAudit(taskId) {
      this.auditFilter = { agentId: null, tag: null, taskId }
      this.go('audit')
      this.closeAgent()
      this.fetchAudit()
    },

    async createProject({ id, name, phase = 'idea', charterObjective = '' }) {
      const res = await api.post('/projects', { id, name, phase, charter_objective: charterObjective })
      this.projects.push(res.data)
      return res.data
    },

    async install(id) {
      const res = await api.post(`/market/${id}/install`)
      const plugin = this.market.find((m) => m.id === id)
      if (plugin) plugin.installed = true
      this.agents.push(res.data)
    },

    async assignTask({ title, agentId, projectId = null, role = '', dueDate = null }) {
      const res = await api.post('/tasks', { title, agent_id: agentId, project_id: projectId, role, due_date: dueDate })
      this.tasks.unshift(res.data)
      await this.fetchAudit()
    },
    async createBug({ title, projectId, severity = 'medium' }) {
      const res = await api.post('/tasks', { title, project_id: projectId, role: 'Dev', kind: 'bug', severity })
      this.tasks.unshift(res.data)
      const proj = this.projects.find((p) => p.id === projectId)
      if (proj) proj.tasks.push(res.data)
      await this.fetchAudit()
      return res.data
    },

    async createSupportCase(projectId, { reporter, title, description = '', severity = 'medium' }) {
      const res = await api.post(`/support-cases/${projectId}`, { reporter, title, description, severity })
      this.supportCases.unshift(res.data)
      await this.fetchAudit()
      return res.data
    },
    async updateSupportCase(caseId, changes) {
      const res = await api.patch(`/support-cases/${caseId}`, changes)
      const idx = this.supportCases.findIndex((c) => c.id === caseId)
      if (idx !== -1) this.supportCases[idx] = res.data
      await this.fetchAudit()
      return res.data
    },
    async createBugFromCase(caseId) {
      const task = await api.post(`/support-cases/${caseId}/create-bug`)
      const idx = this.supportCases.findIndex((c) => c.id === caseId)
      if (idx !== -1) this.supportCases[idx].linked_task_id = task.data.id
      this.tasks.unshift(task.data)
      const proj = this.projects.find((p) => p.id === task.data.project_id)
      if (proj) proj.tasks.push(task.data)
      await this.fetchAudit()
      return task.data
    },
    async updateTaskStatus(taskId, changes) {
      const res = await api.patch(`/tasks/${taskId}`, changes)
      const idx = this.tasks.findIndex((t) => t.id === taskId)
      if (idx !== -1) this.tasks[idx] = res.data
      // Also patch the copy embedded in project.tasks (from GET /projects) —
      // Kanban in ProjectDetail reads from there, not the flat tasks list.
      if (res.data.project_id) {
        const proj = this.projects.find((p) => p.id === res.data.project_id)
        if (proj) {
          const pidx = proj.tasks.findIndex((t) => t.id === taskId)
          if (pidx !== -1) proj.tasks[pidx] = { ...proj.tasks[pidx], ...res.data }
        }
      }
      if (changes.agent_id !== undefined) await this.fetchAudit()
    },
    // Real execution — a real model call happens synchronously here, so
    // this can take a few seconds. Refreshes the same embedded copies
    // updateTaskStatus does, plus audit (a real status trail gets written).
    async executeTask(taskId) {
      const res = await api.post(`/tasks/${taskId}/execute`)
      const idx = this.tasks.findIndex((t) => t.id === taskId)
      if (idx !== -1) this.tasks[idx] = res.data
      if (res.data.project_id) {
        const proj = this.projects.find((p) => p.id === res.data.project_id)
        if (proj) {
          const pidx = proj.tasks.findIndex((t) => t.id === taskId)
          if (pidx !== -1) proj.tasks[pidx] = { ...proj.tasks[pidx], ...res.data }
        }
      }
      await this.fetchAudit()
      return res.data
    },

    async submitFeedback({ agentId, rating, comment = '', contextType = 'general', contextId = null }) {
      await api.post('/feedback', {
        agent_id: agentId, rating, comment, context_type: contextType, context_id: contextId,
      })
      if (this.agentDetail && this.agentDetail.id === agentId) {
        const res = await api.get(`/agents/${agentId}`)
        this.agentDetail = res.data
      }
    },
  },
})
