# 商业级标书分析系统 - 项目规划文档

> 本文档为开发团队提供统一的项目规划参考，涵盖项目目标、模块规划、技术选型、里程碑计划和质量标准。

## 1. 项目概述

### 1.1 项目目标

开发一个基于 Python 的商业级标书分析系统，核心能力：

- 处理 300 页以上的长篇 PDF 招标文档
- 具备强大的中文 OCR 文字识别能力（基于 PaddleOCR）
- 通过 DeepSeek API 进行智能文本分析（招标要求提取、评分标准识别、文档摘要）
- 输出结构化分析报告（JSON / Markdown）
- 同时提供 CLI 和 REST API 两种接入方式

### 1.2 核心约束

| 约束 | 说明 |
|------|------|
| 大文件支持 | 必须支持 300+ 页 PDF，解析时间 < 30 秒 |
| 中文处理 | OCR 和文本分割均需针对中文优化 |
| 可配置性 | 所有关键参数通过环境变量 / .env 文件调整 |
| 容错性 | OCR 失败、API 限流等场景需降级处理，不中断主流程 |
| 可观测性 | 任务状态机 + 错误指标 + 阶段耗时统计 |

### 1.3 用户角色

| 角色 | 使用方式 | 场景 |
|------|----------|------|
| 开发/运维 | CLI (`python main.py analyze`) | 批处理、脚本集成、调试 |
| 前端/第三方 | REST API (`POST /api/v1/analyze`) | 在线服务、系统对接 |

## 2. 模块规划

### 2.1 目录结构

```
backend/
├── main.py                  # CLI 入口
├── api_server.py            # REST API 入口 (FastAPI)
├── configs/                 # 配置模块
│   ├── settings.py          #   全局配置 (pydantic-settings)
│   ├── config.py            #   配置兼容入口
│   └── prompts.py           #   LLM Prompt 模板
├── pdf_parsing/             # PDF 解析模块
│   └── parser.py            #   PDF 解析器 (PyMuPDF)
├── ocr_processing/          # OCR 识别模块
│   └── processor.py         #   OCR 处理器 (PaddleOCR)
├── text_analysis/           # 文本分析模块
│   ├── splitter.py          #   文本分割器 (LangChain)
│   └── analyzer.py          #   文本分析器 (DeepSeek API)
├── api_integration/         # API 集成模块
│   └── deepseek_client.py   #   DeepSeek API 客户端
├── data_processing/         # 数据处理模块
│   └── report_generator.py  #   报告生成器
├── utils/                   # 工具函数模块
│   ├── logger.py            #   日志管理 (loguru)
│   ├── file_utils.py        #   文件操作
│   ├── text_utils.py        #   文本处理
│   ├── exceptions.py        #   统一异常体系
│   └── task_state.py        #   任务状态机与错误指标
├── tests/                   # 测试模块
│   ├── test_performance.py  #   性能基准测试 (300+页)
│   └── ...                  #   单元/集成/API 测试
├── scripts/                 # 脚本模块
├── examples/                # 示例数据模块
├── documents/               # 文档存放
└── requirements.txt         # 依赖清单
```

### 2.2 模块职责与接口

| 模块 | 职责 | 核心接口 |
|------|------|----------|
| configs | 全局配置加载、Prompt 管理 | `get_settings()`, `SYSTEM_PROMPT` |
| pdf_parsing | PDF 文本提取、图片检测、元数据读取 | `PDFParser.parse(path) → PDFDocument` |
| ocr_processing | 扫描页中文 OCR 识别 | `OCRProcessor.recognize(image) → str` |
| text_analysis | 文本分割 + LLM 结构化分析 | `TextSplitter.split()`, `TextAnalyzer.analyze_chunk()` |
| api_integration | DeepSeek API 调用（含重试/限流处理） | `DeepSeekClient.chat(prompt) → str` |
| data_processing | 分析结果汇总、报告导出 | `ReportGenerator.generate() → BidReport` |
| utils | 日志、文件操作、文本处理、异常、任务状态机 | `TaskState`, `ErrorMetrics`, `get_logger()` |

## 3. 技术选型

| 层次 | 技术 | 版本要求 | 选型理由 |
|------|------|----------|----------|
| PDF 解析 | PyMuPDF (fitz) | ≥1.24 | C 内核，解析快，中文支持好，内存占用低 |
| 中文 OCR | PaddleOCR | ≥2.7 | 百度开源，中文准确率高，CPU/GPU 均可 |
| 文本分割 | LangChain TextSplitters | ≥0.2 | 成熟的中文分割策略，自定义分隔符 |
| LLM 分析 | DeepSeek API | - | 性价比高，中文理解强，兼容 OpenAI SDK |
| 配置管理 | pydantic-settings | ≥2.0 | 类型安全，.env + 环境变量 |
| REST API | FastAPI | ≥0.100 | 异步高性能，自动 OpenAPI 文档 |
| 日志 | loguru | ≥0.7 | 开箱即用，文件轮转，结构化日志 |
| 重试 | tenacity | ≥8.0 | 指数退避，条件重试 |
| 测试 | pytest | ≥7.0 | 丰富的插件生态，覆盖率报告 |

## 4. 性能设计

### 4.1 大文件处理策略

| 策略 | 实现 | 效果 |
|------|------|------|
| 流式 PDF 解析 | 逐页处理，及时释放页面对象 | 避免大文件一次性加载到内存 |
| OCR 多线程并发 | `ThreadPoolExecutor(max_workers=OCR_WORKERS)` | 默认 4 线程，扫描页并行识别 |
| LLM 并发请求 | 摘要/需求/评分三类任务并发 | 默认 3 线程，平衡速度与限流 |
| 批次日志 | 每 50 页输出一次进度 | 大文件处理时可观察进度 |
| 配置化调优 | 并发数、chunk 大小、DPI 均可配置 | 按硬件资源灵活调整 |

### 4.2 性能基准（已验证）

| 场景 | 指标 | 阈值 |
|------|------|------|
| 300 页 PDF 解析 | 耗时 | < 30 秒 |
| 500 页 PDF 解析 | 耗时 | < 60 秒 |
| 300 页文本分割 | 耗时 | < 5 秒 |
| 300 页端到端（Mock API） | 耗时 | < 60 秒 |
| 300 页内存增量 | 峰值 | < 500 MB |
| 5 个 PDF 并发解析 | 全部成功 | 无错误 |

性能测试脚本：`backend/tests/test_performance.py`

运行方式：
```bash
pytest tests/test_performance.py -v -s
```

## 5. 异常处理与降级策略

### 5.1 异常体系

```
BidAnalyzerError (基础异常)
├── PDFParseError          # PDF 解析失败
├── OCRError               # OCR 识别失败
├── TextAnalysisError      # 文本分析失败
├── APIConnectionError     # API 连接失败
│   └── APIRateLimitError  # API 限流
├── ConfigError            # 配置错误
├── FileNotFoundError_     # 文件未找到
└── InvalidFileError       # 无效文件
```

### 5.2 任务状态机

```
pending ──→ processing ──→ completed  (全部成功)
                │
                ├──→ partial   (部分成功，有降级)
                │
                └──→ failed    (不可恢复的错误)
```

处理子阶段：`init → pdf_parsing → ocr_processing → text_splitting → llm_analysis → report_generation → done`

### 5.3 降级策略矩阵

| 场景 | 降级策略 | 影响 | 最终状态 |
|------|----------|------|----------|
| OCR 引擎不可用 | 跳过所有 OCR | 扫描页无文字识别 | partial |
| 单页 OCR 失败 | 跳过该页，继续处理 | 该页无 OCR 文本 | partial |
| API 限流 (429) | 不重试，跳过当前分析类型 | 缺少对应分析结果 | partial |
| API 连接失败 | 重试 3 次（指数退避），失败后跳过 | 缺少对应分析结果 | partial |
| API 未配置 | 跳过所有 LLM 分析 | 仅输出解析和分割结果 | partial |
| PDF 解析失败 | 不可降级 | 任务终止 | failed |

### 5.4 错误可观测性

- 错误指标：按阶段和类型统计错误数、恢复数
- 降级记录：每次降级记录策略、原因、影响
- 阶段耗时：每个处理阶段独立计时
- 用户可见状态：`GET /api/v1/tasks/{id}` 返回进度百分比和阶段描述
- 详细诊断：`GET /api/v1/tasks/{id}/detail` 返回完整错误日志和耗时分布

## 6. 里程碑计划

### 阶段一：核心功能（已完成 ✅）

- [x] PDF 解析（PyMuPDF）
- [x] 中文 OCR（PaddleOCR）
- [x] 文本分割（LangChain）
- [x] LLM 分析（DeepSeek API）
- [x] CLI 入口 + REST API 入口
- [x] Docker 一键部署
- [x] 168+ 测试用例，覆盖率 87%
- [x] 300+ 页性能基准测试
- [x] 任务状态机与错误指标
- [x] 降级策略实现

### 阶段二：生产化加固

- [ ] 任务队列（Celery + Redis），支持异步分析和排队
- [ ] 数据库持久化（PostgreSQL），任务和结果入库
- [ ] 用户认证（JWT），多用户支持
- [ ] 文件存储（MinIO/S3），大文件管理
- [ ] CI/CD 集成，自动化测试和部署

### 阶段三：产品化

- [ ] Web 前端（Vue 3 + Element Plus）
- [ ] 实时进度推送（WebSocket）
- [ ] 分析模板管理（自定义 Prompt）
- [ ] 多语言支持（英文标书）
- [ ] 运维监控（Prometheus + Grafana）

## 7. 质量标准

| 维度 | 标准 |
|------|------|
| 代码规范 | PEP 8，类型注解，docstring |
| 测试覆盖 | 单元 + 集成 + 性能，覆盖率 ≥ 85% |
| 性能 | 300 页 PDF 解析 < 30s，内存增量 < 500MB |
| 容错 | OCR/API 异常不中断主流程，降级完成 |
| 可观测 | 任务状态机、错误指标、阶段耗时 |
| 安全 | API Key 不硬编码，通过环境变量注入 |
| 文档 | 设计文档 + 规划文档 + README 使用指南 |

## 8. 依赖清单

核心依赖（见 `backend/requirements.txt`）：

| 包 | 用途 |
|----|------|
| PyMuPDF | PDF 解析 |
| paddleocr / paddlepaddle | 中文 OCR |
| langchain-text-splitters | 文本分割 |
| openai | DeepSeek API 兼容调用 |
| pydantic-settings | 配置管理 |
| fastapi / uvicorn | REST API |
| loguru | 日志 |
| tenacity | 重试策略 |
| rich | CLI 美化输出 |
| numpy / Pillow | 图像处理 |
| tiktoken | Token 计数 |
| pytest / pytest-cov | 测试 |
| python-multipart | 文件上传 |
