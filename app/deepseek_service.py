"""调用 DeepSeek API，将用户自然语言转为 SQL 并返回回复"""
import re
import httpx
from typing import Optional
from app.config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL
from app.db_executor import get_schema_info, execute_sql

DEEPSEEK_CHAT_URL = f"{DEEPSEEK_BASE_URL}/v1/chat/completions"

SYSTEM_PROMPT = """你是一个数据库助手。用户会指定一个数据库，并给出自然语言问题或操作需求。
你需要根据提供的「数据库表结构」生成可执行的 SQL（仅单条），并可选地给出简短说明。

规则：
1. 只输出一条 SQL，不要写多条。
2. SQL 可以放在 markdown 代码块中，例如 ```sql ... ```，也可以直接写 SQL。
3. 若是查询类问题，优先生成 SELECT；若是增删改，生成对应的 INSERT/UPDATE/DELETE。
4. 表名、列名必须与提供的表结构完全一致（注意大小写）。
5. 不要执行或假设执行结果，只生成 SQL 和简短说明。
6. 若无法根据表结构完成需求，说明原因并给出建议。
7. **列长度**：生成 INSERT/UPDATE 时，必须严格遵守表中各列的类型与长度。例如 MySQL 的 UUID() 返回 36 个字符（含 4 个连字符）；若 id 列定义为 VARCHAR(32) 或 CHAR(32)，不能直接写 UUID()，应使用 REPLACE(UUID(), '-', '')（得到 32 位）或其它不超过该列最大长度的值。
8. 插入时若某列允许 NULL 且无默认值，可写 NULL；若为 NOT NULL 且无默认值，必须提供符合类型的值且不超过列定义长度。
"""


def _extract_sql(text: str) -> Optional[str]:
    """从模型回复中提取 SQL（优先取 ```sql ... ``` 块）"""
    if not text or not text.strip():
        return None
    # 匹配 ```sql ... ``` 或 ``` ... ```
    m = re.search(r"```(?:sql)?\s*([\s\S]*?)```", text, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    # 若没有代码块，尝试取第一行看起来像 SQL 的（以 SELECT/INSERT/UPDATE/DELETE/CREATE 开头）
    for line in text.strip().split("\n"):
        line = line.strip()
        if re.match(r"^(SELECT|INSERT|UPDATE|DELETE|CREATE|ALTER|SHOW|DESCRIBE|PRAGMA)\s", line, re.IGNORECASE):
            return line
    return None


async def chat_with_db(config_id: int, user_message: str, history: Optional[list[dict]] = None) -> dict:
    """
    根据用户消息与历史，调用 DeepSeek 生成 SQL，执行后返回助手回复。
    返回格式: { "reply": str, "sql": str | null, "result": list | null, "error": str | null, "steps": list }
    """
    steps = []

    if not DEEPSEEK_API_KEY:
        return {
            "reply": "未配置 DEEPSEEK_API_KEY，请在 .env 中设置。",
            "sql": None,
            "result": None,
            "error": "missing_api_key",
            "steps": [{"title": "检查配置", "status": "failed", "detail": "未配置 API Key"}],
        }

    # 步骤 1: 获取数据库表结构
    try:
        schema = get_schema_info(config_id)
        schema_preview = (schema[:200] + "…") if len(schema) > 200 else schema
        steps.append({"title": "获取数据库表结构", "status": "done", "detail": schema_preview or "（无表或为空）"})
    except Exception as e:
        steps.append({"title": "获取数据库表结构", "status": "failed", "detail": str(e)})
        return {"reply": f"获取表结构失败：{e}", "sql": None, "result": None, "error": str(e), "steps": steps}

    context = f"当前数据库表结构：\n{schema}\n\n用户需求：{user_message}"
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if history:
        for h in history:
            role = h.get("role", "user")
            content = h.get("content", "")
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": context})

    # 步骤 2: 调用 DeepSeek 生成 SQL
    content = ""
    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            resp = await client.post(
                DEEPSEEK_CHAT_URL,
                headers={
                    "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": DEEPSEEK_MODEL,
                    "messages": messages,
                    "temperature": 0.2,
                    "max_tokens": 2048,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            content = (data.get("choices") or [{}])[0].get("message", {}).get("content", "") or ""
            steps.append({"title": "调用 DeepSeek 生成 SQL", "status": "done", "detail": "已收到模型回复"})
        except httpx.HTTPStatusError as e:
            steps.append({"title": "调用 DeepSeek 生成 SQL", "status": "failed", "detail": str(e)})
            return {
                "reply": f"DeepSeek API 请求失败: {e.response.status_code}",
                "sql": None,
                "result": None,
                "error": str(e),
                "steps": steps,
            }
        except Exception as e:
            steps.append({"title": "调用 DeepSeek 生成 SQL", "status": "failed", "detail": str(e)})
            return {
                "reply": f"请求出错: {str(e)}",
                "sql": None,
                "result": None,
                "error": str(e),
                "steps": steps,
            }

    sql = _extract_sql(content)
    result = None
    exec_error = None
    executed = False

    # 步骤 3: 解析并执行 SQL
    if sql:
        steps.append({"title": "解析 SQL", "status": "done", "detail": sql})
        rows, exec_error = execute_sql(config_id, sql)
        executed = True
        if exec_error:
            steps.append({"title": "执行 SQL", "status": "failed", "detail": exec_error})
            reply = f"{content}\n\n⚠️ **已尝试执行 SQL，但执行失败：** {exec_error}"
        else:
            result = rows if rows is not None else []
            steps.append({"title": "执行 SQL", "status": "done", "detail": f"影响/返回 {len(result)} 条记录"})
            reply = content
            reply += f"\n\n✅ **已执行查询**，共 **{len(result)}** 条记录。"
            if len(result) > 0:
                reply += "\n\n结果见下方表格。"
            else:
                reply += "（无数据）"
    else:
        steps.append({"title": "解析 SQL", "status": "failed", "detail": "未能从回复中解析出 SQL"})
        reply = content

    return {
        "reply": reply,
        "sql": sql,
        "result": result,
        "error": exec_error,
        "executed": executed,
        "steps": steps,
    }


def _format_result(rows: list[dict], max_rows: int = 50) -> str:
    if not rows:
        return "（无数据）"
    lines = []
    for i, r in enumerate(rows[:max_rows]):
        lines.append(str(dict(r)))
    if len(rows) > max_rows:
        lines.append(f"... 仅显示前 {max_rows} 条，共 {len(rows)} 条")
    return "\n".join(lines)
