from __future__ import annotations

import json
import sqlite3

import pytest

from conftest import (
    ORIGIN,
    admin_session,
    audit_events,
    create_team,
    create_user,
    db_execute,
    db_one,
    db_rows,
    db_scalar,
    invite_and_accept,
    new_client,
    user_session,
)
from ophion_api.db import connect


def challenge_payload(**overrides) -> dict:
    payload = {
        "title": "Supply Chain Trust Review",
        "summary": "Assess trust boundaries in a software supply chain scenario.",
        "description": "Review evidence from a simulated build pipeline and identify where trust decisions fail.",
        "specialization_id": "spec-pentest",
        "difficulty": "foundation",
        "estimated_minutes": 30,
        "lab_requirement": "No lab required",
        "objectives": ["Map trust boundaries in the pipeline"],
        "evidence_requirements": ["A short trust-boundary analysis"],
        "skills": ["skill-pt-recon"],
    }
    payload.update(overrides)
    return payload


def assessment_payload(**overrides) -> dict:
    payload = {
        "title": "Secure SDLC Knowledge Check",
        "summary": "Validate judgement on secure build and review practices.",
        "description": "A short server-scored check covering trust boundaries and remediation.",
        "specialization_id": "spec-appsec",
        "difficulty": "foundation",
        "duration_minutes": 10,
        "passing_score": 70,
    }
    payload.update(overrides)
    return payload


def question_payload(**overrides) -> dict:
    payload = {
        "prompt": "Which control most directly prevents unauthorized objects being read by another tenant?",
        "options": ["Longer identifiers", "Object-level authorization checks", "A second CAPTCHA", "HTTP instead of HTTPS"],
        "correct_index": 1,
        "explanation": "Server-side object-level authorization binds an object to the requester's tenant.",
        "skill_id": "skill-appsec-authz",
        "points": 2,
    }
    payload.update(overrides)
    return payload


def test_learner_is_denied_all_admin_routes(admin):
    team_id = admin.user["teams"][0]["team_id"]
    learner, profile, _ = invite_and_accept(admin, "lee@ophion.test", "learner", team_id, "Lee Learner")
    admin_id = admin.user["id"]
    learner_id = profile["id"]
    team_create = {"name": "Unauthorized Team"}

    denied_checks = [
        ("get", "/api/v1/admin/users", {}),
        ("get", "/api/v1/admin/audit", {}),
        ("get", "/api/v1/admin/audit/verify", {}),
        ("get", "/api/v1/admin/activity", {}),
        ("get", "/api/v1/admin/overview", {}),
        ("get", "/api/v1/admin/invitations", {}),
        ("get", "/api/v1/admin/teams", {}),
        ("get", "/api/v1/admin/challenges", {}),
        ("get", "/api/v1/admin/assessments", {}),
        ("get", "/api/v1/admin/labs", {}),
        ("post", "/api/v1/admin/challenges", {"json": challenge_payload()}),
        ("post", "/api/v1/admin/assessments", {"json": assessment_payload()}),
        ("post", "/api/v1/admin/labs", {"json": {"slug": "rogue-lab", "name": "Rogue Lab", "description": "A lab that should never be created by a learner.", "target_class": "web_app", "status": "planned", "availability_note": "none", "isolation_summary": "isolated"}}),
        ("post", "/api/v1/admin/invitations", {"json": {"email": "someone@ophion.test", "platform_role": "security_admin", "team_id": team_id}}),
        ("post", "/api/v1/admin/teams", {"json": team_create}),
        ("patch", f"/api/v1/admin/users/{admin_id}", {"json": {"status": "suspended"}}),
        ("patch", f"/api/v1/admin/users/{learner_id}", {"json": {"platform_role": "security_admin"}}),
        ("post", f"/api/v1/admin/users/{admin_id}/revoke-sessions", {}),
        ("patch", "/api/v1/admin/labs/lab-web-range", {"json": {"status": "retired"}}),
    ]
    for method, url, kwargs in denied_checks:
        response = getattr(learner, method)(url, **kwargs)
        assert response.status_code == 403, f"{method.upper()} {url} -> {response.status_code} {response.text}"
        body = response.json()
        assert body["code"] == "forbidden"
        assert body["status"] == 403

    # Self-escalation attempts through profile endpoints are structurally impossible.
    assert learner.patch("/api/v1/me/profile", json={"platform_role": "security_admin"}).status_code == 422
    assert db_one("SELECT platform_role, status FROM users WHERE id = ?", (learner_id,)) == {"platform_role": "learner", "status": "active"}
    assert db_one("SELECT id FROM audit_events WHERE event_type = 'admin.user_role_changed'") is None
    assert db_one("SELECT id FROM audit_events WHERE event_type = 'admin.team_created'") is None

    denials = [e for e in audit_events("authz.denied") if e["actor_id"] == learner_id]
    assert len(denials) >= len(denied_checks)
    first_meta = json.loads(denials[0]["metadata_json"])
    assert first_meta["role"] == "learner"
    assert first_meta["required_roles"]
    assert all(e["outcome"] == "denied" for e in denials)


def test_auditor_has_read_only_admin_access(admin):
    team_id = admin.user["teams"][0]["team_id"]
    auditor, profile, _ = invite_and_accept(admin, "aud@ophion.test", "auditor", team_id, "Audrey Auditor")
    auditor_id = profile["id"]

    for url in (
        "/api/v1/admin/overview",
        "/api/v1/admin/users",
        "/api/v1/admin/invitations",
        "/api/v1/admin/teams",
        "/api/v1/admin/audit",
        "/api/v1/admin/audit/verify",
        "/api/v1/admin/activity",
        "/api/v1/admin/challenges",
        "/api/v1/admin/assessments",
        "/api/v1/admin/labs",
    ):
        response = auditor.get(url)
        assert response.status_code == 200, f"GET {url} -> {response.status_code} {response.text}"

    denied = [
        ("post", "/api/v1/admin/challenges", {"json": challenge_payload()}),
        ("post", "/api/v1/admin/assessments", {"json": assessment_payload()}),
        ("post", "/api/v1/admin/invitations", {"json": {"email": "x@ophion.test", "platform_role": "learner", "team_id": team_id}}),
        ("post", "/api/v1/admin/teams", {"json": {"name": "Audit Team"}}),
        ("patch", f"/api/v1/admin/users/{auditor_id}", {"json": {"platform_role": "security_admin"}}),
        ("patch", f"/api/v1/admin/users/{auditor_id}", {"json": {"status": "suspended"}}),
        ("post", f"/api/v1/admin/users/{admin.user['id']}/revoke-sessions", {}),
        ("patch", "/api/v1/admin/labs/lab-web-range", {"json": {"status": "retired"}}),
        ("post", "/api/v1/admin/challenges/ch-pentest-pivot/publish", {}),
        ("post", "/api/v1/admin/challenges/ch-pentest-pivot/archive", {}),
        ("post", "/api/v1/admin/assessments/as-pentest/archive", {}),
    ]
    for method, url, kwargs in denied:
        response = getattr(auditor, method)(url, **kwargs)
        assert response.status_code == 403, f"{method.upper()} {url} -> {response.status_code}"

    assert db_scalar("SELECT platform_role FROM users WHERE id = ?", (auditor_id,)) == "auditor"
    assert db_scalar("SELECT status FROM challenges WHERE id = 'ch-pentest-pivot'") == "published"
    assert db_scalar("SELECT status FROM lab_environments WHERE id = 'lab-web-range'") == "planned"

    # The auditor role has no evidence access.
    learner, _, _ = invite_and_accept(admin, "owner@ophion.test", "learner", team_id, "Owner Learner")
    created = learner.post("/api/v1/evidence", json={"title": "Owner evidence", "summary": "A" * 40, "challenge_id": "ch-grc-access-review"})
    assert created.status_code == 201
    assert auditor.get(f"/api/v1/evidence/{created.json()['id']}").status_code == 404
    assert audit_events("evidence.access_denied")


def test_content_roles_separation_of_duties_and_immutability(admin):
    team_id = admin.user["teams"][0]["team_id"]
    author, author_profile, _ = invite_and_accept(admin, "author@ophion.test", "content_author", team_id, "Ari Author")
    approver, approver_profile, _ = invite_and_accept(admin, "approver@ophion.test", "content_approver", team_id, "Abe Approver")

    created = author.post("/api/v1/admin/challenges", json=challenge_payload())
    assert created.status_code == 201, created.text
    draft = created.json()
    assert draft["status"] == "draft"
    assert draft["created_by"] == author_profile["id"]
    assert draft["slug"] == "supply-chain-trust-review"
    assert draft["specialization"]["id"] == "spec-pentest"

    updated = author.patch(f"/api/v1/admin/challenges/{draft['id']}", json={"estimated_minutes": 45, "objectives": ["Map trust boundaries", "Identify one missing verification"]})
    assert updated.status_code == 200
    assert updated.json()["estimated_minutes"] == 45

    # Author cannot publish anything.
    assert author.post(f"/api/v1/admin/challenges/{draft['id']}/publish").status_code == 403
    # Approver cannot publish their own content.
    own = approver.post("/api/v1/admin/challenges", json=challenge_payload(title="Approver Own Draft"))
    assert own.status_code == 201
    self_publish = approver.post(f"/api/v1/admin/challenges/{own.json()['id']}/publish")
    assert self_publish.status_code == 403
    assert self_publish.json()["code"] == "forbidden"
    self_events = audit_events("content.self_publish_denied")
    assert len(self_events) == 1
    assert self_events[0]["actor_id"] == approver_profile["id"]
    assert self_events[0]["target_id"] == own.json()["id"]

    # Independent approver publishes the author's draft.
    published = approver.post(f"/api/v1/admin/challenges/{draft['id']}/publish")
    assert published.status_code == 200, published.text
    assert published.json()["status"] == "published"
    assert published.json()["published_by"] == approver_profile["id"]
    assert published.json()["published_at"]
    assert audit_events("challenge.published")

    # Published content is immutable for everyone.
    locked = author.patch(f"/api/v1/admin/challenges/{draft['id']}", json={"title": "Changed after publishing"})
    assert locked.status_code == 409
    assert locked.json()["code"] == "content_locked"
    assert approver.patch(f"/api/v1/admin/challenges/{draft['id']}", json={"title": "Also blocked"}).status_code == 409
    assert approver.post(f"/api/v1/admin/challenges/{draft['id']}/publish").status_code == 409

    # Security administrator can also approve other people's content, but never their own.
    admin_draft = admin.post("/api/v1/admin/challenges", json=challenge_payload(title="Admin Authored Draft")).json()
    admin_self = admin.post(f"/api/v1/admin/challenges/{admin_draft['id']}/publish")
    assert admin_self.status_code == 403
    assert admin_self.json()["code"] == "forbidden"
    assert any(e["target_id"] == admin_draft["id"] for e in audit_events("content.self_publish_denied"))
    admin_published = admin.post(f"/api/v1/admin/challenges/{own.json()['id']}/publish")
    assert admin_published.status_code == 200

    # New content becomes visible to learners only once published.
    learner = new_client()
    create_user("reader@ophion.test", "learner", team_id, "Rita Reader")
    learner.login("reader@ophion.test", "OphionLearner#2026")
    slugs = {c["slug"] for c in learner.get("/api/v1/challenges").json()["items"]}
    assert "supply-chain-trust-review" in slugs
    archived = approver.post(f"/api/v1/admin/challenges/{draft['id']}/archive")
    assert archived.status_code == 200
    assert archived.json()["status"] == "archived"
    assert learner.get("/api/v1/challenges/supply-chain-trust-review").status_code == 404
    assert approver.post(f"/api/v1/admin/challenges/{draft['id']}/publish").status_code == 409
    assert approver.post(f"/api/v1/admin/challenges/{draft['id']}/archive").status_code == 409


def test_challenge_authoring_validation(admin):
    team_id = admin.user["teams"][0]["team_id"]
    author, _, _ = invite_and_accept(admin, "author2@ophion.test", "content_author", team_id, "Val Validator")

    unknown_spec = author.post("/api/v1/admin/challenges", json=challenge_payload(specialization_id="spec-nope"))
    assert unknown_spec.status_code == 422
    assert unknown_spec.json()["errors"][0]["field"] == "specialization_id"

    wrong_skill = author.post("/api/v1/admin/challenges", json=challenge_payload(skills=["skill-soc-triage"]))
    assert wrong_skill.status_code == 422
    assert wrong_skill.json()["errors"][0]["field"] == "skills"

    no_objectives = author.post("/api/v1/admin/challenges", json=challenge_payload(objectives=[]))
    assert no_objectives.status_code == 422

    explicit_slug = author.post("/api/v1/admin/challenges", json=challenge_payload(slug="custom-slug"))
    assert explicit_slug.status_code == 201
    assert explicit_slug.json()["slug"] == "custom-slug"
    duplicate = author.post("/api/v1/admin/challenges", json=challenge_payload(slug="custom-slug"))
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "slug_conflict"

    # Unknown fields are rejected (clients cannot smuggle status or ownership).
    smuggled = author.post("/api/v1/admin/challenges", json={**challenge_payload(), "status": "published"})
    assert smuggled.status_code == 422
    assert smuggled.json()["code"] == "validation_error"
    assert any(e["field"] == "status" for e in smuggled.json()["errors"])
    smuggled_owner = author.post("/api/v1/admin/challenges", json={**challenge_payload(), "created_by": "someone-else"})
    assert smuggled_owner.status_code == 422

    # Auto-generated slugs stay unique.
    first = author.post("/api/v1/admin/challenges", json=challenge_payload(title="Duplicate Title"))
    second = author.post("/api/v1/admin/challenges", json=challenge_payload(title="Duplicate Title"))
    assert first.json()["slug"] == "duplicate-title"
    assert second.json()["slug"] == "duplicate-title-2"


def test_assessment_management_gates_and_immutability(admin):
    team_id = admin.user["teams"][0]["team_id"]
    create_user("second-admin@ophion.test", "security_admin", team_id, "Sofia Second")
    second_admin = user_session("second-admin@ophion.test")
    learner, _, _ = invite_and_accept(admin, "quiz@ophion.test", "learner", team_id, "Quinn Quiz")

    created = admin.post("/api/v1/admin/assessments", json=assessment_payload())
    assert created.status_code == 201, created.text
    draft = created.json()
    assert draft["status"] == "draft"
    assert draft["questions"] == []
    assessment_id = draft["id"]

    # Creator cannot approve their own assessment.
    own = admin.post(f"/api/v1/admin/assessments/{assessment_id}/publish")
    assert own.status_code == 403
    assert own.json()["code"] == "forbidden"
    assert audit_events("content.self_publish_denied")

    # A different approver still cannot publish an empty assessment.
    gate = second_admin.post(f"/api/v1/admin/assessments/{assessment_id}/publish")
    assert gate.status_code == 422
    assert gate.json()["code"] == "publication_gate_failed"
    assert gate.json()["errors"][0]["field"] == "questions"

    bad_index = admin.post(f"/api/v1/admin/assessments/{assessment_id}/questions", json=question_payload(correct_index=4))
    assert bad_index.status_code == 422
    bad_skill = admin.post(f"/api/v1/admin/assessments/{assessment_id}/questions", json=question_payload(skill_id="skill-soc-triage"))
    assert bad_skill.status_code == 422
    assert bad_skill.json()["errors"][0]["field"] == "skill_id"
    dup_options = admin.post(f"/api/v1/admin/assessments/{assessment_id}/questions", json=question_payload(options=["Same", "Same", "Other"]))
    assert dup_options.status_code == 422

    added = admin.post(f"/api/v1/admin/assessments/{assessment_id}/questions", json=question_payload())
    assert added.status_code == 201, added.text
    assert added.json()["question_count"] == 1
    assert added.json()["max_score"] == 2
    assert added.json()["questions"][0]["correct_index"] == 1
    question_id = added.json()["questions"][0]["id"]
    second_question = admin.post(f"/api/v1/admin/assessments/{assessment_id}/questions", json=question_payload(prompt="Which practice best verifies a fix addresses root cause?", options=["Retest the exploit", "Retest and add regression coverage", "Delete logs", "Rename the endpoint"], correct_index=1, points=1, skill_id="skill-appsec-remediation"))
    assert second_question.status_code == 201
    removed = admin.delete(f"/api/v1/admin/assessments/{assessment_id}/questions/{second_question.json()['questions'][1]['id']}")
    assert removed.status_code == 200
    assert removed.json()["question_count"] == 1

    published = second_admin.post(f"/api/v1/admin/assessments/{assessment_id}/publish")
    assert published.status_code == 200, published.text
    assert published.json()["status"] == "published"
    assert published.json()["published_by"] == second_admin.user["id"]
    assert audit_events("assessment.published")

    # Published assessments and their questions are immutable.
    assert admin.patch(f"/api/v1/admin/assessments/{assessment_id}", json={"title": "Edited after publish"}).status_code == 409
    assert admin.post(f"/api/v1/admin/assessments/{assessment_id}/questions", json=question_payload()).status_code == 409
    assert admin.delete(f"/api/v1/admin/assessments/{assessment_id}/questions/{question_id}").status_code == 409
    assert second_admin.post(f"/api/v1/admin/assessments/{assessment_id}/publish").status_code == 409

    # Learners see the assessment in the catalogue, never correct answers.
    listed = learner.get("/api/v1/assessments")
    match = next(a for a in listed.json()["items"] if a["slug"] == draft["slug"])
    assert match["question_count"] == 1
    assert "correct_index" not in json.dumps(match)
    detail = learner.get(f"/api/v1/assessments/{draft['slug']}")
    assert detail.status_code == 200
    assert "correct_index" not in detail.text
    assert "explanation" not in detail.text
    assert learner.get(f"/api/v1/admin/assessments/{assessment_id}").status_code == 403

    archived = second_admin.post(f"/api/v1/admin/assessments/{assessment_id}/archive")
    assert archived.status_code == 200
    assert archived.json()["status"] == "archived"
    slugs = {a["slug"] for a in learner.get("/api/v1/assessments").json()["items"]}
    assert draft["slug"] not in slugs
    assert learner.get(f"/api/v1/assessments/{draft['slug']}").status_code == 404
    assert learner.post(f"/api/v1/assessments/{draft['slug']}/attempts").status_code == 404
    assert second_admin.post(f"/api/v1/admin/assessments/{assessment_id}/publish").status_code == 409


def test_lab_registry_admin_permissions_and_honest_unavailability(admin):
    team_id = admin.user["teams"][0]["team_id"]
    operator = user_session("ops@ophion.test") if create_user("ops@ophion.test", "lab_operator", team_id, "Ola Operator") else None
    auditor, _, _ = invite_and_accept(admin, "lab-auditor@ophion.test", "auditor", team_id, "Lars Auditor")
    author, _, _ = invite_and_accept(admin, "lab-author@ophion.test", "content_author", team_id, "Lena Author")
    learner, _, _ = invite_and_accept(admin, "lab-learner@ophion.test", "learner", team_id, "Lou Learner")

    listing = admin.get("/api/v1/admin/labs")
    assert listing.status_code == 200
    assert listing.json()["total"] == 6
    assert listing.json()["range_connected"] is False
    assert all(item["launch_available"] is False for item in listing.json()["items"])

    operator_list = operator.get("/api/v1/admin/labs")
    assert operator_list.status_code == 200
    assert operator.patch("/api/v1/admin/labs/lab-web-range", json={"status": "retired"}).status_code == 403
    assert operator.post("/api/v1/admin/labs", json={"slug": "ops-lab", "name": "Ops Lab", "description": "A lab blueprint created by a lab operator which should be denied.", "target_class": "web_app", "status": "planned", "availability_note": "not connected", "isolation_summary": "isolated"}).status_code == 403
    assert auditor.get("/api/v1/admin/labs").status_code == 200
    assert auditor.patch("/api/v1/admin/labs/lab-web-range", json={"status": "retired"}).status_code == 403
    assert author.get("/api/v1/admin/labs").status_code == 403
    assert learner.get("/api/v1/admin/labs").status_code == 403

    created = admin.post(
        "/api/v1/admin/labs",
        json={
            "slug": "llm-app-range",
            "name": "LLM Application Range",
            "description": "Planned isolated range for prompt-injection exercises with no provider credentials.",
            "target_class": "llm_app",
            "specialization_id": "spec-appsec",
            "status": "draft",
            "availability_note": "Planned only; no runtime is provisioned.",
            "estimated_cpu": 2,
            "estimated_ram_mb": 2048,
            "estimated_storage_gb": 10,
            "isolation_summary": "Isolated per-attempt microVM with simulated model endpoints only.",
        },
    )
    assert created.status_code == 201, created.text
    lab_id = created.json()["id"]
    assert created.json()["launch_available"] is False
    duplicate = admin.post(
        "/api/v1/admin/labs",
        json={
            "slug": "llm-app-range",
            "name": "Duplicate Slug Lab",
            "description": "A second blueprint that reuses an existing slug and must be rejected.",
            "target_class": "llm_app",
            "status": "planned",
            "availability_note": "Planned only.",
            "isolation_summary": "Isolated per-attempt.",
        },
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "slug_conflict"

    # Draft blueprints are hidden from learners.
    hidden_slugs = {lab["slug"] for lab in learner.get("/api/v1/labs").json()["items"]}
    assert "llm-app-range" not in hidden_slugs

    updated = admin.patch(f"/api/v1/admin/labs/{lab_id}", json={"status": "planned", "estimated_ram_mb": 4096})
    assert updated.status_code == 200
    assert updated.json()["status"] == "planned"
    assert updated.json()["estimated_ram_mb"] == 4096
    assert updated.json()["launch_available"] is False
    lab_events = audit_events("lab.updated")
    assert json.loads(lab_events[-1]["metadata_json"]) == {"fields": ["estimated_ram_mb", "status"], "new_status": "planned", "old_status": "draft"}

    visible = learner.get("/api/v1/labs")
    assert visible.status_code == 200
    assert visible.json()["range_connected"] is False
    assert "llm-app-range" in {lab["slug"] for lab in visible.json()["items"]}
    assert all(lab["launch_available"] is False for lab in visible.json()["items"])
    assert "detail" in visible.json()

    bad_status = admin.patch(f"/api/v1/admin/labs/{lab_id}", json={"status": "live"})
    assert bad_status.status_code == 422
    assert admin.patch(f"/api/v1/admin/labs/{lab_id}", json={"status": "retired"}).status_code == 200
    learner_view = learner.get("/api/v1/labs").json()["items"]
    retired = next(lab for lab in learner_view if lab["id"] == lab_id)
    assert retired["status"] == "retired"
    assert retired["launch_available"] is False
    # There is no launch or execution endpoint for lab blueprints anywhere in the API.
    for method, url in (("post", "/api/v1/labs"), ("post", f"/api/v1/labs/{lab_id}/launch"), ("post", f"/api/v1/labs/{lab_id}/start")):
        response = getattr(learner, method)(url)
        assert response.status_code in (404, 405)


def test_audit_log_is_paginated_filterable_append_only_and_tamper_evident(admin):
    team_id = admin.user["teams"][0]["team_id"]
    invite_and_accept(admin, "chain@ophion.test", "learner", team_id, "Chandra Chain")

    verify = admin.get("/api/v1/admin/audit/verify")
    assert verify.status_code == 200
    assert verify.json()["valid"] is True
    assert verify.json()["events"] >= 4

    page = admin.get("/api/v1/admin/audit?limit=3&offset=0")
    assert page.status_code == 200
    body = page.json()
    assert len(body["items"]) == 3
    assert body["total"] >= 4
    ids = [item["id"] for item in body["items"]]
    assert ids == sorted(ids, reverse=True)
    assert all("token_hash" not in json.dumps(item) for item in body["items"])

    filtered = admin.get("/api/v1/admin/audit?event_type=auth.&outcome=success")
    assert filtered.status_code == 200
    assert filtered.json()["items"]
    assert all(item["event_type"].startswith("auth.") and item["outcome"] == "success" for item in filtered.json()["items"])
    assert admin.get("/api/v1/admin/audit?outcome=bogus").status_code == 422
    assert admin.get("/api/v1/admin/audit?event_type=DROP%20TABLE").status_code == 422

    activity = admin.get("/api/v1/admin/activity?limit=50")
    assert activity.status_code == 200
    events = [a["event_type"] for a in activity.json()["items"]]
    assert "auth.invitation_accepted" in events
    assert all(not e.startswith("auth.session_rejected") for e in events)

    # Database-level append-only enforcement.
    with pytest.raises(sqlite3.DatabaseError):
        db_execute("UPDATE audit_events SET outcome = 'success' WHERE id = 1")
    with pytest.raises(sqlite3.DatabaseError):
        db_execute("DELETE FROM audit_events WHERE id = 1")

    # Tampering with sufficient privilege (dropping the trigger) breaks the hash chain.
    conn = connect()
    try:
        conn.execute("DROP TRIGGER audit_events_no_update")
        conn.execute("UPDATE audit_events SET outcome = 'denied' WHERE id = 1")
        conn.commit()
    finally:
        conn.close()
    broken = admin.get("/api/v1/admin/audit/verify").json()
    assert broken["valid"] is False
    assert broken["first_broken_id"] == 1


def test_audit_never_contains_secrets(admin):
    team_id = admin.user["teams"][0]["team_id"]
    invite = admin.post("/api/v1/admin/invitations", json={"email": "secret@ophion.test", "platform_role": "learner", "team_id": team_id})
    token = (lambda p: p.split("token=", 1)[1].split("&", 1)[0] if "token=" in p else p.rsplit("/", 1)[-1])(invite.json()["invite_path"])
    password = "VeryConfidential#2026"
    invitee = new_client()
    assert invitee.post("/api/v1/auth/accept-invitation", json={"token": token, "full_name": "Sec Ret", "password": password}).status_code == 200
    session_cookie = invitee.session_cookie
    csrf_cookie = invitee.csrf_cookie
    dump = json.dumps(db_rows("SELECT * FROM audit_events"))
    assert token not in dump
    assert password not in dump
    assert session_cookie not in dump
    assert csrf_cookie not in dump
    statuses = db_rows("SELECT event_type, outcome FROM audit_events ORDER BY id")
    assert any(e["event_type"] == "auth.invitation_accepted" and e["outcome"] == "success" for e in statuses)


def test_cross_user_access_is_denied_and_audited(admin):
    team_id = admin.user["teams"][0]["team_id"]
    alice, alice_profile, _ = invite_and_accept(admin, "alice@ophion.test", "learner", team_id, "Alice Alpha")
    bob, bob_profile, _ = invite_and_accept(admin, "bob@ophion.test", "learner", team_id, "Bob Bravo")

    # Evidence ownership.
    draft = alice.post("/api/v1/evidence", json={"title": "Alice private draft", "summary": "Sensitive narrative " * 4, "challenge_id": "ch-grc-access-review"})
    assert draft.status_code == 201
    evidence_id = draft.json()["id"]
    upload = alice.post(f"/api/v1/evidence/{evidence_id}/files", files={"file": ("notes.txt", b"alice-only-evidence", "text/plain")})
    assert upload.status_code == 201

    assert bob.get(f"/api/v1/evidence/{evidence_id}").status_code == 404
    assert bob.patch(f"/api/v1/evidence/{evidence_id}", json={"title": "Bob was here"}).status_code == 404
    assert bob.delete(f"/api/v1/evidence/{evidence_id}").status_code == 404
    assert bob.post(f"/api/v1/evidence/{evidence_id}/submit").status_code == 404
    assert bob.post(f"/api/v1/evidence/{evidence_id}/files", files={"file": ("bob.txt", b"bob", "text/plain")}).status_code == 404
    assert bob.delete(f"/api/v1/evidence/{evidence_id}/files/{upload.json()['id']}").status_code == 404
    assert bob.get("/api/v1/evidence").json()["total"] == 0
    assert alice.get(f"/api/v1/evidence/{evidence_id}").json()["title"] == "Alice private draft"
    assert db_scalar("SELECT title FROM evidence_submissions WHERE id = ?", (evidence_id,)) == "Alice private draft"
    assert len(audit_events("evidence.access_denied")) >= 6

    # Assessment attempts ownership.
    start = alice.post("/api/v1/assessments/cloud-security-foundations/attempts")
    assert start.status_code == 200
    attempt_id = start.json()["attempt"]["id"]
    assert bob.get(f"/api/v1/assessment-attempts/{attempt_id}").status_code == 404
    assert bob.post(f"/api/v1/assessment-attempts/{attempt_id}/submit", json={"answers": {}}).status_code == 404
    denied_attempts = audit_events("assessment.attempt_access_denied")
    assert len(denied_attempts) == 2
    assert all(e["actor_id"] == bob_profile["id"] and e["outcome"] == "denied" for e in denied_attempts)

    # Notifications ownership.
    alice_notification = alice.get("/api/v1/notifications").json()["items"][0]["id"]
    assert bob.post(f"/api/v1/notifications/{alice_notification}/read").status_code == 404
    assert alice.get("/api/v1/notifications").json()["unread_count"] == 1

    # Career path enrollment is per-user.
    assert alice.post("/api/v1/career-paths/cloud-security-engineer/enroll").status_code == 200
    assert bob.get("/api/v1/me/overview").json()["my_stats"]["paths_followed"] == 0
    assert alice.get("/api/v1/me/overview").json()["my_stats"]["paths_followed"] == 1

    # Team directory shares profiles only when visibility allows it.
    assert bob.get("/api/v1/auth/me").status_code == 200
    assert alice.patch("/api/v1/me/profile", json={"profile_visibility": "private", "headline": "Private headline"}).status_code == 200
    directory = bob.get("/api/v1/team").json()
    alice_entry = next(m for m in directory["teams"][0]["members"] if m["id"] == alice_profile["id"])
    assert alice_entry["profile_shared_with_team"] is False
    assert alice_entry["headline"] == ""
    assert "email" not in alice_entry
    assert alice.patch("/api/v1/me/profile", json={"profile_visibility": "team"}).status_code == 200
    directory = bob.get("/api/v1/team").json()
    alice_entry = next(m for m in directory["teams"][0]["members"] if m["id"] == alice_profile["id"])
    assert alice_entry["profile_shared_with_team"] is True
    assert alice_entry["headline"] == "Private headline"
    assert "email" not in alice_entry


def test_user_role_team_management(admin):
    team_id = admin.user["teams"][0]["team_id"]
    learner, profile, _ = invite_and_accept(admin, "mira@ophion.test", "learner", team_id, "Mira Moves")
    learner_id = profile["id"]

    # Admin cannot change their own role/status/team.
    for body in ({"platform_role": "learner"}, {"status": "suspended"}, {"team_id": team_id}):
        response = admin.patch(f"/api/v1/admin/users/{admin.user['id']}", json=body)
        assert response.status_code == 403
        assert response.json()["code"] == "forbidden"
    assert admin.post(f"/api/v1/admin/users/{admin.user['id']}/revoke-sessions").status_code == 403
    assert admin.patch("/api/v1/admin/users/user-does-not-exist", json={"status": "suspended"}).status_code == 404
    assert admin.patch(f"/api/v1/admin/users/{learner_id}", json={}).status_code == 422
    assert admin.patch(f"/api/v1/admin/users/{learner_id}", json={"platform_role": "superuser"}).status_code == 422
    assert admin.patch(f"/api/v1/admin/users/{learner_id}", json={"platform_role": "learner"}).status_code == 200  # no-op allowed

    promoted = admin.patch(f"/api/v1/admin/users/{learner_id}", json={"platform_role": "content_author"})
    assert promoted.status_code == 200, promoted.text
    assert promoted.json()["changed"] == ["platform_role"]
    assert promoted.json()["sessions_revoked"] == 1
    assert promoted.json()["user"]["platform_role"] == "content_author"
    # The user's existing session was revoked by the privilege change.
    assert learner.get("/api/v1/auth/me").status_code == 401
    relogin = user_session("mira@ophion.test")
    assert relogin.get("/api/v1/auth/me").json()["permissions"]["content_write"] is True
    role_change_audit = audit_events("admin.user_role_changed")[-1]
    assert json.loads(role_change_audit["metadata_json"]) == {"old_role": "learner", "new_role": "content_author", "email": "mira@ophion.test"}
    notifications = relogin.get("/api/v1/notifications").json()["items"]
    assert any(n["title"] == "Your platform role changed" and n["kind"] == "security" for n in notifications)

    # Team management: create team, move user, audit.
    new_team = admin.post("/api/v1/admin/teams", json={"name": "Blue Team Practice", "description": "Detection and response upskilling"})
    assert new_team.status_code == 201, new_team.text
    new_team_id = new_team.json()["id"]
    assert new_team.json()["slug"] == "blue-team-practice"
    moved = admin.patch(f"/api/v1/admin/users/{learner_id}", json={"team_id": new_team_id})
    assert moved.status_code == 200
    assert moved.json()["user"]["teams"][0]["team_name"] == "Blue Team Practice"
    assert audit_events("admin.user_team_changed")
    bad_team = admin.patch(f"/api/v1/admin/users/{learner_id}", json={"team_id": "team-nope"})
    assert bad_team.status_code == 422

    # Explicit session revocation.
    user_client = user_session("mira@ophion.test")
    revoked = admin.post(f"/api/v1/admin/users/{learner_id}/revoke-sessions")
    assert revoked.status_code == 200
    assert revoked.json()["revoked"] >= 1
    assert user_client.get("/api/v1/auth/me").status_code == 401
    assert audit_events("admin.sessions_revoked")

    users = admin.get("/api/v1/admin/users?q=mira")
    assert users.status_code == 200
    entry = next(u for u in users.json()["items"] if u["id"] == learner_id)
    assert entry["platform_role"] == "content_author"
    assert entry["teams"][0]["team_id"] == new_team_id


def test_invitations_admin_listing_and_replacement(admin):
    team_id = admin.user["teams"][0]["team_id"]
    first = admin.post("/api/v1/admin/invitations", json={"email": "repeat@ophion.test", "platform_role": "learner", "team_id": team_id})
    second = admin.post("/api/v1/admin/invitations", json={"email": "repeat@ophion.test", "platform_role": "auditor", "team_id": team_id})
    assert first.status_code == 201 and second.status_code == 201
    listing = admin.get("/api/v1/admin/invitations").json()["items"]
    first_row = next(i for i in listing if i["id"] == first.json()["invitation"]["id"])
    second_row = next(i for i in listing if i["id"] == second.json()["invitation"]["id"])
    assert first_row["status"] == "revoked"
    assert second_row["status"] == "pending"
    assert "token_hash" not in json.dumps(listing)
    old_token = (lambda p: p.split("token=", 1)[1].split("&", 1)[0] if "token=" in p else p.rsplit("/", 1)[-1])(first.json()["invite_path"])
    assert new_client().get(f"/api/v1/auth/invitation/{old_token}").status_code == 404
    assert admin.post("/api/v1/admin/invitations", json={"email": "repeat@ophion.test", "platform_role": "learner", "team_id": "missing-team"}).status_code == 422
