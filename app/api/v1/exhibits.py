import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.core.deps import CurrentUser, DBSession
from app.models.exhibit import Exhibit
from app.schemas.exhibit import ExhibitCreate, ExhibitResponse

router = APIRouter(prefix="/exhibits", tags=["exhibits"])


@router.get("/", response_model=list[ExhibitResponse])
async def list_exhibits(db: DBSession, skip: int = 0, limit: int = 100):
    result = await db.execute(select(Exhibit).offset(skip).limit(limit))
    return result.scalars().all()


@router.get("/{exhibit_id}", response_model=ExhibitResponse)
async def get_exhibit(exhibit_id: uuid.UUID, db: DBSession):
    result = await db.execute(select(Exhibit).where(Exhibit.id == exhibit_id))
    exhibit = result.scalar_one_or_none()
    if not exhibit:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exhibit not found")
    return exhibit


@router.post("/", response_model=ExhibitResponse, status_code=status.HTTP_201_CREATED)
async def create_exhibit(exhibit_in: ExhibitCreate, db: DBSession, current_user: CurrentUser):
    exhibit = Exhibit(**exhibit_in.model_dump())
    db.add(exhibit)
    await db.commit()
    await db.refresh(exhibit)
    return exhibit
