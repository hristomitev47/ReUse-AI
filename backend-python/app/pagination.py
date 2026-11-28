"""Еднаква пагинация: ?page=&limit= (limit е ограничен до 50) и обвивка items/total/page/pages/has_next."""
from dataclasses import dataclass
from typing import Generic, TypeVar

from pydantic import BaseModel

MAX_LIMIT = 50
DEFAULT_LIMIT = 20
_MAX_PAGE = 1_000_000  # пази OFFSET в границите на PostgreSQL

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    limit: int
    pages: int
    has_next: bool


@dataclass(frozen=True)
class PageParams:
    page: int
    limit: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.limit


def page_params(page: int = 1, limit: int = DEFAULT_LIMIT) -> PageParams:
    return PageParams(page=max(1, min(page, _MAX_PAGE)), limit=max(1, min(limit, MAX_LIMIT)))


def page_dict(items: list, total: int, params: PageParams) -> dict:
    pages = (total + params.limit - 1) // params.limit
    return {"items": items, "total": total, "page": params.page, "limit": params.limit, "pages": pages, "has_next": params.page < pages}
