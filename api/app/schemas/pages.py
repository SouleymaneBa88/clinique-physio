"""Pagination commune des listes : limit, offset et total."""

from typing import Annotated

from fastapi import Depends, Query
from pydantic import BaseModel

MAX_PAGE_SIZE = 50


class Page[T](BaseModel):
    """Page de résultats : éléments, total, taille de page et décalage. Aucune route ne renvoie
    une liste sans borne (ENF-07).
    """

    items: list[T]
    total: int
    limit: int
    offset: int


class PageQuery(BaseModel):
    """Paramètres de pagination lus dans l'adresse."""

    limit: int
    offset: int


def read_page_query(
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = 20,
    offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
) -> PageQuery:
    """Dépendance de route : lit limit (au plus MAX_PAGE_SIZE) et offset."""
    return PageQuery(limit=limit, offset=offset)


Paging = Annotated[PageQuery, Depends(read_page_query)]
