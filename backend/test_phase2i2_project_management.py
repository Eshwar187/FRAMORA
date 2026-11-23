"""
Unit and Integration Tests for FRAMORA Phase 2I.2:
Workspace Project Management, Multi-User Isolation, and Lifecycle Operations.
"""

import pytest
import uuid
from fastapi import HTTPException
from db.session import transactional_session, get_session
from db.models import User, Project
from auth.service import AuthService
from db.schemas import ProjectCreateRequest, ProjectUpdateRequest
from main import (
    create_canonical_project,
    list_canonical_projects,
    get_canonical_project,
    update_canonical_project,
    delete_canonical_project,
    duplicate_canonical_project
)


@pytest.fixture
def user_a():
    unique = uuid.uuid4().hex[:8]
    email = f"creator_a_{unique}@studio.com"
    with transactional_session() as session:
        user = AuthService.register_user(
            session=session,
            email=email,
            password="StrongPassword123!",
            full_name=f"Creator A {unique}"
        )
        user_id = user.id
    session = get_session()
    user = session.get(User, user_id)
    return user


@pytest.fixture
def user_b():
    unique = uuid.uuid4().hex[:8]
    email = f"creator_b_{unique}@studio.com"
    with transactional_session() as session:
        user = AuthService.register_user(
            session=session,
            email=email,
            password="StrongPassword123!",
            full_name=f"Creator B {unique}"
        )
        user_id = user.id
    session = get_session()
    user = session.get(User, user_id)
    return user


def test_create_and_list_projects_for_user(user_a, user_b):
    """Verify that projects created by User A are visible only to User A."""
    # User A creates 2 projects
    req_a1 = ProjectCreateRequest(title="Project Alpha", width=1080, height=1920)
    proj_a1 = create_canonical_project(req_a1, current_user=user_a)

    req_a2 = ProjectCreateRequest(title="Project Beta", width=1080, height=1920)
    proj_a2 = create_canonical_project(req_a2, current_user=user_a)

    # User B creates 1 project
    req_b = ProjectCreateRequest(title="Project Gamma", width=1080, height=1920)
    proj_b = create_canonical_project(req_b, current_user=user_b)

    # User A lists projects -> should see Alpha and Beta, NOT Gamma
    list_a = list_canonical_projects(current_user=user_a)
    ids_a = [p.id for p in list_a]
    assert proj_a1.id in ids_a
    assert proj_a2.id in ids_a
    titles_a = [p.title for p in list_a]
    assert "Project Gamma" not in titles_a

    # User B lists projects -> should see Gamma, NOT Alpha or Beta
    list_b = list_canonical_projects(current_user=user_b)
    titles_b = [p.title for p in list_b]
    assert "Project Gamma" in titles_b
    assert "Project Alpha" not in titles_b
    assert "Project Beta" not in titles_b


def test_project_search_and_sorting(user_a):
    """Verify search and sorting parameters."""
    create_canonical_project(ProjectCreateRequest(title="Neon Cyberpunk Edit"), current_user=user_a)
    create_canonical_project(ProjectCreateRequest(title="Acoustic Melody Short"), current_user=user_a)
    create_canonical_project(ProjectCreateRequest(title="Neon Sunset Reel"), current_user=user_a)

    # Search for 'Neon'
    results = list_canonical_projects(search="Neon", current_user=user_a)
    assert len(results) >= 2
    for p in results:
        assert "Neon" in p.title

    # Sort by title ascending
    sorted_asc = list_canonical_projects(sort_by="title", sort_dir="asc", current_user=user_a)
    titles = [p.title for p in sorted_asc if "Melody" in p.title or "Neon" in p.title]
    assert titles == sorted(titles)


def test_rename_project(user_a, user_b):
    """Verify rename project works and prevents unauthorized user from renaming."""
    created = create_canonical_project(ProjectCreateRequest(title="Draft Title"), current_user=user_a)
    project_id = created.id

    # User B tries to rename User A's project -> should fail with 403 or 404
    with pytest.raises(HTTPException) as exc_info:
        update_canonical_project(
            project_id=project_id,
            req=ProjectUpdateRequest(title="Hacked Title"),
            current_user=user_b
        )
    assert exc_info.value.status_code in (403, 404)

    # User A renames own project -> should succeed
    renamed = update_canonical_project(
        project_id=project_id,
        req=ProjectUpdateRequest(title="Official Master Title"),
        current_user=user_a
    )
    assert renamed.title == "Official Master Title"


def test_duplicate_project(user_a, user_b):
    """Verify duplicate project creates a cloned copy and preserves user ownership."""
    created = create_canonical_project(ProjectCreateRequest(title="Master Promo"), current_user=user_a)
    project_id = created.id

    # User B cannot duplicate User A's project
    with pytest.raises(HTTPException) as exc_info:
        duplicate_canonical_project(project_id=project_id, current_user=user_b)
    assert exc_info.value.status_code in (403, 404)

    # User A duplicates own project
    cloned = duplicate_canonical_project(project_id=project_id, current_user=user_a)
    assert cloned.id != project_id
    assert "Copy" in cloned.title


def test_delete_project_soft_delete(user_a, user_b):
    """Verify soft deletion removes project from list and rejects unauthorized deletion."""
    created = create_canonical_project(ProjectCreateRequest(title="To Delete"), current_user=user_a)
    project_id = created.id

    # User B cannot delete User A's project
    with pytest.raises(HTTPException) as exc_info:
        delete_canonical_project(project_id=project_id, current_user=user_b)
    assert exc_info.value.status_code in (403, 404)

    # User A deletes own project
    res_del = delete_canonical_project(project_id=project_id, current_user=user_a)
    assert res_del["status"] == "deleted"

    # Project is no longer in User A's active list
    active_projects = list_canonical_projects(current_user=user_a)
    active_ids = [p.id for p in active_projects]
    assert project_id not in active_ids
