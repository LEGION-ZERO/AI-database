from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from pathlib import Path

from app.routers import db_config, chat
from app.config import BASE_DIR

app = FastAPI(title="数据库智能体助手", description="基于 DeepSeek 的数据库增删改查助手")

app.include_router(db_config.router)
app.include_router(chat.router)

static_dir = Path(BASE_DIR) / "static"
static_dir.mkdir(exist_ok=True)

# 先注册根路径，避免被 static 覆盖
@app.get("/", response_class=HTMLResponse)
def index():
    """返回前端页面（直接返回 HTML 内容，避免浏览器当作附件下载）"""
    index_file = static_dir / "index.html"
    if index_file.is_file():
        html = index_file.read_text(encoding="utf-8")
        return HTMLResponse(html)
    return HTMLResponse("<h1>未找到 static/index.html</h1>", status_code=404)

app.mount("/static", StaticFiles(directory=str(static_dir.resolve())), name="static")
