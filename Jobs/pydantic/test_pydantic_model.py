from pathlib import Path
import pytest
from pydantic_model import Job, load_search


FIXTURE = Path("fixtures/search_sample.json")


@pytest.fixture(scope="module")
def response():
    return load_search(FIXTURE)


def test_fixture_parses(response):
    assert response.total > 0
    assert len(response.jobs) == 10


def test_required_fields_present(response):
    for job in response.jobs:
        assert isinstance(job, Job)
        assert job.id > 0
        assert job.title
        assert job.company.name is not None
        assert job.posted.tzinfo is not None  # ISO با Z باید timezone داشته باشد
        assert job.url.startswith("https://")


def test_company_id_zero_is_allowed(response):
    # شرکت با id=0 نباید خطا بدهد
    ids = [j.company.id for j in response.jobs]
    assert all(isinstance(i, int) for i in ids)


def test_optional_fields_have_defaults(response):
    # فیلدهایی که در بعضی آگهی‌ها نیستند باید مقدار پیش‌فرض داشته باشند
    for job in response.jobs:
        assert isinstance(job.urgent, bool)
        assert isinstance(job.remote, bool)


def test_salary_is_split_into_min_max(response):
    for job in response.jobs:
        if job.salary_million_toman:
            assert job.salary_min is not None
            assert job.salary_max is not None
            assert job.salary_min <= job.salary_max


def test_salary_parsing_examples():
    base = {
        "id": 1, "title": "t", "company": {"id": 1, "name": "c"},
        "city": "تهران", "province": "تهران", "posted": "2026-11-10T11:13:57Z",
        "days_left": 1, "url": "https://jobvision.ir/jobs/1",
    }
    assert Job(**base, salary_million_toman="60-80").salary_min == 60
    assert Job(**base, salary_million_toman="60-80").salary_max == 80
    assert Job(**base, salary_million_toman="50").salary_min == 50
    assert Job(**base, salary_million_toman=None).salary_min is None
    assert Job(**base, salary_million_toman="توافقی").salary_min is None


def test_header_is_stripped(tmp_path):
    p = tmp_path / "with_header.json"
    p.write_text(
        '--- Page 0 ---\n{"total": 0, "page": 1, "jobs": []}',
        encoding="utf-8",
    )
    assert load_search(p).total == 0