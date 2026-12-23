"""Pagination commune des listes : limit, offset et total."""

from typing import Annotated

from fastapi import Depends, Query
from pydantic import BaseModel

MAX_PAGE_SIZE = 50


class Page[T](BaseModel):
    items: list[T]
    total: int
    limit: int
    offset: int


class PageQuery(BaseModel):
    limit: int
    offset: int


def read_page_query(
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = 20,
    offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
) -> PageQuery:
    return PageQuery(limit=limit, offset=offset)


Paging = Annotated[PageQuery, Depends(read_page_query)]
