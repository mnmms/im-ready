import re

import pytest

from app import rubric


@pytest.mark.parametrize("job", rubric.JOBS)
def test_each_job_has_a_versioned_rubric_with_5_complete_competencies(job):
    data = rubric.load(job)
    assert data["job"] == job
    assert re.fullmatch(r"v\d+", data["version"])
    assert data["scoring_rules"]
    assert len(data["competencies"]) == 5   # one competency per question, 5 questions per session
    for c in data["competencies"]:
        assert re.fullmatch(r"[a-z][a-z_]*", c["id"])
        assert c["name"] and c["definition"] and c["indicators"] and c["counter_indicators"]
        assert set(c["anchors"]) == {"1", "3", "5"} and all(c["anchors"].values())
        # weakness_tags.id is a stored key: "<competency_id>.<snake_case>", unique, with a label
        ids = [w["id"] for w in c["weaknesses"]]
        assert ids and len(ids) == len(set(ids)) and all(w["label"] for w in c["weaknesses"])
        assert all(re.fullmatch(rf"{c['id']}\.[a-z][a-z_]*", i) for i in ids)


def test_competency_ids_are_unique_across_jobs():
    # competencies.id is the primary key of the DB table for both jobs
    ids = [c["id"] for job in rubric.JOBS for c in rubric.load(job)["competencies"]]
    assert len(ids) == len(set(ids))


def test_lookup_by_id_and_unknown_values():
    assert rubric.competency("ai_engineer", "problem_solving")["name"] == "문제 정의·원인 분석"
    assert rubric.version("data_scientist") == "v1"
    with pytest.raises(KeyError):
        rubric.competency("ai_engineer", "business_impact")
    with pytest.raises(ValueError):
        rubric.load("backend_engineer")
