"""Provider contract for normalized job search pages."""
from dataclasses import dataclass
from typing import Protocol
from schemas import NormalizedJob

@dataclass
class Page:
    jobs: list[NormalizedJob]
    cursor: str | None = None

class JobProvider(Protocol):
    def search(self, query: str, country: str, freshness: str = "all",
               cursor: str | None = None, workplace: str | None = None,
               employment: str | None = None) -> Page: ...
