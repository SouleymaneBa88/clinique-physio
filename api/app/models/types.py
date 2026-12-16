"""Types de colonnes communs à plusieurs tables."""

import uuid
from datetime import datetime
from typing import Annotated

from sqlalchemy import DateTime, ForeignKey, Uuid, func, text
from sqlalchemy.orm import mapped_column

UuidPk = Annotated[
    uuid.UUID, mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))
]
UserFk = Annotated[uuid.UUID, mapped_column(ForeignKey("users.id"))]
Timestamp = Annotated[datetime, mapped_column(DateTime(timezone=True))]
CreatedAt = Annotated[datetime, mapped_column(DateTime(timezone=True), server_default=func.now())]
