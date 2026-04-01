from fastapi import APIRouter

import app.api.v1.auth as auth
import app.api.v1.chat as chat
import app.api.v1.debug as debug
import app.api.v1.exhibits as exhibits

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(exhibits.router)
api_router.include_router(chat.router)
api_router.include_router(debug.router)
