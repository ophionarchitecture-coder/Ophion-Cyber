from __future__ import annotations

import json

from conftest import (
    audit_events,
    db_one,
    db_rows,
    invite_and_accept,
    new_client,
    user_session,
)

PENTEST_SLUG = "penetration-testing-foundations"
PENTEST_ANSWERS = {"as-pentest-q1": 1, "as-pentest-q2": 1, "as-pentest-q3": 2}
PENTEST_WRONG = {"as-pentest-q1": 0, "as-pentest-q2": 0, "as-pentest-q3": 0}


def test_learner_assessment_catalogue_never_leaks_answers(admin):
    team_id = admin.user["teams"][0]["team_id"]
    learner, _, _ = invite_and_accept(admin, "quiz-taker@ophion.test", "learner", team_id, "Quinn Taker")

    listing = learner.get("/api/v1/assessments")
    assert listing.status_code == 200
    body = listing.json()
    assert body["total"] == 8
    dump = json.dumps(body)
    assert "correct_index" not in dump
    assert "explanation" not in dump
    assert "skill_id" not in dump
    first = body["items"][0]
    assert first["question_count"] == 3
    assert first["max_score"] == 3
    assert first["my_attempts"] == {"total": 0, "submitted": 0, "has_in_progress": False, "passed_ever": False, "best_percent": None}

    filtered = learner.get("/api/v1/assessments?specialization=application-security&difficulty=foundation")
    assert filtered.status_code == 200
    assert [a["slug"] for a in filtered.json()["items"]] == ["application-security-foundations"]

    detail = learner.get(f"/api/v1/assessments/{PENTEST_SLUG}")
    assert detail.status_code == 200
    assert detail.json()["active_attempt_id"] is None
    assert detail.json()["attempts"] == []
    assert "correct_index" not in detail.text
    assert "explanation" not in detail.text
    assert "as-pentest-q1" not in detail.text

    hidden = learner.get("/api/v1/assessments/not-a-real-assessment")
    assert hidden.status_code == 404
    assert hidden.json()["code"] == "not_found"
    assert learner.post("/api/v1/assessments/not-a-real-assessment/attempts").status_code == 404


def test_attempt_start_is_idempotent_and_hides_answer_key(admin):
    team_id = admin.user["teams"][0]["team_id"]
    learner, profile, _ = invite_and_accept(admin, "starter@ophion.test", "learner", team_id, "Stella Starter")

    first = learner.post(f"/api/v1/assessments/{PENTEST_SLUG}/attempts")
    assert first.status_code == 200, first.text
    data = first.json()
    assert data["created"] is True
    attempt = data["attempt"]
    assert attempt["status"] == "in_progress"
    assert attempt["passed"] is None
    assert attempt["percent"] is None
    assert attempt["score"] is None
    assert attempt["question_count"] == 3
    assert len(attempt["questions"]) == 3
    assert "correct_index" not in json.dumps(attempt)
    assert "explanation" not in json.dumps(attempt)
    assert "results" not in json.dumps(attempt)
    assert attempt["assessment"]["slug"] == PENTEST_SLUG
    assert attempt["assessment"]["specialization_accent"]
    question = attempt["questions"][0]
    assert set(question) == {"id", "order_index", "prompt", "options", "points", "skill_id", "skill_name"}
    assert len(question["options"]) >= 2

    second = learner.post(f"/api/v1/assessments/{PENTEST_SLUG}/attempts")
    assert second.status_code == 200
    assert second.json()["created"] is False
    assert second.json()["attempt"]["id"] == attempt["id"]
    assert db_one("SELECT COUNT(*) AS c FROM assessment_attempts WHERE user_id = ?", (profile["id"],))["c"] == 1

    detail = learner.get(f"/api/v1/assessments/{PENTEST_SLUG}").json()
    assert detail["active_attempt_id"] == attempt["id"]
    assert len(detail["attempts"]) == 1
    assert "correct_index" not in json.dumps(detail)

    fetched = learner.get(f"/api/v1/assessment-attempts/{attempt['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == attempt["id"]
    assert "correct_index" not in fetched.text
    assert audit_events("assessment.attempt_started")
    assert db_one("SELECT status FROM assessment_attempts WHERE id = ?", (attempt["id"],))["status"] == "in_progress"


def test_submit_validates_answers_server_side(admin):
    team_id = admin.user["teams"][0]["team_id"]
    learner, _, _ = invite_and_accept(admin, "validator@ophion.test", "learner", team_id, "Val Validator")
    attempt = learner.post(f"/api/v1/assessments/{PENTEST_SLUG}/attempts").json()["attempt"]
    url = f"/api/v1/assessment-attempts/{attempt['id']}/submit"

    missing = learner.post(url, json={"answers": {"as-pentest-q1": 1}})
    assert missing.status_code == 422
    assert missing.json()["code"] == "validation_error"
    fields = {e["field"] for e in missing.json()["errors"]}
    assert {"answers.as-pentest-q2", "answers.as-pentest-q3"} <= fields

    mixed = learner.post(
        url,
        json={"answers": {"as-pentest-q1": 9, "as-pentest-q2": 1, "as-pentest-q3": 2, "as-unknown-q9": 0}},
    )
    assert mixed.status_code == 422
    error_map = {e["field"]: e["code"] for e in mixed.json()["errors"]}
    assert error_map["answers.as-pentest-q1"] == "out_of_range"
    assert error_map["answers.as-unknown-q9"] == "unknown_question"

    negative = learner.post(url, json={"answers": {"as-pentest-q1": -1, "as-pentest-q2": 1, "as-pentest-q3": 2}})
    assert negative.status_code == 422
    assert negative.json()["code"] == "validation_error"

    # Clients cannot smuggle scores or grading fields.
    smuggled = learner.post(url, json={"answers": PENTEST_ANSWERS, "score": 3, "passed": True})
    assert smuggled.status_code == 422
    assert smuggled.json()["errors"][0]["field"] == "score"

    # Nothing was graded or stored by any rejected request.
    row = db_one("SELECT status, score, results_json FROM assessment_attempts WHERE id = ?", (attempt["id"],))
    assert row["status"] == "in_progress"
    assert row["score"] is None
    assert row["results_json"] in (None, "{}", "")
    assert not audit_events("assessment.submitted")
    still_open = learner.get(f"/api/v1/assessment-attempts/{attempt['id']}").json()
    assert still_open["status"] == "in_progress"


def test_submission_grades_on_server_is_immutable_and_creates_second_attempt_option(admin):
    team_id = admin.user["teams"][0]["team_id"]
    learner, profile, _ = invite_and_accept(admin, "grader@ophion.test", "learner", team_id, "Gail Grader")

    attempt = learner.post(f"/api/v1/assessments/{PENTEST_SLUG}/attempts").json()["attempt"]
    attempt_id = attempt["id"]

    failed = learner.post(f"/api/v1/assessment-attempts/{attempt_id}/submit", json={"answers": PENTEST_WRONG})
    assert failed.status_code == 200, failed.text
    result = failed.json()
    assert result["status"] == "submitted"
    assert result["score"] == 0
    assert result["max_score"] == 3
    assert result["percent"] == 0
    assert result["passed"] is False
    assert result["grade"] == "not_yet"
    assert result["submitted_at"]
    assert all(q["correct"] is False and q["points_awarded"] == 0 for q in result["questions"])
    assert [q["correct_index"] for q in result["questions"]] == [1, 1, 2]
    assert all(q["explanation"] for q in result["questions"])
    skill_map = {s["skill_id"]: s for s in result["skills"]}
    assert skill_map["skill-pt-exploit"] == {"skill_id": "skill-pt-exploit", "skill_name": "Exploitation & Validation", "earned_points": 0, "max_points": 2, "correct_questions": 0, "question_count": 2}
    assert skill_map["skill-pt-recon"]["question_count"] == 1

    # Submitted attempts are immutable: resubmission and edits are rejected.
    resubmit = learner.post(f"/api/v1/assessment-attempts/{attempt_id}/submit", json={"answers": PENTEST_ANSWERS})
    assert resubmit.status_code == 409
    assert resubmit.json()["code"] == "attempt_locked"
    unchanged = db_one("SELECT score, max_score, passed, answers_json FROM assessment_attempts WHERE id = ?", (attempt_id,))
    assert unchanged["score"] == 0 and unchanged["passed"] == 0
    assert json.loads(unchanged["answers_json"]) == PENTEST_WRONG
    assert learner.get(f"/api/v1/assessment-attempts/{attempt_id}").json()["score"] == 0

    # The learner can start a fresh attempt; the prior result is preserved.
    second = learner.post(f"/api/v1/assessments/{PENTEST_SLUG}/attempts")
    assert second.status_code == 200
    assert second.json()["created"] is True
    second_id = second.json()["attempt"]["id"]
    assert second_id != attempt_id
    assert "correct_index" not in json.dumps(second.json())

    passed = learner.post(f"/api/v1/assessment-attempts/{second_id}/submit", json={"answers": PENTEST_ANSWERS})
    assert passed.status_code == 200, passed.text
    good = passed.json()
    assert good["score"] == 3
    assert good["max_score"] == 3
    assert good["percent"] == 100
    assert good["passed"] is True
    assert good["grade"] == "passed"
    assert all(q["correct"] and q["points_awarded"] == q["max_points"] for q in good["questions"])
    skill_map = {s["skill_id"]: s for s in good["skills"]}
    assert skill_map["skill-pt-exploit"]["earned_points"] == 2
    assert skill_map["skill-pt-exploit"]["correct_questions"] == 2
    assert skill_map["skill-pt-recon"]["earned_points"] == 1

    # Both attempts listed; best is tracked.
    summary = learner.get("/api/v1/assessments").json()["items"]
    pentest = next(a for a in summary if a["slug"] == PENTEST_SLUG)
    assert pentest["my_attempts"] == {"total": 2, "submitted": 2, "has_in_progress": False, "passed_ever": True, "best_percent": 100}

    # Results endpoint and audit trail.
    results = learner.get("/api/v1/me/results")
    assert results.status_code == 200
    body = results.json()
    assert body["total"] == 2
    assert body["summary"] == {"submitted": 2, "passed": 1, "in_progress": 0}
    passed_ids = {r["id"] for r in body["items"] if r["passed"]}
    assert passed_ids == {second_id}

    submitted_events = audit_events("assessment.submitted")
    assert len(submitted_events) == 2
    last_meta = json.loads(submitted_events[-1]["metadata_json"])
    assert last_meta == {"attempt_id": second_id, "score": 3, "max_score": 3, "passed": True}

    notifications = learner.get("/api/v1/notifications").json()["items"]
    titles = [n["title"] for n in notifications]
    assert "Assessment submitted: Penetration Testing Foundations" in titles
    assert any(n["kind"] == "success" for n in notifications)

    # A different learner sees none of these attempts and cannot read them.
    other, _, _ = invite_and_accept(admin, "other-taker@ophion.test", "learner", team_id, "Owen Other")
    assert other.get("/api/v1/assessment-attempts/%s" % second_id).status_code == 404
    other_view = other.get(f"/api/v1/assessments/{PENTEST_SLUG}").json()
    assert other_view["attempts"] == []
    assert other.get("/api/v1/me/results").json()["total"] == 0
    other_submit = other.post(f"/api/v1/assessment-attempts/{second_id}/submit", json={"answers": PENTEST_ANSWERS})
    assert other_submit.status_code == 404
    assert db_one("SELECT score FROM assessment_attempts WHERE id = ?", (second_id,))["score"] == 3
    denied = audit_events("assessment.attempt_access_denied")
    assert len(denied) == 2
    assert all(e["actor_id"] != profile["id"] and e["outcome"] == "denied" for e in denied)


def test_archiving_makes_attempts_and_assessment_unreachable(admin):
    team_id = admin.user["teams"][0]["team_id"]
    create_user_id = invite_and_accept(admin, "archiver@ophion.test", "content_author", team_id, "Ari Archiver")[1]["id"]
    approver, _, _ = invite_and_accept(admin, "approver-arch@ophion.test", "content_approver", team_id, "Abe Approver")
    learner, _, _ = invite_and_accept(admin, "late@ophion.test", "learner", team_id, "Lena Late")

    created = admin.post(
        "/api/v1/admin/assessments",
        json={
            "title": "Temporary Knowledge Check",
            "summary": "Short-lived knowledge check for a lifecycle test.",
            "description": "This assessment is created, populated, published, taken, and archived in one test.",
            "specialization_id": "spec-appsec",
            "difficulty": "foundation",
        },
    )
    assert created.status_code == 201
    assessment_id = created.json()["id"]
    slug = created.json()["slug"]
    added = admin.post(
        f"/api/v1/admin/assessments/{assessment_id}/questions",
        json={
            "prompt": "Which practice keeps secrets out of source control?",
            "options": ["Commit encrypted secrets", "Use a secret manager with short-lived credentials", "Email secrets to the team", "Hard-code in CI logs"],
            "correct_index": 1,
            "explanation": "Short-lived credentials from a secret manager avoid long-lived secrets in source and CI.",
            "skill_id": "skill-appsec-remediation",
            "points": 3,
        },
    )
    assert added.status_code == 201
    published = approver.post(f"/api/v1/admin/assessments/{assessment_id}/publish")
    assert published.status_code == 200
    question_id = published.json()["questions"][0]["id"]
    assert create_user_id  # author drafted by admin; approver is a distinct user

    # Partial score still passes at 70 threshold because it is all-or-nothing on the single question.
    started = learner.post(f"/api/v1/assessments/{slug}/attempts")
    assert started.status_code == 200
    attempt_id = started.json()["attempt"]["id"]
    submitted = learner.post(f"/api/v1/assessment-attempts/{attempt_id}/submit", json={"answers": {question_id: 0}})
    assert submitted.status_code == 200
    assert submitted.json()["score"] == 0
    assert submitted.json()["max_score"] == 3
    assert submitted.json()["passed"] is False

    archived = approver.post(f"/api/v1/admin/assessments/{assessment_id}/archive")
    assert archived.status_code == 200
    assert learner.get(f"/api/v1/assessments/{slug}").status_code == 404
    late_attempt = learner.get(f"/api/v1/assessment-attempts/{attempt_id}")
    assert late_attempt.status_code == 404
    reason = json.loads(audit_events("assessment.attempt_access_denied")[-1]["metadata_json"])["reason"]
    assert reason == "assessment_not_published"
    # Archived attempt still shows in results history, so the learner record is intact.
    assert learner.get("/api/v1/me/results").json()["total"] == 1


def test_overview_reflects_progress_and_skills_after_pass(admin):
    team_id = admin.user["teams"][0]["team_id"]
    learner, profile, _ = invite_and_accept(admin, "progress@ophion.test", "learner", team_id, "Priya Progress")
    assert learner.patch("/api/v1/me/profile", json={"specialization_id": "spec-pentest"}).status_code == 200

    before = learner.get("/api/v1/me/overview").json()
    assert before["my_stats"]["assessments_submitted"] == 0
    assert before["my_stats"]["skills_proficient"] == 0
    assert any(a["kind"] == "assessment" for a in before["next_actions"])
    assert any(a["kind"] == "challenge" for a in before["next_actions"])
    assert any(a["kind"] == "career_path" for a in before["next_actions"])
    assert before["system_status"]["cyber_range"]["status"] == "not_connected"
    assert before["system_status"]["evaluation_engine"]["status"] == "not_connected"
    assert before["system_status"]["ai"]["status"] == "disabled"

    attempt = learner.post(f"/api/v1/assessments/{PENTEST_SLUG}/attempts").json()["attempt"]
    in_progress_overview = learner.get("/api/v1/me/overview").json()
    assert in_progress_overview["my_stats"]["assessments_in_progress"] == 1
    assert in_progress_overview["in_progress_attempts"][0]["id"] == attempt["id"]

    learner.post(f"/api/v1/assessment-attempts/{attempt['id']}/submit", json={"answers": PENTEST_ANSWERS})
    after = learner.get("/api/v1/me/overview").json()
    assert after["my_stats"]["assessments_submitted"] == 1
    assert after["my_stats"]["assessments_passed"] == 1
    assert after["my_stats"]["assessments_in_progress"] == 0
    assert after["my_stats"]["skills_proficient"] == 2
    assert after["recent_results"][0]["percent"] == 100
    assert after["recent_results"][0]["passed"] is True
    assessment_actions = [a for a in after["next_actions"] if a["kind"] == "assessment"]
    assert assessment_actions == []  # the only pentest assessment is passed

    skills = learner.get("/api/v1/me/skills")
    assert skills.status_code == 200
    payload = skills.json()
    assert payload["attempts_considered"] == 1
    assert payload["summary"]["proficient"] == 2
    by_id = {s["id"]: s for s in payload["skills"]}
    assert by_id["skill-pt-exploit"]["status"] == "proficient"
    assert by_id["skill-pt-exploit"]["knowledge_check"]["percent"] == 100
    assert by_id["skill-pt-exploit"]["practical_evidence"]["evaluation_status"] == "none"
    assert by_id["skill-soc-triage"]["status"] == "not_assessed"
    assert len(payload["skills"]) == 16
    assert "evaluation engine" in payload["disclaimer"]
    assert db_rows("SELECT id FROM assessment_attempts WHERE user_id = ?", (profile["id"],))[0]["id"] == attempt["id"]


def test_public_catalog_and_career_paths(anon, admin):
    for path in ("/api/v1/specializations", "/api/v1/career-paths", "/api/v1/challenges", "/api/v1/challenges/broken-object-authorization-api"):
        unauth = anon.get(path)
        assert unauth.status_code == 200, path

    assert anon.get("/api/v1/career-paths/penetration-tester").status_code == 200
    assert anon.get("/api/v1/career-paths/nope").status_code == 404

    paths = anon.get("/api/v1/career-paths").json()
    assert paths["total"] == 8
    slugs = {p["slug"] for p in paths["items"]}
    assert "penetration-tester" in slugs and "soc-analyst" in slugs
    for item in paths["items"]:
        assert item["enrollment"] is None  # anonymous: no progress leaked
        assert item["progress"]["assessments_total"] >= 1
        assert item["challenge_count"] >= 1
        assert item["stage_count"] >= 3
        assert item["skill_count"] >= 2

    detail = anon.get("/api/v1/career-paths/soc-analyst").json()
    assert detail["specialization"]["slug"] == "blue-team-soc"
    assert detail["enrollment"] is None
    assert [a["slug"] for a in detail["assessments"]] == ["soc-triage-foundations"]
    assert all("correct_index" not in json.dumps(a) for a in detail["assessments"])
    assert detail["challenges"][0]["slug"] == "suspicious-powershell-triage"

    filtered = anon.get("/api/v1/career-paths?specialization=cloud-security").json()
    assert [p["slug"] for p in filtered["items"]] == ["cloud-security-engineer"]


def test_career_path_enrollment_is_per_user_and_idempotent(admin):
    team_id = admin.user["teams"][0]["team_id"]
    learner, _, _ = invite_and_accept(admin, "enrol@ophion.test", "learner", team_id, "Enzo Enrol")

    enrolled = learner.post("/api/v1/career-paths/application-security-engineer/enroll")
    assert enrolled.status_code == 200
    assert enrolled.json()["enrollment"]["enrolled"] is True
    enrolled_at = enrolled.json()["enrollment"]["enrolled_at"]
    assert learner.post("/api/v1/career-paths/application-security-engineer/enroll").json()["enrollment"]["enrolled_at"] == enrolled_at
    assert len(audit_events("career_path.enrolled")) == 1

    listed = learner.get("/api/v1/career-paths").json()["items"]
    appsec = next(p for p in listed if p["slug"] == "application-security-engineer")
    assert appsec["enrollment"]["enrolled"] is True
    assert appsec["progress"]["percent"] == 0
    overview = learner.get("/api/v1/me/overview").json()
    assert [p["slug"] for p in overview["enrolled_paths"]] == ["application-security-engineer"]

    unenrolled = learner.delete("/api/v1/career-paths/application-security-engineer/enroll")
    assert unenrolled.status_code == 200
    assert unenrolled.json()["enrollment"]["enrolled"] is False
    assert learner.delete("/api/v1/career-paths/application-security-engineer/enroll").status_code == 200
    assert len(audit_events("career_path.unenrolled")) == 1

    assert new_client().post("/api/v1/career-paths/application-security-engineer/enroll").status_code in (401, 403)
    anon = new_client()
    anon.client.get("/api/v1/auth/csrf")
    assert anon.client.post(
        "/api/v1/career-paths/application-security-engineer/enroll",
        headers={"Origin": "http://localhost:3000", "X-CSRF-Token": anon.csrf_cookie or ""},
    ).status_code == 401


def test_challenge_filters_and_honest_lab_availability(anon, admin):
    all_challenges = anon.get("/api/v1/challenges").json()
    assert all_challenges["total"] == 8
    for item in all_challenges["items"]:
        assert item["practical_lab"]["available"] is False
        assert "not connected" in item["practical_lab"]["note"]
        assert item["skills_detail"]

    spec_filtered = anon.get("/api/v1/challenges?specialization=industrial-ot-security").json()
    assert [c["slug"] for c in spec_filtered["items"]] == ["modbus-segment-anomaly"]
    search = anon.get("/api/v1/challenges?q=ransomware").json()
    assert [c["slug"] for c in search["items"]] == ["ransomware-timeline-reconstruction"]
    assert anon.get("/api/v1/challenges?difficulty=bogus").status_code == 422
    assert anon.get("/api/v1/challenges?difficulty=foundation").status_code == 200

    detail = anon.get("/api/v1/challenges/broken-object-authorization-api").json()
    assert detail["practical_lab"]["available"] is False
    assert detail["practical_lab"]["connected"] is False
    assert all(b["status"] == "planned" for b in detail["practical_lab"]["blueprints"])
    assert detail["objectives"] and detail["evidence_requirements"]
    assert len(detail["related_assessments"]) == 1
    assert detail["my_evidence"] == []
    assert "correct_index" not in json.dumps(detail["related_assessments"])

    # Learner labs catalogue: all blueprints report unavailable, never launchable.
    team_id = admin.user["teams"][0]["team_id"]
    learner, _, _ = invite_and_accept(admin, "labview@ophion.test", "learner", team_id, "Lara Labview")
    labs = learner.get("/api/v1/labs")
    assert labs.status_code == 200
    body = labs.json()
    assert body["total"] == 6
    assert body["range_connected"] is False
    assert all(lab["launch_available"] is False for lab in body["items"])
    assert all(lab["range_connected"] is False for lab in body["items"])
    assert all(lab["status"] == "planned" for lab in body["items"])
    # No lab blueprint ever leaks admin-only fields.
    assert all("created_by" not in lab for lab in body["items"])
    assert new_client().get("/api/v1/labs").status_code == 401
