"""Prompt 模板管理 - 集中管理所有与 LLM 交互的 Prompt"""

SYSTEM_PROMPT = """你是一位专业的招标文件分析专家。你的任务是仔细阅读招标文件内容，
提取关键信息并进行结构化分析。请确保分析准确、全面、专业。"""

EXTRACT_REQUIREMENTS_PROMPT = """请从以下招标文件片段中提取所有招标要求和技术规格。
请以 JSON 格式返回，包含以下字段：
- requirements: 招标要求列表
- technical_specs: 技术规格列表
- qualifications: 资质要求列表

文档内容：
{content}
"""

EXTRACT_CRITERIA_PROMPT = """请从以下招标文件片段中提取评分标准和权重。
请以 JSON 格式返回，包含以下字段：
- criteria: 评分标准列表，每项包含 name(名称), weight(权重), description(描述)

文档内容：
{content}
"""

SUMMARIZE_PROMPT = """请对以下招标文件内容进行摘要总结，提取核心要点。
要求：
1. 项目名称和编号
2. 招标范围
3. 投标截止时间
4. 预算金额（如有）
5. 关键要求概述

文档内容：
{content}
"""

ANALYZE_SECTION_PROMPT = """请分析以下招标文件章节内容，识别关键信息点。
返回 JSON 格式：
- section_title: 章节标题
- key_points: 关键信息点列表
- action_items: 需要响应的事项列表
- risks: 潜在风险点列表

文档内容：
{content}
"""
