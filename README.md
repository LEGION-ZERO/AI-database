# 数据库智能体助手

基于 **DeepSeek API** 与 **FastAPI** 的数据库智能体助手，支持在 Web 页面添加数据库配置，通过自然语言完成增删改查。

## 功能

- **数据库配置管理**：在 Web 页面添加、查看、删除 MySQL / PostgreSQL / SQLite 连接配置
- **自然语言转 SQL**：选择已配置的数据库后，用自然语言描述需求，由 DeepSeek 生成 SQL
- **自动执行与展示**：生成的 SQL 会在对应数据库上执行，并将结果展示在对话中

## 截图
<img width="1884" height="855" alt="image" src="https://github.com/user-attachments/assets/f2df85be-7fb7-4d83-a83f-479a37e489a7" />
<img width="1897" height="867" alt="image" src="https://github.com/user-attachments/assets/1f39ee6e-7996-4527-b9ea-9aba14a043d8" />


## 环境要求

- Python 3.10+
- DeepSeek API Key（[平台](https://platform.deepseek.com) 获取）

## 快速开始

### 1. 安装依赖

```bash
cd D:\project\AI-database
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env`，并填写 DeepSeek API Key：

```bash
copy .env.example .env
# 编辑 .env，设置 DEEPSEEK_API_KEY=你的密钥
```

### 3. 启动服务

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

浏览器访问：**http://localhost:8000**

### 4. 使用步骤

1. 在左侧「数据库配置」中填写连接信息并点击「添加」
2. 在下方选择刚添加的数据库
3. 在输入框中用自然语言描述需求，例如：
   - “查询所有用户”
   - “统计订单表里每个状态的数量”
   - “插入一条记录到 users 表，name 为张三，age 为 25”
4. 助手会生成 SQL、执行并返回结果

## 项目结构

```
AI-database/
├── app/
│   ├── main.py           # FastAPI 应用入口
│   ├── config.py         # 配置（API Key、路径等）
│   ├── models.py         # Pydantic 请求/响应模型
│   ├── db_config_store.py # 数据库配置的本地存储（SQLite）
│   ├── db_executor.py    # 连接并执行 SQL、获取表结构
│   ├── deepseek_service.py # 调用 DeepSeek、解析 SQL、执行
│   └── routers/
│       ├── db_config.py  # 配置 CRUD API
│       └── chat.py       # 对话 API
├── static/
│   └── index.html       # 前端页面
├── data/                 # 运行时生成，存放 config.db
├── requirements.txt
├── .env.example
└── README.md
```

## API 说明

- `GET/POST /api/db-config`：列出 / 添加数据库配置
- `GET/PUT/DELETE /api/db-config/{id}`：获取 / 更新 / 删除配置
- `POST /api/chat`：发送自然语言消息，返回助手回复与执行结果（body: `config_id`, `message`, `history`）

## 安全说明

- 执行 SQL 前会做简单黑名单（如禁止 `DROP DATABASE`、`TRUNCATE` 等），生产环境建议进一步限制权限与可执行语句类型
- 数据库密码保存在本地 `data/config.db` 中，请勿将 `data/` 提交到版本库
- `.env` 中的 API Key 不要提交到版本库

## 可选环境变量

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `DEEPSEEK_API_KEY` | DeepSeek API 密钥 | 必填 |
| `DEEPSEEK_BASE_URL` | API 基础 URL | `https://api.deepseek.com` |
| `DEEPSEEK_MODEL` | 模型名称 | `deepseek-chat` |


