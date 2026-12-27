# jobs_model.py
import re
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict, model_validator

HEADER_RE = re.compile(r"^--- Page \d+ ---\s*")
RANGE_RE = re.compile(r"^\s*(\d+)\s*-\s*(\d+)\s*$")
SINGLE_RE = re.compile(r"^\s*(\d+)\s*$")


class Company(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int
    name: str


class Job(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int
    title: str
    company: Company
    city: str
    province: str
    region: str | None = None
    work_type: str | None = None
    seniority: str | None = None
    salary_million_toman: str | None = None
    experience_years: int | None = None
    urgent: bool = False
    remote: bool = False
    posted: datetime
    days_left: int
    url: str

    #salary_million_toman
    salary_min: int | None = None
    salary_max: int | None = None

    @model_validator(mode="after")
    def parse_salary(self):
        raw = self.salary_million_toman
        if not raw:
            return self
        m = RANGE_RE.match(raw)
        if m:
            self.salary_min, self.salary_max = int(m.group(1)), int(m.group(2))
            return self
        m = SINGLE_RE.match(raw)
        if m:
            self.salary_min = self.salary_max = int(m.group(1))
        #maybe has unusual format
        return self


class SearchResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    total: int
    page: int
    applied: dict = {}
    jobs: list[Job]


def load_search(path: str | Path) -> SearchResponse:
    """ remove the header(--- Page N ---) and return model """
    raw = Path(path).read_text(encoding="utf-8")
    raw = HEADER_RE.sub("", raw)
    return SearchResponse.model_validate_json(raw)