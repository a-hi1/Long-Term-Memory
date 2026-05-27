# Long-Term Memory AI Assistant

企业级 AI SaaS 应用，专注于持久化记忆、结构化召回、用户画像和工作连续性。

## Tech Stack

### Frontend
- Next.js 15 (App Router)
- TypeScript (strict mode)
- Tailwind CSS
- shadcn/ui
- Vercel AI SDK

### Backend
- FastAPI
- Python 3.11+
- SQLAlchemy (async)
- Pydantic
- Async architecture

### Database
- PostgreSQL + pgvector

### Auth
- Supabase Auth

## Getting Started

### Prerequisites
- Node.js 20+
- Python 3.11+
- PostgreSQL 15+
- Docker (optional)

### Environment Setup

1. 创建环境变量文件：

```bash
# 后端
cp backend/.env.example backend/.env
# 编辑 backend/.env 填入你的配置

# 前端
cp frontend/.env.example frontend/.env
# 编辑 frontend/.env 填入你的配置
```

2. 需要配置的变量：
   - `ZHIPUAI_API_KEY`: 智谱 AI API 密钥
   - 数据库连接信息
   - Supabase 认证信息（当前 Phase 1 可选）

### Development

#### 使用 Docker（推荐）

```bash
docker-compose up
```

#### 本地开发

```bash
# 前端
cd frontend
npm install
npm run dev

# 后端
cd backend
python -m venv venv
# Windows
venv\Scripts\activate
# Linux/Mac
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### 访问应用

- 前端: http://localhost:3000
- 后端 API: http://localhost:8000
- API 文档: http://localhost:8000/docs

## Project Structure

```
├── frontend/              # Next.js 前端
│   ├── app/               # App Router 页面
│   │   ├── chat/          # 聊天页面
│   │   ├── layout.tsx     # 根布局
│   │   └── page.tsx       # 首页
│   ├── components/        # React 组件
│   │   └── ui/            # shadcn/ui 组件
│   ├── lib/               # 工具函数
│   └── package.json
├── backend/               # FastAPI 后端
│   ├── app/
│   │   ├── api/           # API 路由
│   │   ├── services/      # 业务逻辑层
│   │   ├── models/        # SQLAlchemy 模型
│   │   ├── repositories/  # 数据访问层
│   │   ├── schemas/       # Pydantic 模式
│   │   └── config.py      # 配置
│   └── requirements.txt
├── docker/                # Docker 配置
├── .github/               # CI/CD 配置
└── docker-compose.yml
```

## Architecture

### Backend Architecture

采用 Clean Architecture 设计：
- **API 层**: 处理 HTTP 请求
- **Service 层**: 业务逻辑
- **Repository 层**: 数据访问
- **Model 层**: 数据库模型

### Frontend Architecture

- 使用 Next.js 15 App Router
- 客户端组件用于聊天交互
- 服务端组件用于静态内容

## Development Phases

- **Phase 1 (Current)**: 项目基础设施搭建
  - ✅ Monorepo 结构
  - ✅ 基础聊天功能
  - ✅ 流式响应
  - ✅ 会话持久化
  - ✅ Docker 配置
  - ✅ CI 配置

- **Phase 2**: 记忆架构和数据库设计
- **Phase 3**: 记忆提取和分类
- **Phase 4**: 语义检索系统
- **Phase 5**: 动态上下文构建
- **Phase 6**: 用户画像系统
- **Phase 7**: 记忆生命周期管理
- **Phase 8**: 前端增强和可视化

## License

MIT
