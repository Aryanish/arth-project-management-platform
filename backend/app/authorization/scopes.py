"""Query-level form of the project visibility policy.

List, search and dashboard endpoints cannot call `authorize()` once per row, so they
filter with these scopes instead. They express exactly the same rule as the
`project:view` / `task:view` policies: a user only sees projects they are a member of,
and only tasks that belong to those projects.
"""

import uuid

from sqlalchemy import Select, select

from app.models import ProjectMember


def visible_project_ids(user_id: uuid.UUID) -> Select:
    return select(ProjectMember.project_id).where(ProjectMember.user_id == user_id)
