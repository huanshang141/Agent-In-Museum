import asyncio
import sys
from pathlib import Path

from sqlalchemy import select

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.database import async_session_maker  # noqa: E402
from app.models.document import Document  # noqa: E402
from app.models.exhibit import Exhibit  # noqa: E402
from app.services.rag import index_document  # noqa: E402

SAMPLE_EXHIBITS = [
    {
        "name": "四羊方尊",
        "hall": "青铜馆",
        "description": "商代晚期青铜礼器，器身四角各铸一只卷角羊，纹饰繁复，工艺精湛。",
        "content": (
            "四羊方尊出土于湖南宁乡，铸造于商代晚期。"
            "器物将方形器体与立体羊首巧妙结合，展现了高超的青铜铸造水平。"
            "它不仅是祭祀礼器，也体现了古代社会的礼制与审美。"
        ),
    },
    {
        "name": "唐三彩骆驼载乐俑",
        "hall": "陶瓷馆",
        "description": "唐代三彩明器，以骆驼驮载乐舞人物，生动反映丝绸之路文化交流。",
        "content": (
            "唐三彩骆驼载乐俑常见于唐代高等级墓葬。"
            "骆驼昂首嘶鸣，驼峰间乐伎演奏起舞，呈现出盛唐开放多元的社会风貌。"
            "其釉色以黄、绿、白为主，具有鲜明的装饰性与叙事性。"
        ),
    },
    {
        "name": "清明上河图",
        "hall": "书画馆",
        "description": "北宋风俗长卷，描绘汴京及汴河沿岸繁华景象，具有重要史料与艺术价值。",
        "content": (
            "《清明上河图》传为北宋画家张择端所作。"
            "画卷以散点透视展开城市与郊野空间，细致描绘市井百态、商贸往来与舟车交通。"
            "它既是杰出的绘画作品，也是研究宋代社会生活的重要图像文献。"
        ),
    },
]


async def init_data() -> None:
    async with async_session_maker() as db:
        for item in SAMPLE_EXHIBITS:
            result = await db.execute(select(Exhibit).where(Exhibit.name == item["name"]))
            exhibit = result.scalars().first()

            if exhibit is None:
                exhibit = Exhibit(
                    name=item["name"],
                    hall=item["hall"],
                    description=item["description"],
                )
                db.add(exhibit)
                await db.commit()
                await db.refresh(exhibit)
            else:
                exhibit.hall = item["hall"]
                exhibit.description = item["description"]
                await db.commit()

            doc_result = await db.execute(select(Document.id).where(Document.exhibit_id == exhibit.id).limit(1))
            has_indexed_doc = doc_result.scalars().first() is not None

            if not has_indexed_doc:
                await index_document(
                    db,
                    exhibit.id,
                    exhibit.description or "",
                    level=1,
                    parent_id=None,
                )


if __name__ == "__main__":
    asyncio.run(init_data())
