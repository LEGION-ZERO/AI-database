from fastapi import APIRouter, HTTPException
from app.models import ChatRequest
from app import db_config_store
from app.deepseek_service import chat_with_db

router = APIRouter(prefix="/api/chat", tags=["对话助手"])


@router.post("")
async def chat(body: ChatRequest):
    cfg = db_config_store.get_config(body.config_id)
    if not cfg:
        raise HTTPException(status_code=404, detail="数据库配置不存在")
    result = await chat_with_db(
        config_id=body.config_id,
        user_message=body.message,
        history=body.history,
    )
    return result
