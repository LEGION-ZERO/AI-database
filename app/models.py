from pydantic import BaseModel, Field
from typing import Optional


class DatabaseConfigCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=64, description="配置名称")
    db_type: str = Field(..., description="数据库类型: mysql, postgresql, sqlite")
    host: Optional[str] = Field(None, description="主机地址 (sqlite 可空)")
    port: Optional[int] = Field(None, description="端口 (sqlite 可空)")
    user: Optional[str] = Field(None, description="用户名 (sqlite 可空)")
    password: Optional[str] = Field(None, description="密码")
    database: str = Field(..., min_length=1, description="数据库名 / SQLite 文件路径")


class DatabaseConfigResponse(BaseModel):
    id: int
    name: str
    db_type: str
    host: Optional[str] = None
    port: Optional[int] = None
    user: Optional[str] = None
    password: Optional[str] = None  # 返回时可为脱敏
    database: str

    class Config:
        from_attributes = True


class ChatRequest(BaseModel):
    config_id: int = Field(..., description="使用的数据库配置 ID")
    message: str = Field(..., min_length=1, description="用户消息")
    history: Optional[list[dict]] = Field(default_factory=list, description="对话历史（可选）")
