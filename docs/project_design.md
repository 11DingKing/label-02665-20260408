# 商业级标书分析系统 - 项目设计文档

## 1. 系统架构

```mermaid
flowchart TD
    A[用户] -->|CLI / REST API| B[接入层]
    B --> C[PDF解析模块]
    C --> D{是否需要OCR?}
    D -->|是| E[OCR识别模块]
    D -->|否| F[文本提取]
    E --> F
    F --> G[文本分割模块]
    G --> H[DeepSeek API分析]
    H --> I[结果汇总]
    I --> J[生成分析报告]

    subgraph 接入层
        B
        B1[main.py CLI]
        B2[api_server.py REST API]
    end

    subgraph 数据处理层
        C
        E
        F
    end

    subgraph 分析层
        G
        H
    end

    subgraph 输出层
        I
        J
    end
```

### 1.1 架构设计原则

- 模块化：每个功能模块独立封装，通过清晰的接口交互，便于单独测试和替换
- 双入口：同时支持 CLI（批处理/脚本集成）和 REST API（在线服务/前端对接）
- 可配置：所有关键参数（并发数、chunk 大小、OCR DPI 等）通过环境变量或 .env 文件调整
- 容错性：每个模块内部处理异常，不向上层泄露底层实现细节
- 性能优先：针对 300+ 页大型 PDF，OCR 和 LLM 分析均支持多线程并发

### 1.2 技术选型

| 层次 | 技术 | 选型理由 |
|------|------|----------|
| PDF 解析 | PyMuPDF (fitz) | C 语言内核，解析速度快，支持中文，内存占用低 |
| 中文 OCR | PaddleOCR | 百度开源，中文识别准确率高，支持 CPU/GPU |
| 文本分割 | LangChain TextSplitters | 成熟的中文分割策略，支持自定义分隔符 |
| LLM 分析 | DeepSeek API | 性价比高，中文理解能力强，兼容 OpenAI SDK |
| 配置管理 | pydantic-settings | 类型安全，支持 .env 文件和环境变量 |
| REST API | FastAPI | 异步高性能，自动生成 OpenAPI 文档 |
| CLI | argparse + rich | 标准库 + 美化输出 |
| 日志 | loguru | 开箱即用，支持文件轮转和结构化日志 |

## 2. 模块依赖关系

```mermaid
flowchart LR
    cli[main.py CLI] --> pdf[pdf_parsing]
    api[api_server.py] --> pdf
    cli --> ocr[ocr_processing]
    api --> ocr
    cli --> text[text_analysis]
    api --> text
    cli --> deepseek[api_integration]
    api --> deepseek
    cli --> report[data_processing]
    api --> report
    pdf --> utils[utils]
    ocr --> utils
    text --> utils
    deepseek --> configs[configs]
    utils --> configs
```

## 3. 数据流 ER 图

```mermaid
erDiagram
    PDF_DOCUMENT {
        string file_path
        int total_pages
        float file_size_mb
        string title
        string author
    }
    PAGE {
        int page_number
        string text
        boolean has_images
        boolean needs_ocr
        int image_count
    }
    TEXT_CHUNK {
        int index
        string content
        int token_count
        int start_char
        int end_char
        json metadata
    }
    ANALYSIS_RESULT {
        int chunk_index
        string analysis_type
        string raw_response
        json parsed_data
        boolean success
    }
    REPORT {
        string file_name
        int total_pages
        datetime created_at
        list summary
        list requirements
        list criteria
    }

    PDF_DOCUMENT ||--o{ PAGE : contains
    PAGE ||--o{ TEXT_CHUNK : splits_into
    TEXT_CHUNK ||--o{ ANALYSIS_RESULT : analyzed_by
    ANALYSIS_RESULT }o--|| REPORT : aggregates_to
```

## 4. 核心 API / 模块接口清单

### PDF 解析模块 (pdf_parsing)
| 方法 | 说明 |
|------|------|
| `PDFParser.parse(file_path)` | 解析PDF文件，返回 PDFDocument 对象 |
| `PDFParser.extract_text(page)` | 提取单页文本 |
| `PDFParser.detect_ocr_need(page)` | 检测页面是否需要OCR |
| `PDFParser.get_metadata(file_path)` | 获取PDF元数据 |
| `PDFParser.extract_page_image(file_path, page_number, dpi)` | 将指定页面渲染为PNG图片 |

### OCR 识别模块 (ocr_processing)
| 方法 | 说明 |
|------|------|
| `OCRProcessor.recognize(image)` | 对图片进行OCR识别 |
| `OCRProcessor.batch_recognize(images)` | 批量OCR识别 |
| `OCRProcessor.post_process(text)` | OCR结果后处理 |

### 文本分析模块 (text_analysis)
| 方法 | 说明 |
|------|------|
| `TextSplitter.split(text, metadata)` | 按中文语义分割文本 |
| `TextAnalyzer.analyze_chunk(chunk, analysis_type)` | 分析单个文本块 |
| `TextAnalyzer.extract_requirements(chunks)` | 提取招标要求 |
| `TextAnalyzer.extract_criteria(chunks)` | 提取评分标准 |
| `TextAnalyzer.summarize(chunks)` | 生成文档摘要 |

### API 集成模块 (api_integration)
| 方法 | 说明 |
|------|------|
| `DeepSeekClient.chat(prompt, system_prompt, temperature, max_tokens)` | 发送分析请求 |
| `DeepSeekClient.batch_analyze(prompts, system_prompt)` | 批量分析 |
| `DeepSeekClient.health_check()` | API健康检查 |

## 5. REST API 接口设计

系统提供 FastAPI 实现的 RESTful API，监听 8000 端口，支持前端或第三方系统对接。

### 5.1 接口清单

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 健康检查 |
| POST | `/api/v1/analyze` | 上传 PDF 并启动分析 |
| GET | `/api/v1/tasks/{task_id}` | 查询分析任务状态和结果 |
| GET | `/api/v1/reports/{task_id}` | 获取分析报告（JSON） |

### 5.2 接口详细定义

#### POST /api/v1/analyze

上传 PDF 文件并启动分析任务。

请求：
```
Content-Type: multipart/form-data
- file: PDF 文件（必填）
- skip_ocr: 是否跳过 OCR（可选，默认 false）
- output_format: 输出格式 json/markdown/both（可选，默认 both）
```

响应：
```json
{
  "task_id": "20250318_143022_abc123",
  "status": "processing",
  "message": "分析任务已提交"
}
```

#### GET /api/v1/tasks/{task_id}

查询任务状态。

响应：
```json
{
  "task_id": "20250318_143022_abc123",
  "status": "completed",
  "file_name": "招标文件.pdf",
  "total_pages": 320,
  "elapsed_seconds": 45.2,
  "summary_count": 3,
  "requirement_count": 15,
  "criteria_count": 8
}
```

#### GET /api/v1/reports/{task_id}

获取完整分析报告。

响应：
```json
{
  "file_name": "招标文件.pdf",
  "total_pages": 320,
  "created_at": "2025-03-18 14:31:07",
  "summary": [...],
  "requirements": [...],
  "criteria": [...]
}
```

### 5.3 错误响应格式

```json
{
  "detail": "文件不存在: /path/to/file.pdf",
  "error_type": "InvalidFileError"
}
```

## 6. 数据库设计

### 6.1 当前状态

当前版本以文件系统为主要存储方式：分析报告输出为 JSON/Markdown 文件，无需数据库即可运行。这一设计适合单机部署和 CLI 使用场景。

### 6.2 扩展方案

当系统需要支持多用户、任务队列、历史查询等场景时，建议引入关系型数据库。数据库 Schema 已在 `backend/schema.sql` 中预定义，基于 MySQL 8.0 设计。

核心表结构：

| 表名 | 说明 | 关键字段 |
|------|------|----------|
| `analysis_task` | 分析任务 | file_name, total_pages, status(pending/processing/completed/failed), created_at |
| `analysis_result` | 分析结果 | task_id(FK), chunk_index, analysis_type, result_json(JSON), success |
| `report` | 生成的报告 | task_id(FK), report_type(json/markdown), file_path |

### 6.3 数据库选型建议

| 场景 | 推荐方案 | 理由 |
|------|----------|------|
| 单机/小团队 | SQLite | 零配置，文件级数据库，适合嵌入式部署 |
| 中等规模 | PostgreSQL | 原生 JSON 支持，适合存储分析结果 |
| 大规模/云部署 | MySQL 8.0 | 成熟稳定，云服务商支持好，schema.sql 已适配 |

### 6.4 迁移路径

1. 阶段一（当前）：文件系统存储，无数据库依赖
2. 阶段二：引入 SQLite，使用 SQLAlchemy ORM，支持本地历史查询
3. 阶段三：迁移到 PostgreSQL/MySQL，支持多用户并发和任务队列

## 7. UI/UX 规范

### 7.1 CLI 输出规范（已实现）

- 使用 `rich` 库美化终端输出
- 进度条显示 OCR 和分析进度
- 彩色日志区分 INFO / WARNING / ERROR
- 表格化展示系统状态检查结果
- 统一异常兜底：业务错误输出中文友好提示，不暴露 traceback

### 7.2 用户界面设计建议（后续）

当系统需要面向非技术用户时，建议开发 Web 前端：

| 页面 | 功能 | 技术建议 |
|------|------|----------|
| 文件上传页 | 拖拽上传 PDF，选择分析选项 | Vue 3 + Element Plus |
| 任务列表页 | 查看历史任务状态和进度 | 轮询或 WebSocket 实时更新 |
| 报告详情页 | 结构化展示分析结果（摘要、需求、评分标准） | Markdown 渲染 + JSON 树形展示 |
| 系统设置页 | 配置 API Key、OCR 参数、并发数 | 表单 + 环境变量管理 |

前端与后端通过 REST API（第 5 节）对接，前端部署为独立 SPA，通过 Nginx 反向代理。

## 8. 测试策略与计划

### 8.1 测试现状

| 指标 | 数值 |
|------|------|
| 测试用例数 | 195 |
| 代码覆盖率 | 87%+ |
| 测试框架 | pytest |
| 执行时间 | ~15 秒 |

### 8.2 测试分层

| 层次 | 文件 | 覆盖范围 | 策略 |
|------|------|----------|------|
| 单元测试 | test_text_utils.py, test_file_utils.py, test_exceptions.py 等 | 工具函数、数据结构、异常体系 | 边界值覆盖，100% 分支覆盖 |
| 模块测试 | test_pdf_parser.py, test_ocr_processor.py, test_splitter.py, test_analyzer.py | 各核心模块独立功能 | Mock 外部依赖，验证输入输出 |
| 集成测试 | test_integration.py | PDF解析→分割→分析→报告 端到端流程 | Mock API，使用真实 PDF fixture |
| API 测试 | test_deepseek_client.py | DeepSeek API 客户端 | Mock HTTP 响应，验证重试/限流逻辑 |
| CLI 测试 | test_main_cli.py | 命令行入口和异常处理 | 验证各子命令和错误场景 |
| REST API 测试 | test_api_server.py | HTTP 接口 | FastAPI TestClient，验证请求/响应 |
| 性能测试 | test_performance.py | 300+/500 页 PDF 解析、文本分割、端到端、并发、内存 | 真实大文件生成，性能阈值断言 |
| 状态机测试 | test_task_state.py | 任务状态转换、阶段管理、错误指标、降级记录 | 状态机合法性验证 |

### 8.3 测试计划（后续）

| 阶段 | 目标 | 内容 |
|------|------|------|
| 短期 | 覆盖率 > 90% | 补充 main.py 分析流程的更多分支测试 |
| 中期 | 性能基准 | ✅ 已完成 300+/500 页 PDF 性能基准测试 |
| 长期 | E2E 自动化 | Docker 环境下的端到端自动化测试，CI/CD 集成 |

### 8.4 测试运行方式

```bash
# 全量测试
pytest tests/ -v --tb=short

# 带覆盖率
pytest tests/ -v --cov=. --cov-report=term-missing

# 仅运行某个模块
pytest tests/test_pdf_parser.py -v

# Docker 内运行
docker exec -it bid-analyzer python -m pytest tests/ -v
```

## 9. 后续开发路线图

### 阶段一：核心功能完善（当前）
- [x] PDF 解析（PyMuPDF）
- [x] 中文 OCR（PaddleOCR）
- [x] 文本分割（LangChain）
- [x] LLM 分析（DeepSeek API）
- [x] CLI 入口
- [x] REST API 入口（FastAPI）
- [x] Docker 一键部署
- [x] 195 个测试用例
- [x] 300+/500 页性能基准测试
- [x] 任务状态机与错误指标
- [x] 业务级降级策略

### 阶段二：生产化加固
- [ ] 引入任务队列（Celery + Redis），支持异步分析和任务排队
- [ ] 引入数据库（PostgreSQL），持久化任务和结果
- [ ] 添加用户认证（JWT），支持多用户
- [ ] 添加文件存储（MinIO/S3），支持大文件管理
- [ ] 性能基准测试和优化（内存池、流式处理）

### 阶段三：产品化
- [ ] Web 前端（Vue 3 + Element Plus）
- [ ] 实时进度推送（WebSocket）
- [ ] 分析模板管理（自定义 Prompt）
- [ ] 多语言支持（英文标书）
- [ ] 导出格式扩展（Word、Excel）
- [ ] 运维监控（Prometheus + Grafana）
