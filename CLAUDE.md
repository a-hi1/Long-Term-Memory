# Long-Term Memory AI Assistant

## Project Identity

This is a **Long-Term Memory AI Assistant** — an AI-native application focused on persistent memory, structured recall, user profiling, and work continuity. It is NOT a chatbot, agent platform, auto-office system, multi-agent system, AI OS, or general-purpose toolbox.

Core goal: "通过长期记忆系统，让 AI 能持续理解用户，而不是只依赖当前上下文。"

核心开发目标：**让系统真正形成稳定的长期记忆闭环。** 不是生成 Demo，而是让记忆提取、存储、检索、注入、更新的完整链路稳定运行。

---

## Tech Stack (Fixed)

### Frontend
- Next.js (App Router)
- TypeScript (strict mode)
- Tailwind CSS
- shadcn/ui

### Backend
- FastAPI
- Python 3.11+
- SQLAlchemy (async)
- Pydantic
- Async architecture throughout

### Database
- PostgreSQL + pgvector

### AI Models
- 智谱 GLM series (chat, embedding, memory extraction)
- Unified LLM Service wrapper

### Auth
- Supabase Auth

---

## Architecture

```
Frontend (Next.js)
    ↓
FastAPI API Gateway
    ↓
Chat Service → Memory Service → Retrieval Service
    ↓
Context Builder → LLM Service
    ↓
PostgreSQL + pgvector
```

Frontend and backend are **fully separated**. No core logic in Next.js API Routes. No AI logic in frontend. No memory logic in React components.

---

## Memory Architecture (4 Layers)

### Layer 1 — Conversation Layer
- Chat history, message persistence
- Fields: role, content, timestamp

### Layer 2 — Working Memory
- Current project, task, goal, recent context
- Short-to-medium term lifecycle

### Layer 3 — Long-Term Memory (CORE)
- Preference, Identity, Project, Goal, Task memories
- Structured with: id, user_id, memory_type, category, content, importance, confidence, status, source, usage_count, embedding

### Layer 4 — Semantic Retrieval Layer
- Embedding search, similarity, reranking

---

## Memory Lifecycle

States: `active` | `archived` | `forgotten` | `pinned`

Every memory must have: importance (0-1), confidence (0-1), usage_count, decay_score.

---

## Memory Pipeline (Event-Driven)

```
message_received → memory_event_created → memory_extractor → memory_classifier
→ importance_scoring → confidence_scoring → conflict_detection
→ memory_storage → embedding_generation → retrieval_ready
```

Only long-term valuable content enters memory (preferences, goals, background, habits, project context). Never save casual chat, one-off info, or low-value content.

---

## Core Systems to Implement

1. Long-term memory extraction
2. Structured memory classification
3. Importance scoring (affects retrieval, forgetting, context)
4. Confidence scoring (affects persona update, overwrite, priority)
5. Conflict detection (auto-overwrite or archive old memory)
6. Forgetting mechanism (time decay, usage decay, conflict overwrite)
7. Embedding retrieval + semantic recall + importance/time reranking
8. User persona system (auto-maintained, auto-updated)
9. Work continuity tracking
10. Memory timeline
11. Memory compression (project summaries, preference summaries)
12. Memory Debug Panel (hit memories, context, scores)
13. Dynamic Context Builder (persona + memories + working memory + recent chat + current input, token-controlled)

---

## Database Tables

- `users`
- `conversations`
- `messages`
- `memories`
- `memory_events`
- `memory_embeddings`
- `persona_profiles`
- `tasks`
- `summaries`

---

## Backend Structure

```
backend/
  app/
    api/
    services/
    models/
    repositories/
    schemas/
    prompts/
    utils/
    workers/
```

### Services (required)
- ChatService
- MemoryService
- RetrievalService
- ContextBuilderService
- PersonaService
- SummaryService
- LLMService

### Prompts
All prompts in `backend/app/prompts/`. Never hardcode prompts in service code or components.

---

## Frontend Pages

- Left: Conversation Sidebar
- Center: Chat Interface
- Right: Memory & Persona Panel

UI style: AI SaaS, clean, dark theme first, modern AI product feel. No flashy animations, no heavy design.

---

## Code Quality

- TypeScript strict mode
- Python type hints everywhere
- async/await throughout
- Repository pattern
- Clean architecture, modular design
- No god files, no oversized components/services

---

## Absolute Prohibitions

- No multi-agent systems
- No LangChain / LangGraph
- No black-box agent flows
- No auto-execution toolchains
- No complex planners
- No browser agents
- No auto-office features
- No SQLite in production
- No Chroma / Pinecone / Milvus
- No prompt hardcoding in code
- No Docker
- No parallel implementations of existing functionality
- No duplicate architecture

---

## Development Phases (in order)

1. **Phase 1**: Project scaffolding (Next.js, FastAPI, PostgreSQL, Supabase Auth, basic chat)
2. **Phase 2**: Memory Schema (tables, SQLAlchemy models, pgvector)
3. **Phase 3**: Memory Extraction Pipeline (extractor, classifier, importance, confidence)
4. **Phase 4**: Retrieval System (embedding search, reranking, semantic recall)
5. **Phase 5**: Dynamic Context Builder (prompt assembly, token optimization)
6. **Phase 6**: Persona System (profile, auto-update, work continuity)
7. **Phase 7**: Memory Lifecycle (forgetting, decay, archive, overwrite)
8. **Phase 8**: Frontend Enhancement (memory panel, timeline, debug panel, visualization)

---

## Agent Coding Rules

### Core Development Principles

1. **优先修改已有代码** — 不新建已有功能的平行实现
2. **不允许重复架构** — 同一功能只存在一个实现路径
3. **不允许新增平行实现** — 检索、记忆提取、上下文构建等核心功能各只保留一个 Service
4. **所有功能必须接入现有系统** — 新功能必须通过现有 Service/Repository/API 层集成，不绕过
5. **目标是闭环** — 不是做 Demo，而是让记忆提取→存储→检索→注入→更新的完整链路稳定运行

### Before Every Code Change

1. Analyze impact scope of the current module
2. No arbitrary architecture refactoring
3. No database schema modifications (unless explicitly approved)
4. No unapproved dependency additions
5. No deletion of existing modules
6. Check if existing code already implements the target functionality — if yes, fix/integrate instead of creating new

### After Every Change, Output

1. **修改文件列表** — 哪些文件被修改
2. **数据流说明** — 数据如何从输入到输出
3. **关键代码** — 核心逻辑的代码片段
4. **验证方法** — 如何验证改动是否正确
5. **风险点** — 可能影响的其他模块或边界条件

### Code Standards

- TypeScript strict mode
- Python type hints on all functions and variables
- async/await for all I/O operations
- Clean architecture boundaries
- Repository pattern for data access

### Prompt Rules

- All prompts go into `backend/app/prompts/`
- Never embed prompts in business logic code
- All AI calls must go through `LLMService`
- All memory logic must go through `MemoryService`
