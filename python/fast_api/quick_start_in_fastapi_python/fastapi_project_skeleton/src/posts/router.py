# fastapi_project_skeleton/src/routers/posts_router.py

"""Роуты домена posts — шаблон для любого другого домена: скопировать папку, переименовать."""

from fastapi import APIRouter
from sqlalchemy import select

from src.database import DbSession
from src.posts.models import Post
from src.posts.schemas import PostCreate, PostRead

router = APIRouter(prefix="/posts", tags=["posts"])


@router.get("/", response_model=list[PostRead])
async def list_posts(db: DbSession):
    result = await db.execute(select(Post).order_by(Post.id))
    return result.scalars().all()


@router.post("/", response_model=PostRead)
async def create_post(payload: PostCreate, db: DbSession):
    post = Post(title=payload.title)
    db.add(post)
    await db.flush()   # отправить INSERT в базу, чтобы получить сгенерированные id/created_at
    await db.refresh(post)  # подтянуть их обратно в объект
    return post