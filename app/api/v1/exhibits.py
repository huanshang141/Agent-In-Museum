import uuid

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.deps import CurrentUser, DBSession
from app.models.exhibit import Exhibit
from app.schemas.exhibit import ExhibitCreate, ExhibitResponse

router = APIRouter(prefix="/exhibits", tags=["exhibits"])


@router.get("/", response_model=list[ExhibitResponse])
async def list_exhibits(
    db: DBSession,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
):
    result = await db.execute(select(Exhibit).order_by(Exhibit.created_at, Exhibit.id).offset(skip).limit(limit))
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
    try:
        await db.commit()
    except IntegrityError as err:
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid exhibit data") from err
    await db.refresh(exhibit)

    if exhibit.description:
        from app.services.rag import index_document

        await index_document(
            db,
            exhibit_id=exhibit.id,
            content=f"展品名称：{exhibit.name}\n展区：{exhibit.hall or '未知'}\n介绍：{exhibit.description}",
        )

    return exhibit
