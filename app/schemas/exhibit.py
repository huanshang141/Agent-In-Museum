import uuid
from datetime import datetime

from pydantic import BaseModel


class ExhibitBase(BaseModel):
    name: str
    hall: str | None = None
    description: str | None = None


class ExhibitCreate(ExhibitBase):
    pass


class ExhibitResponse(ExhibitBase):
    id: uuid.UUID
    created_at: datetime

    model_config = {"from_attributes": True}
