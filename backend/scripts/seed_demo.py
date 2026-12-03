# ruff: noqa: E501  (the data tables below read better on one line per entry)
"""Seed demo data through the public REST API (so activity/audit events are recorded too).

    python backend/scripts/seed_demo.py                       # against http://localhost:8000
    python backend/scripts/seed_demo.py --base-url http://localhost:3000

Creates the demo account plus three teammates, 7 projects and 10-20 tasks per project with
a spread of statuses, priorities, assignees and due dates. Safe to re-run: existing
accounts are reused and projects that already exist (by name) are skipped.
Uses only the standard library.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta

OWNER = {"name": "Aryan", "email": "aryan@gmail.com", "password": "aryan@123"}
TEAMMATES = [
    {"name": "Priya Sharma", "email": "priya.sharma@example.com", "password": "Teammate123"},
    {"name": "Rohan Mehta", "email": "rohan.mehta@example.com", "password": "Teammate123"},
    {"name": "Neha Kapoor", "email": "neha.kapoor@example.com", "password": "Teammate123"},
]

STATUSES = ["Todo", "In Progress", "Completed"]
PRIORITIES = ["Low", "Medium", "High"]

# name, description, [(task title, description), ...], teammate indexes who join the project
PROJECTS = [
    (
        "Website Redesign",
        "Refresh the marketing site: new design system, faster pages, better conversion.",
        [0, 1, 2],
        [
            ("Audit current site analytics", "Review traffic, bounce rate and top landing pages."),
            (
                "Define new brand colour palette",
                "Pick accessible primary, accent and neutral colours.",
            ),
            ("Design homepage hero section", "Headline, sub-copy, CTA and a 3D product visual."),
            (
                "Build responsive navigation bar",
                "Sticky header, mobile drawer and keyboard support.",
            ),
            ("Write pricing page copy", "Three plans with a clear comparison table."),
            (
                "Create reusable button components",
                "Primary, secondary, ghost and destructive variants.",
            ),
            ("Optimise hero images", "Convert to AVIF/WebP and add responsive srcsets."),
            ("Set up A/B testing for CTA", "Two variants, 50/50 split, conversion goal tracking."),
            ("Implement dark mode", "Respect system preference and persist the choice."),
            ("Accessibility pass (WCAG AA)", "Contrast, focus order, aria labels and alt text."),
            ("Add testimonials carousel", "Customer quotes with logos, swipe support on mobile."),
            ("Migrate blog content", "Move 40 legacy posts and keep their URLs with redirects."),
            ("Core Web Vitals tuning", "Get LCP under 2.5s and CLS under 0.1 on mobile."),
            ("Cross-browser QA", "Chrome, Safari, Firefox and Edge on desktop and mobile."),
            ("Launch checklist and go-live", "DNS cut-over, redirects, sitemap and monitoring."),
        ],
    ),
    (
        "Mobile App Launch",
        "Ship the iOS and Android apps to both stores with a polished onboarding.",
        [0, 1],
        [
            ("Finalise app store listing copy", "Title, subtitle, keywords and 5 screenshots."),
            ("Implement onboarding flow", "Three-step intro with skip and progress dots."),
            ("Integrate push notifications", "FCM and APNs with per-topic opt-in."),
            ("Fix crash on cold start (Android 12)", "Null context in the splash activity."),
            ("Set up crash reporting", "Sentry with source maps and release tagging."),
            (
                "Offline mode for task list",
                "Local cache with background sync and conflict handling.",
            ),
            ("In-app purchase sandbox testing", "Subscribe, restore and cancel on both platforms."),
            ("Biometric login", "Face ID / fingerprint as a second step after first sign-in."),
            (
                "Performance profiling on low-end devices",
                "Target 60fps scrolling on 3GB RAM phones.",
            ),
            ("Prepare TestFlight beta", "Invite 50 testers and collect structured feedback."),
            (
                "Localise to Hindi and Spanish",
                "Strings, date formats and right text-length checks.",
            ),
            (
                "Privacy policy and data safety form",
                "Needed for Play Console and App Store review.",
            ),
            ("Submit to App Store review", "Release notes, review account and demo video."),
            ("Submit to Google Play review", "Staged rollout at 10% first."),
        ],
    ),
    (
        "Marketing Campaign Q1",
        "Plan and run the Q1 multi-channel campaign across email, social and paid.",
        [1, 2],
        [
            ("Define campaign goals and KPIs", "Leads, CAC and revenue targets per channel."),
            ("Audience segmentation", "Three personas based on product usage data."),
            ("Write email nurture sequence", "Five emails over three weeks with clear CTAs."),
            ("Design social media creatives", "Square, story and landscape formats."),
            ("Set up LinkedIn ad campaign", "Lead-gen forms and a 2k monthly budget."),
            (
                "Launch landing page for webinar",
                "Registration form, countdown and calendar invite.",
            ),
            ("Record product demo video", "Two-minute walkthrough with captions."),
            ("Influencer outreach list", "20 creators with contact and rate information."),
            ("Weekly performance report template", "Dashboard plus a short written summary."),
            ("Negotiate sponsorship with newsletter", "Two placements, discounted bundle."),
            ("Retargeting audience setup", "Pixel events, 30-day window and exclusions."),
            ("Press release draft", "Announcement angle, quotes and boilerplate."),
        ],
    ),
    (
        "Backend API Migration",
        "Move the monolith endpoints to a modular FastAPI service with zero downtime.",
        [0, 2],
        [
            ("Inventory legacy endpoints", "List routes, consumers and traffic per endpoint."),
            ("Design new resource schema", "Pydantic models and a consistent error envelope."),
            ("Set up Alembic migrations", "Baseline revision from the production schema."),
            (
                "Implement JWT authentication",
                "Short-lived access token with rotating refresh tokens.",
            ),
            ("Port projects and tasks endpoints", "Keep response shapes backwards compatible."),
            ("Add PBAC authorization layer", "Policy file driven, tested for every action."),
            ("Write contract tests against legacy API", "Record and replay 200 production calls."),
            ("Load test the new service", "Target 500 rps with p95 below 150ms."),
            (
                "Add structured logging and request ids",
                "JSON logs with correlation across services.",
            ),
            ("Set up blue/green deployment", "Traffic shift with instant rollback."),
            ("Database index review", "Cover the hot queries and drop unused indexes."),
            ("Write migration runbook", "Step-by-step plan with owners and rollback criteria."),
            ("Decommission legacy endpoints", "After two weeks with zero traffic."),
        ],
    ),
    (
        "Customer Support Portal",
        "Self-service portal with ticketing, knowledge base and live chat.",
        [0, 1, 2],
        [
            ("Collect top 30 support questions", "Group by theme and measure ticket volume."),
            ("Design ticket submission form", "Smart category detection and file uploads."),
            ("Build knowledge base search", "Typo-tolerant search with highlighted snippets."),
            ("Ticket status page for customers", "Timeline of updates with email notifications."),
            ("Integrate live chat widget", "Business hours, offline form and chat transcripts."),
            ("Agent dashboard with SLA timers", "Colour-coded queues and breach warnings."),
            ("Canned responses library", "Shared templates with variables."),
            ("Customer satisfaction survey", "One-click CSAT after ticket resolution."),
            ("Role-based access for agents", "Agent, lead and admin permissions."),
            ("Write 20 help-centre articles", "Screenshots, short videos and clear titles."),
            ("Escalation workflow to engineering", "Link tickets to bug reports with status sync."),
            ("Multi-language support", "Auto-detect and route to the right team."),
            ("Pilot with 50 customers", "Gather feedback and fix the top issues."),
            ("Public launch announcement", "Email, in-app banner and changelog entry."),
            ("Monthly support analytics review", "Volume, first response time and CSAT trends."),
        ],
    ),
    (
        "Data Analytics Dashboard",
        "Internal dashboard for product and revenue metrics with scheduled reports.",
        [1, 2],
        [
            ("Define metric dictionary", "Single source of truth for DAU, MRR and churn."),
            ("Set up data warehouse tables", "Daily snapshots with partitioning by month."),
            ("Build ETL job for events", "Idempotent loads with retries and alerts."),
            ("Revenue overview dashboard", "MRR, ARR, expansion and contraction."),
            ("Cohort retention chart", "Weekly cohorts with heatmap colouring."),
            ("Funnel conversion view", "Sign-up to activation to paid conversion."),
            ("Add date range and segment filters", "Persist selections in the URL."),
            ("Export to CSV and PDF", "Respect active filters and show a generated-at footer."),
            ("Scheduled weekly email report", "Send to leadership every Monday at 9am."),
            ("Row-level access control", "Regional managers see only their region."),
            ("Data quality monitors", "Row count, null rate and freshness checks."),
            ("Dashboard performance tuning", "Pre-aggregate slow queries to under 2 seconds."),
            ("User training session", "Recorded 30-minute walkthrough and FAQ."),
        ],
    ),
    (
        "Office Relocation",
        "Move the team to the new office with minimal disruption.",
        [0, 2],
        [
            ("Finalise lease and move-in date", "Sign agreement and confirm access dates."),
            ("Floor plan and seating layout", "Teams, quiet zones and meeting rooms."),
            ("Order furniture and monitors", "Standing desks, chairs and 40 monitors."),
            ("Network and Wi-Fi installation", "Fibre line, access points and a guest network."),
            (
                "Notify clients and vendors of new address",
                "Email plus website and invoice updates.",
            ),
            ("Packing plan for each department", "Labels, colours and a priority list."),
            ("Book movers and insurance", "Quotes from three vendors, choose by price and cover."),
            ("Set up security and badge access", "Visitor flow and out-of-hours rules."),
            ("Plan the opening day event", "Catering, welcome kits and a short tour."),
            ("Update emergency exits and first-aid plan", "Fire drill scheduled in week one."),
            ("Cancel old office utilities", "Time with handover to avoid double billing."),
        ],
    ),
]

# Mix of statuses; rotated per project so every project has a different set.
STATUS_PATTERN = [0, 0, 1, 2, 0, 1, 2, 0, 1, 0, 2, 1, 0, 2, 1]
PRIORITY_PATTERN = [2, 1, 0, 1, 2, 1, 0, 2, 1, 0, 1]
DUE_OFFSETS = [2, 5, 9, 13, 18, 24, 30, 3, 7, 11, 16, 21, 27, 36, 45]


class Api:
    def __init__(self, base_url: str):
        self.base = base_url.rstrip("/")
        self.token: str | None = None

    def call(self, method: str, path: str, body: dict | None = None, ok=(200, 201, 204)):
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(
            self.base + path, data=data, method=method, headers=headers
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.loads(response.read() or b"null")
                status = response.status
        except urllib.error.HTTPError as error:
            payload = json.loads(error.read() or b"null")
            status = error.code
        if status not in ok:
            message = payload.get("message") if isinstance(payload, dict) else payload
            raise RuntimeError(f"{method} {path} -> {status}: {message}")
        return status, (payload or {}).get("data") if isinstance(payload, dict) else None


def sign_in(api: Api, account: dict) -> dict:
    """Register (if needed) and log in; returns the user."""
    status, _ = api.call("POST", "/api/auth/register", account, ok=(201, 409))
    print(f"  {'created' if status == 201 else 'exists '}  {account['email']}")
    _, data = api.call(
        "POST", "/api/auth/login", {"email": account["email"], "password": account["password"]}
    )
    api.token = data["access_token"]
    return data["user"]


def due_date(offset_days: int) -> str:
    day = datetime.now(UTC).date() + timedelta(days=offset_days)
    return f"{day.isoformat()}T17:00:00Z"


def seed(base_url: str) -> None:
    api = Api(base_url)
    print("Accounts")
    team = []
    for teammate in TEAMMATES:
        team.append(sign_in(api, teammate))
    owner = sign_in(api, OWNER)

    _, existing = api.call("GET", "/api/projects")
    existing_names = {
        p["name"] for p in (existing["items"] if isinstance(existing, dict) else existing)
    }

    print("Projects")
    total_tasks = 0
    for p_index, (name, description, teammate_indexes, tasks) in enumerate(PROJECTS):
        if name in existing_names:
            print(f"  skipped  {name} (already exists)")
            continue
        _, project = api.call("POST", "/api/projects", {"name": name, "description": description})
        members = [owner]
        for t_index in teammate_indexes:
            api.call(
                "POST",
                f"/api/projects/{project['id']}/members",
                {"email": TEAMMATES[t_index]["email"]},
            )
            members.append(team[t_index])

        counts = {s: 0 for s in STATUSES}
        for t_index, (title, text) in enumerate(tasks):
            status = STATUSES[STATUS_PATTERN[(t_index + p_index * 3) % len(STATUS_PATTERN)]]
            priority = PRIORITIES[PRIORITY_PATTERN[(t_index * 2 + p_index) % len(PRIORITY_PATTERN)]]
            # every 5th open task stays unassigned; completed tasks always need an assignee
            slot = (t_index + p_index) % (len(members) + 1)
            assignee = members[slot - 1] if slot > 0 else None
            if status == "Completed" and assignee is None:
                assignee = members[0]
            body = {
                "title": title,
                "description": text,
                "priority": priority,
                "assignee_id": assignee["id"] if assignee else None,
                "due_date": due_date(DUE_OFFSETS[(t_index + p_index * 2) % len(DUE_OFFSETS)]),
            }
            _, task = api.call("POST", f"/api/projects/{project['id']}/tasks", body)
            if status != "Todo":
                api.call("PATCH", f"/api/tasks/{task['id']}", {"status": status})
            counts[status] += 1
        total_tasks += len(tasks)
        summary = ", ".join(f"{counts[s]} {s}" for s in STATUSES)
        print(f"  created  {name}: {len(tasks)} tasks ({summary}), {len(members)} members")

    print(f"\nDone. {total_tasks} tasks created.")
    print(f"Sign in with {OWNER['email']} / {OWNER['password']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default="http://localhost:8000")
    args = parser.parse_args()
    try:
        seed(args.base_url)
    except (RuntimeError, urllib.error.URLError) as error:
        sys.exit(f"Seeding failed: {error}")
