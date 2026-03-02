from fastapi import APIRouter, HTTPException
from app.models import DatabaseConfigCreate, DatabaseConfigResponse
from app import db_config_store

router = APIRouter(prefix="/api/db-config", tags=["数据库配置"])


@router.get("", response_model=list[DatabaseConfigResponse])
def list_db_configs():
    configs = db_config_store.list_configs()
    return [DatabaseConfigResponse(**c) for c in configs]


@router.get("/{config_id}", response_model=DatabaseConfigResponse)
def get_db_config(config_id: int):
    cfg = db_config_store.get_config(config_id)
    if not cfg:
        raise HTTPException(status_code=404, detail="配置不存在")
    return DatabaseConfigResponse(**cfg)


@router.post("", status_code=201)
def create_db_config(body: DatabaseConfigCreate):
    try:
        pk = db_config_store.add_config(
            name=body.name,
            db_type=body.db_type.strip().lower(),
            host=body.host or None,
            port=body.port,
            user=body.user or None,
            password=body.password or None,
            database=body.database.strip(),
        )
        return {"id": pk, "message": "已添加"}
    except Exception as e:
        if "UNIQUE" in str(e) or "unique" in str(e).lower():
            raise HTTPException(status_code=400, detail="配置名称已存在")
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/{config_id}")
def update_db_config(config_id: int, body: DatabaseConfigCreate):
    existing = db_config_store.get_config(config_id)
    if not existing:
        raise HTTPException(status_code=404, detail="配置不存在")
    # 密码为空表示不修改，保留原密码
    password = body.password if (body.password is not None and body.password.strip()) else existing.get("password")
    ok = db_config_store.update_config(
        config_id,
        name=body.name,
        db_type=body.db_type.strip().lower(),
        host=body.host or None,
        port=body.port,
        user=body.user or None,
        password=password,
        database=body.database.strip(),
    )
    if not ok:
        raise HTTPException(status_code=404, detail="配置不存在")
    return {"message": "已更新"}


@router.delete("/{config_id}")
def delete_db_config(config_id: int):
    ok = db_config_store.delete_config(config_id)
    if not ok:
        raise HTTPException(status_code=404, detail="配置不存在")
    return {"message": "已删除"}
