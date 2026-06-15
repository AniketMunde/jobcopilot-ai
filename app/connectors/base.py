from abc import ABC, abstractmethod
from app.models.schemas import JobPosting

class JobConnector(ABC):
    name: str

    @abstractmethod
    def search(self, query: str, locations: list[str], freshness_hours: int, max_results: int) -> list[JobPosting]:
        raise NotImplementedError
