# JD Resume Agent

JD Resume Agent 是一个基于 FastAPI 的 JD 驱动简历优化服务。用户提供目标岗位 JD、当前简历和完整经历素材库，系统会调用 OpenAI-compatible LLM，完成素材结构化、JD 分析、匹配分析、简历改写、真实性校验和最终结果组装。

当前版本同时提供后端 API 和一个轻量前端页面，方便直接在浏览器中粘贴文本、输入 JD URL、上传 PDF 简历和上传 Word 素材库。

## 核心能力

- 根据目标 JD 自动筛选经历素材并改写简历。
- 支持 `job_description` 直接粘贴文本，或输入 `http/https` JD 网页 URL 自动抓取正文。
- 支持 `current_resume` 粘贴文本，或上传 PDF 简历自动解析文本。
- 支持 `experience_materials_raw` 粘贴文本，或上传 `.docx` Word 素材库自动解析文本。
- 使用 `StructuredProfile.evidence_map` 保存重要抽取内容的证据。
- 使用 `TruthfulnessGuard` 检查优化后简历，避免无依据编造。
- `ResumeRewriter` 会按 JD 相关度分别筛选项目、实习/工作、科研和其他材料，而不是把所有素材都写进简历。
- 最终输出包含 `structured_profile`、`jd_analysis`、`match_analysis`、`optimized_resume`、`change_log`、`follow_up_questions`。

## 当前主链路

```text
POST /optimize_resume
    -> 输入解析
       - JD 文本或 JD URL
       - 当前简历文本或 PDF
       - 素材库文本或 DOCX
    -> 并行执行
       - MaterialStructurer: 结构化完整经历素材
       - JDAnalyzer: 分析岗位 JD
    -> MatchAnalyzer: 从 StructuredProfile 中筛选匹配 JD 的内容
    -> ResumeRewriter: 分区择优改写简历
    -> TruthfulnessGuard: 真实性校验
    -> KeywordCoverageChecker: 关键词覆盖检查
    -> OutputFormatter: 组装最终响应
```

说明：当前链路已移除 `ResumeParser` 和 `resume_analysis`。`MatchAnalyzer` 只分析 `JDAnalysis + StructuredProfile`。

## ResumeRewriter 选材策略

`ResumeRewriter` 不再接收混合素材列表，而是使用分组后的上下文：

```text
selected_projects
selected_internships
selected_research
selected_other_materials
```

每类素材会按 JD 相关度分别打分排序，并遵守数量上限：

```text
project_experience: 最多 3 个
internship_experience: 最多 2 个
research_experience: 最多 1 个
other_materials: 最多 2 个
```

Prompt 会要求输出简历时区分：

```markdown
## Internship Experience
## Project Experience
## Research / Awards / Other
```

项目经历不能写进实习经历，实习/工作经历也不能写进项目经历。

## 真实性约束

系统必须遵守“不编造”原则。不得编造：

- 工作经历、项目经历、科研经历
- 学历、学校、公司
- 证书、奖项、竞赛结果
- 技能栈
- 量化指标、排名、时间
- 论文发表状态

所有优化内容必须能从以下来源之一找到依据：

- `current_resume`
- `experience_materials_raw`
- `structured_profile.evidence_map`

如果证据不足，内容不应写入最终 `optimized_resume`，而应进入 `follow_up_questions` 或风险提示。

## 项目结构

```text
resume_agent/
  README.md
  AGENTS.md
  design.md
  task.md
  front_task.md
  requirements.txt
  .env.example
  app/
    main.py
    config.py
    schemas.py
    agents/
      material_structurer.py
      jd_analyzer.py
      match_analyzer.py
      resume_rewriter.py
      truthfulness_guard.py
      keyword_checker.py
      output_formatter.py
    prompts/
      material_structurer_prompt.py
      jd_analyzer_prompt.py
      match_analyzer_prompt.py
      resume_rewriter_prompt.py
      truthfulness_guard_prompt.py
    llm/
      base.py
      openai_compatible_client.py
    utils/
      cache_utils.py
      input_extractors.py
      json_utils.py
      text_utils.py
    static/
      index.html
      styles.css
      app.js
  tests/
  examples/
  logo/
```

## 安装

建议先创建并激活虚拟环境，然后安装依赖：

```bash
python -m pip install -r requirements.txt
```

主要依赖包括：

- `fastapi`
- `uvicorn`
- `openai`
- `httpx`
- `python-multipart`
- `pypdf`
- `python-docx`
- `pytest`

## 环境变量

复制 `.env.example` 为 `.env`，并填写模型服务配置：

```env
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=your_api_key
LLM_MODEL=gpt-4.1-mini
LLM_TEMPERATURE=0.2
LLM_TIMEOUT=60
```

字段说明：

- `LLM_BASE_URL`: OpenAI-compatible API 地址。
- `LLM_API_KEY`: 模型服务 API Key。
- `LLM_MODEL`: 模型名称。
- `LLM_TEMPERATURE`: 默认生成温度。
- `LLM_TIMEOUT`: 请求超时时间，单位秒。

## 启动服务

```bash
uvicorn app.main:app --reload
```

如果使用当前项目里的 conda 环境，也可以运行：

```bash
D:\about_python\conda\envs\agent\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

启动后访问：

```text
http://127.0.0.1:8000/
```

## 前端使用

前端页面支持：

- JD 输入框：粘贴 JD 文本，或输入 JD URL。
- 当前简历：粘贴文本，或上传 PDF。
- 经历素材库：粘贴文本，或上传 `.docx` Word 文件。
- 一键填充示例、清空表单、复制优化后简历、下载 Markdown、导出 JSON。
- 折叠查看 `structured_profile`、`jd_analysis`、`match_analysis` 调试信息。

注意：如果上传 PDF 或 Word，前端会自动使用 `multipart/form-data` 调用 `/optimize_resume`。

## API

### Health Check

```http
GET /health
```

响应：

```json
{
  "status": "ok"
}
```

### Optimize Resume: JSON

适合三段内容都是文本的情况。

```http
POST /optimize_resume
Content-Type: application/json
```

请求示例：

```json
{
  "job_description": "Backend Engineer JD text...",
  "current_resume": "Current resume text...",
  "experience_materials_raw": "Full experience library text...",
  "target_language": "zh",
  "resume_style": "balanced",
  "output_format": "markdown",
  "position_level": "auto",
  "constraints": {}
}
```

`job_description` 也可以是 URL：

```json
{
  "job_description": "https://example.com/jobs/backend-engineer",
  "current_resume": "Current resume text...",
  "experience_materials_raw": "Full experience library text..."
}
```

### Optimize Resume: Multipart

适合上传 PDF 简历或 Word 素材库的情况。

```http
POST /optimize_resume
Content-Type: multipart/form-data
```

字段：

- `job_description`: JD 文本或 JD URL。
- `current_resume`: 当前简历文本，可为空。
- `current_resume_pdf`: PDF 简历文件，可选。
- `experience_materials_raw`: 经历素材库文本，可为空。
- `experience_materials_docx`: `.docx` Word 素材库文件，可选。
- `target_language`: 默认 `zh`。
- `resume_style`: `conservative`、`balanced`、`aggressive`。
- `output_format`: `markdown` 或 `plain_text`。

curl 示例：

```bash
curl -X POST http://127.0.0.1:8000/optimize_resume \
  -F "job_description=https://example.com/jobs/backend-engineer" \
  -F "current_resume_pdf=@resume.pdf" \
  -F "experience_materials_docx=@materials.docx" \
  -F "target_language=zh" \
  -F "resume_style=balanced" \
  -F "output_format=markdown"
```

## 响应结构

完整响应：

```json
{
  "structured_profile": {},
  "jd_analysis": {},
  "match_analysis": {},
  "optimized_resume": "...",
  "change_log": [],
  "follow_up_questions": []
}
```

核心字段：

- `structured_profile`: 从当前简历和完整素材库中抽取出的结构化候选人画像。
- `jd_analysis`: 目标 JD 的结构化分析结果。
- `match_analysis`: JD 与结构化素材的匹配分析。
- `optimized_resume`: 优化后的简历文本。
- `change_log`: 修改记录，包含原因、证据和风险等级。
- `follow_up_questions`: 需要用户补充确认的问题。

## 错误响应

统一格式：

```json
{
  "error_code": "LLM_SCHEMA_VALIDATION_ERROR",
  "message": "..."
}
```

常见错误码：

- `REQUEST_VALIDATION_ERROR`: 请求字段不合法或缺失。
- `INPUT_EXTRACTION_ERROR`: URL、PDF 或 Word 解析失败。
- `LLM_CONFIGURATION_ERROR`: LLM 配置错误，例如缺少 API Key。
- `LLM_REQUEST_ERROR`: LLM 请求失败。
- `LLM_JSON_PARSE_ERROR`: LLM 输出不是合法 JSON。
- `LLM_SCHEMA_VALIDATION_ERROR`: LLM 输出不符合 Pydantic Schema。
- `INTERNAL_SERVER_ERROR`: 未预期错误。

## 测试

运行全部测试：

```bash
pytest tests
```

使用当前 conda 环境：

```bash
D:\about_python\conda\envs\agent\python.exe -m pytest tests
```

当前测试覆盖：

- API 编排
- Schema 校验
- JSON 解析
- 缓存工具
- MaterialStructurer
- JDAnalyzer
- MatchAnalyzer
- ResumeRewriter
- TruthfulnessGuard
- KeywordCoverageChecker
- OutputFormatter

最近一次验证结果：

```text
58 passed
```

## 当前限制

- JD URL 抓取使用普通 HTTP + HTML 文本提取；需要登录、反爬或强依赖前端 JS 渲染的招聘页可能无法完整读取。
- PDF 解析依赖可提取文本的 PDF；扫描件图片型 PDF 可能无法抽取有效文字。
- Word 素材库当前支持 `.docx`，不支持老式 `.doc`。
- 第一版不做登录、数据库持久化、DOCX 导出、自动投递、多岗位批量生成。
