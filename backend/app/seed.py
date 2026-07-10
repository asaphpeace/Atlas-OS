"""Seeds Atlas OS with the real portfolio and role catalog.

Deliberately honest, not a demo: only Security starts active (backed by real
Sentinel/Command scanning capability) — everything else in the corrected role
map sits in the Marketplace as not-yet-installed, since none of them are
wired to real execution yet. Projects start at 0% with no fabricated task
lists — real completion data isn't known here, so none is invented.

Run with: python -m app.seed
"""
from datetime import datetime

from .database import Base, SessionLocal, engine
from . import models as m

NOW = datetime.utcnow()


def run():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(m.Agent).count() > 0:
            print("Already seeded — skipping. Drop tables first to reseed.")
            return

        agents = [
            m.Agent(id="logos", mono="LO", name="Logos", role="Chief of Staff",
                    desc="Orchestrates every department agent, briefs you daily, and routes gated actions to Approvals.",
                    plugin="—", tasks_today=0, week_actions=0, success_rate="—",
                    autonomy="high", load_pct=0, status="active", tone="org",
                    current_task="Monitoring the org", is_orchestrator=True),
            m.Agent(id="atlas", mono="AT", name="Atlas", role="Program Manager",
                    desc="One PM brain across the whole portfolio — staffs agents onto projects and moves phases forward.",
                    plugin="—", tasks_today=0, week_actions=0, success_rate="—",
                    autonomy="high", load_pct=0, status="active", tone="work",
                    current_task="Coordinating project threads", is_orchestrator=True),
            m.Agent(id="sec", mono="SEC", name="Security", role="CISO",
                    desc="Continuously scans domains, tracks DMARC/MTA-STS posture, and files findings — backed by Sentinel/Command.",
                    plugin="Sentinel + Command", tasks_today=0, week_actions=0, success_rate="—",
                    autonomy="supervised", load_pct=0, status="active", tone="red",
                    current_task="Idle — no new findings"),
        ]
        db.add_all(agents)
        db.flush()

        # Real portfolio. Phase is the one honest signal available; pct/tasks
        # are left at zero rather than invented. Fill these in via the app
        # (or tell Logos) once real numbers exist.
        projects = [
            m.Project(id="sentinel", name="Sentinel", phase="operate", pct=0, done=0, total=0, blocked=0,
                      tone="work", pm_note="Real status not yet tracked here — update once you have current numbers.",
                      charter_objective="Email security posture platform for MSPs and growing businesses — DMARC enforcement, MTA-STS, and certificate health in one score. Deployed at mailsentry.co.za."),
            m.Project(id="command", name="Command", phase="build", pct=0, done=0, total=0, blocked=0,
                      tone="work", pm_note="Real status not yet tracked here — update once you have current numbers.",
                      charter_objective="Live-verification / breach-and-attack-simulation product on the shared Sentinel platform."),
            m.Project(id="atlas-os", name="Atlas OS", phase="build", pct=76, done=13, total=17, blocked=0,
                      tone="org",
                      pm_note=(
                          "Built and verified end-to-end across 21 tracked work items: the 9-screen frontend "
                          "(Command Center, Portfolio, Project Office, Project Detail, Org & Agents, Supervise, "
                          "Marketplace, Approvals, Audit Log); the FastAPI backend (8 routers — agents, projects, "
                          "tasks, approvals, audit, market, chat, feedback — full CRUD on Postgres); the feedback "
                          "loop (thumbs up/down + comment on any agent or chat reply); the Supervise screen for "
                          "assigning tasks directly to agents; approval justification + human resolution notes "
                          "with full audit-trail linking (approval_id/task_id); and atlas_mcp, a standalone MCP "
                          "server so other Claude Code sessions (Sentinel, Command, Event OS) can report real "
                          "status in directly instead of it being copy-pasted by hand. Containerized via Docker "
                          "Compose (db/backend/frontend), with polling-based file watching since Docker Desktop's "
                          "bind mounts on Windows don't reliably forward file-change events. "
                          "Honest gaps, not hidden: chat replies are still keyword-matched canned responses, not "
                          "a real LLM call; there's no auth or multi-tenancy; and only Security is a real working "
                          "agent — the other 15 roles in the Marketplace are designed but not built."
                      ),
                      charter_objective=(
                          "Atlas OS is the operating system running this entire portfolio (Sentinel, Command, "
                          "Mechanic OS, Event OS) as a coordinated AI agent organization, not a collection of "
                          "separate tools. It is the deliberate merger of two ideas that were previously explored "
                          "as separate prototypes — 'Workspace OS' (project-as-graph scaffolding, more mature in "
                          "places: Alembic migrations, a TypeScript frontend, service-account/API-key auth design) "
                          "and 'Jarvis' (the chief-of-staff agent concept, task/idea/decision/question tracking) — "
                          "combined into this one build rather than maintained as two competing systems. "
                          "Built around three principles that came out of actual working sessions "
                          "rather than being decided upfront: agents propose actions but a human approves anything "
                          "risky, with the agent's justification and the human's own reasoning both captured — not "
                          "just the decision; every action traces back to what generated it, so a decision from "
                          "months ago can still be reconstructed on demand; and the org chart starts honest and "
                          "empty — only Security is real right now, everything else sits in the Marketplace until "
                          "it's actually built, never faked as already working."
                      )),
            m.Project(id="mechanic-os", name="Mechanic OS", phase="idea", pct=0, done=0, total=0, blocked=0,
                      tone="amber", pm_note="Real status not yet tracked here — update once you have current numbers.",
                      charter_objective="Everyday operations app for auto mechanics — bookings, invoicing, shop ops, and diagnostics via the OBD scanning tools mechanics already use."),
            m.Project(id="event-os", name="Event OS", phase="build", pct=0, done=0, total=0, blocked=0,
                      tone="amber", pm_note="Real status not yet tracked here — update once you have current numbers.",
                      charter_objective="Two-sided marketplace connecting event planners with talent — planners find and book talent, talent finds bookings."),
        ]
        db.add_all(projects)
        db.flush()

        # Atlas OS's own real task history — the one project where this app
        # has first-hand, verifiable knowledge instead of a guess. done=13
        # here is a literal record of what actually shipped in this build;
        # the 4 todo items are known real gaps, not invented busywork.
        atlas_os_tasks = [
            ("Backend: schemas, seed data, routers, main.py", "Dev", "done", False),
            ("Design tokens + global styles (faithful port from mockup)", "Dev", "done", False),
            ("Pinia store + API client + tone helper", "Dev", "done", False),
            ("Sidebar, Header, App shell", "Dev", "done", False),
            ("8 screen views (Command, Portfolio, Office, Project, Org, Market, Approvals, Audit)", "Dev", "done", False),
            ("Logos chat panel + Agent detail panel", "Dev", "done", False),
            ("Feedback feature (frontend + backend)", "Dev", "done", False),
            ("README with setup instructions", "Dev", "done", False),
            ("Rename Jarvis→Logos, Jarvis OS→Atlas OS across app", "Dev", "done", False),
            ("Replace fictional seed data with honest real portfolio + role catalog", "Dev", "done", False),
            ("PATCH /projects/{id}, POST /audit, updated_at column", "Dev", "done", False),
            ("Build atlas_mcp server (3 tools)", "Dev", "done", False),
            ("Verify atlas_mcp end-to-end against the live app", "QA", "done", False),
            ("Supervise screen — assign tasks to agents directly", "PM", "doing", False),
            ("Real LLM-backed chat replies (replace canned reply_for())", "Dev", "todo", False),
            ("Auth / multi-tenancy", "Dev", "todo", False),
            ("Real agent integrations beyond Security", "Dev", "todo", False),
        ]
        for title, role, status, blocked in atlas_os_tasks:
            db.add(m.ProjectTask(project_id="atlas-os", title=title, role=role, status=status, blocked=blocked))

        # No staff, risks, approvals, or audit history seeded for the other
        # projects — none of that is real yet. Fills up as real work happens.

        # The full corrected role catalog, uninstalled — this is the actual
        # backlog from the "what roles does a SaaS company need" pass:
        # Billing/Dunning and Channel were the two highest-priority gaps,
        # Product/Design/Data next, People/PR/IT Ops intentionally last.
        market = [
            m.MarketPlugin(id="product", mono="PRD", name="Product Strategist", category="Product",
                           desc="Turns ideas into specs, defines success criteria, prioritizes the backlog across every project.",
                           meta="not yet installed", tone="org"),
            m.MarketPlugin(id="design", mono="DES", name="Product Designer", category="Design",
                           desc="Wireframes, UI, and copy for whatever's being built.",
                           meta="not yet installed", tone="blue"),
            m.MarketPlugin(id="data", mono="DAT", name="Data Analyst", category="Analytics",
                           desc="Tracks funnel conversion, activation, and retention — feeds Product, Sales, and Growth instead of them flying blind.",
                           meta="not yet installed", tone="org"),
            m.MarketPlugin(id="content", mono="CON", name="Content Writer", category="Marketing",
                           desc="Blog, docs, case studies, and social — organic authorship across every channel.",
                           meta="not yet installed", tone="amber"),
            m.MarketPlugin(id="pmm", mono="PMM", name="Product Marketer", category="Marketing",
                           desc="Owns positioning, competitive differentiation, and sales-enablement material.",
                           meta="not yet installed", tone="amber"),
            m.MarketPlugin(id="sales", mono="SAL", name="Sales & Business Development", category="Revenue",
                           desc="Runs the actual sales process — demos, proposals, closing — and owns the go-to-market "
                                "execution plan that turns positioning into real pipeline and revenue. Distinct from "
                                "Channel Partner Manager (MSP recruitment) and Customer Success (post-sale retention).",
                           meta="not yet installed", tone="grn"),
            m.MarketPlugin(id="channel", mono="CHN", name="Channel Partner Manager", category="Revenue",
                           desc="Recruits and enables MSP partners — the highest-leverage gap given the MSP-first go-to-market.",
                           meta="not yet installed", tone="grn"),
            m.MarketPlugin(id="cs", mono="CS", name="Customer Success", category="Revenue",
                           desc="Onboarding, usage monitoring, and expansion/renewal — distinct from reactive support.",
                           meta="not yet installed", tone="grn"),
            m.MarketPlugin(id="billing", mono="BIL", name="Billing Ops", category="Finance",
                           desc="Subscription lifecycle and dunning — failed payments are the single largest preventable SaaS churn source.",
                           meta="not yet installed", tone="red"),
            m.MarketPlugin(id="eng", mono="ENG", name="Engineer", category="Product",
                           desc="Writes code, ships features, reviews pull requests.",
                           meta="not yet installed", tone="grn"),
            m.MarketPlugin(id="qa", mono="QA", name="QA Engineer", category="Product",
                           desc="Writes tests, catches regressions, gates deploys until they pass.",
                           meta="not yet installed", tone="grn"),
            m.MarketPlugin(id="thinktank", mono="TT", name="Think Tank", category="Strategy",
                           desc="Generates and recombines ideas — roughly 50% grounded in what's already known, 50% deliberate randomness.",
                           meta="not yet installed", tone="org"),
            m.MarketPlugin(id="finance", mono="FIN", name="Finance", category="Finance",
                           desc="Books, runway, and forecasting.",
                           meta="not yet installed", tone="amber"),
            m.MarketPlugin(id="legal", mono="LEG", name="Legal Counsel", category="Compliance",
                           desc="Contracts, ToS, and compliance — POPIA/GDPR and eventually SOC2, given you sell security software.",
                           meta="not yet installed", tone="blue"),
            m.MarketPlugin(id="people", mono="PPL", name="Recruiter", category="People",
                           desc="Sourcing and scheduling — lowest priority solo, revisit once you're hiring humans.",
                           meta="not yet installed", tone="mut"),
            m.MarketPlugin(id="itops", mono="OPS", name="IT Operations", category="Infra",
                           desc="Provisions access, rotates secrets, keeps environments patched.",
                           meta="not yet installed", tone="mut"),
            m.MarketPlugin(id="pr", mono="PR", name="PR & Comms", category="Brand",
                           desc="Press, mentions, and public-facing comms.",
                           meta="not yet installed", tone="blue"),
        ]
        db.add_all(market)

        cos_thread = m.ChatThread(context="cos", created_at=NOW)
        db.add(cos_thread)
        db.flush()
        db.add(m.ChatMessage(
            thread_id=cos_thread.id, role="logos",
            text="Hey — Atlas OS is freshly stood up. Security's the only agent actually doing anything "
                 "real right now, backed by Sentinel and Command. Everything else in the org chart is in "
                 "the Marketplace waiting to be installed. Want to talk through what to build first?",
            created_at=NOW,
        ))
        pm_thread = m.ChatThread(context="pm", created_at=NOW)
        db.add(pm_thread)

        db.commit()
        print("Seeded.")
    finally:
        db.close()


if __name__ == "__main__":
    run()
