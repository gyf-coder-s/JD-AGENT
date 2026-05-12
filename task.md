# task.md：JD 驱动简历优化 Agent 开发任务拆解

## 1. 已确认设计约束

本阶段基于当前 `design.md` 进行任务维护与实现说明。

已确认事项：

1. Agent 定位：根据岗位 JD 自动优化简历
2. 第一版只做后端 API，不做前端
3. 第一版只支持文本输入
4. LLM 使用 OpenAI-compatible 接口
5. 必须遵守“不能编造经历”的强约束
6. 当前链路已移除 `ResumeParser`
7. 输出必须包含：
   - `structured_profile`
   - `optimized_resume`
   - `change_log`
   - `follow_up_questions`

## 2. MVP 目标

实现一个 FastAPI 后端服务。用户通过 API 输入：

```json
{
  "job_description": "目标岗位 JD",
  "current_resume": "当前简历文本",
  "experience_materials_raw": "完整经历素材库文本"
}
```

系统完成：

1. 自动结构化用户经历素材
2. 分析 JD
3. 从结构化素材中筛选匹配 JD 的内容
4. 在不编造经历的前提下生成优化后的简历
5. 输出修改记录和追问问题

## 3. 当前项目目录结构

```text
jd-resume-agent/
  README.md
  design.md
  task.md
  requirements.txt
  .env.example
  app/
    __init__.py
    main.py
    config.py
    schemas.py
    agents/
      __init__.py
      material_structurer.py
      jd_analyzer.py
      match_analyzer.py
      truthfulness_guard.py
      resume_rewriter.py
      keyword_checker.py
      output_formatter.py
    prompts/
      __init__.py
      material_structurer_prompt.py
      jd_analyzer_prompt.py
      match_analyzer_prompt.py
      truthfulness_guard_prompt.py
      resume_rewriter_prompt.py
    llm/
      __init__.py
      base.py
      openai_compatible_client.py
    utils/
      __init__.py
      cache_utils.py
      json_utils.py
      text_utils.py
  tests/
    test_api.py
    test_material_structurer.py
    test_jd_analyzer.py
    test_match_analyzer.py
    test_truthfulness_guard.py
    test_keyword_checker.py
    test_output_formatter.py
    test_resume_rewriter.py
    test_json_utils.py
    test_schemas.py
    test_cache_utils.py
    test_async_cache_wrappers.py
  examples/
    sample_jd.txt
    sample_current_resume.md
    sample_experience_materials.txt
    sample_response.json
```

## 4. 当前主链路

```text
POST /optimize_resume
    -> 并行：
       - structure_materials
       - analyze_jd
    -> analyze_match
    -> rewrite_resume
    -> check_truthfulness
    -> check_keyword_coverage
    -> format_output
```

说明：

1. `ResumeParser` 已移除，不再存在单独的 `resume_analysis`
2. `MatchAnalyzer` 当前只分析：
   - `JDAnalysis`
   - `StructuredProfile`

## 5. 核心数据结构任务

### Task 1.1 输入 Schema

文件：

```text
app/schemas.py
```

当前请求模型：

```python
class OptimizeResumeRequest(BaseModel):
    job_description: str
    current_resume: str
    experience_materials_raw: str
    target_language: str = "zh"
    resume_style: str = "balanced"
    output_format: str = "markdown"
    position_level: str = "auto"
    constraints: dict = Field(default_factory=dict)
```

### Task 1.2 `StructuredProfile`

文件：

```text
app/schemas.py
```

职责：

1. 承载结构化经历素材
2. 使用更严格的子模型而不是 `dict[str, Any]`
3. 保留 `evidence_map` 供真实性校验使用

### Task 1.3 分析与输出 Schema

当前核心模型：

1. `JDAnalysis`
2. `MatchAnalysis`
3. `ChangeLogItem`
4. `ResumeRewriteResult`
5. `TruthfulnessCheckResult`
6. `OptimizationResult`

当前 `OptimizationResult`：

```python
class OptimizationResult(BaseModel):
    structured_profile: StructuredProfile
    jd_analysis: JDAnalysis
    match_analysis: MatchAnalysis
    optimized_resume: str
    change_log: list[ChangeLogItem]
    follow_up_questions: list[str]
```

## 6. LLM 与工具链

### Task 2.1 配置管理

文件：

```text
app/config.py
```

环境变量：

```env
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=your_api_key
LLM_MODEL=gpt-4.1-mini
LLM_TEMPERATURE=0.2
LLM_TIMEOUT=60
```

### Task 2.2 LLM 抽象接口

文件：

```text
app/llm/base.py
```

要求：

1. Agent 只依赖抽象协议
2. 支持普通 chat
3. 支持 tool calling

### Task 2.3 OpenAI-compatible Client

文件：

```text
app/llm/openai_compatible_client.py
```

当前要求：

1. 支持自定义 `base_url`
2. 支持自定义 `model`
3. 支持超时
4. 支持清晰错误处理
5. 支持 tool calling
6. 支持基础重试

## 7. Prompt 与工具

### Task 3.1 JSON 解析工具

文件：

```text
app/utils/json_utils.py
```

要求：

1. 支持纯 JSON
2. 支持 ```json code block
3. 支持混合文本中提取 JSON
4. 解析失败时抛清晰错误

### Task 3.2 `MaterialStructurer` Prompt

要求：

1. 不编造
2. 重要字段尽量给 evidence
3. 输出符合 `StructuredProfile`
4. 当前已结合 tool calling 和 schema 约束

### Task 3.3 `JDAnalyzer` Prompt

输出字段必须包含：

1. `target_role`
2. `seniority`
3. `core_responsibilities`
4. `required_skills`
5. `preferred_skills`
6. `keywords`
7. `hidden_expectations`

### Task 3.4 `MatchAnalyzer` Prompt

当前职责已经更新，不再分析 `resume_analysis`。

它现在负责：

1. 从 `structured_profile` 找出匹配 JD 的内容
2. 找出可写入简历的补充内容
3. 找出 JD 缺失项
4. 输出风险点与组织策略

### Task 3.5 `ResumeRewriter` Prompt

当前输入：

1. `request`
2. `jd_analysis`
3. `structured_profile`
4. `match_analysis`

要求：

1. 只使用有依据的内容
2. 不把所有素材硬塞进简历
3. 输出 `optimized_resume` 和 `change_log`

### Task 3.6 `TruthfulnessGuard` Prompt

职责：

1. 检查改写后的简历是否有依据
2. 高风险内容不能进入最终简历
3. 缺少证据的内容进入 `follow_up_questions`

## 8. Agent 模块任务

### Task 4.1 `MaterialStructurer`

文件：

```text
app/agents/material_structurer.py
```

接口：

```python
def structure_materials(
    llm: LLMClientProtocol,
    current_resume: str,
    experience_materials_raw: str,
) -> StructuredProfile:
    ...
```

### Task 4.2 `JDAnalyzer`

文件：

```text
app/agents/jd_analyzer.py
```

接口：

```python
def analyze_jd(llm: LLMClientProtocol, job_description: str) -> JDAnalysis:
    ...
```

### Task 4.3 `MatchAnalyzer`

文件：

```text
app/agents/match_analyzer.py
```

当前接口：

```python
def analyze_match(
    llm: LLMClientProtocol,
    jd_analysis: JDAnalysis,
    structured_profile: StructuredProfile,
) -> MatchAnalysis:
    ...
```

验收标准：

1. 输出匹配点、缺失信息、风险点、可补内容
2. 只基于 `jd_analysis` 和 `structured_profile`
3. 能识别哪些素材适合写进简历

### Task 4.4 `ResumeRewriter`

文件：

```text
app/agents/resume_rewriter.py
```

当前接口：

```python
def rewrite_resume(
    llm: LLMClientProtocol,
    request: OptimizeResumeRequest,
    jd_analysis: JDAnalysis,
    structured_profile: StructuredProfile,
    match_analysis: MatchAnalysis,
) -> ResumeRewriteResult:
    ...
```

### Task 4.5 `TruthfulnessGuard`

文件：

```text
app/agents/truthfulness_guard.py
```

接口：

```python
def check_truthfulness(
    llm: LLMClientProtocol,
    draft_resume: str,
    current_resume: str,
    experience_materials_raw: str,
    structured_profile: StructuredProfile,
    change_log: list[ChangeLogItem],
) -> TruthfulnessCheckResult:
    ...
```

### Task 4.6 `KeywordCoverageChecker`

文件：

```text
app/agents/keyword_checker.py
```

接口：

```python
def check_keyword_coverage(
    optimized_resume: str,
    jd_analysis: JDAnalysis,
) -> dict:
    ...
```

### Task 4.7 `OutputFormatter`

文件：

```text
app/agents/output_formatter.py
```

职责：

1. 汇总最终 API 响应
2. 保证输出包含四个核心字段

## 9. API 实现

### Task 5.1 FastAPI 应用

文件：

```text
app/main.py
```

当前核心接口：

1. `GET /health`
2. `POST /optimize_resume`

### Task 5.2 `/optimize_resume` 编排

当前流程：

```python
structured_profile, jd_analysis = await asyncio.gather(
    structure_materials_async(...),
    analyze_jd_async(...),
)

match_analysis = analyze_match(...)
rewrite_result = rewrite_resume(...)
truthfulness_result = check_truthfulness(...)
keyword_result = check_keyword_coverage(...)
final_result = format_output(...)
```

### Task 5.3 错误处理

当前需要处理：

1. 输入为空
2. LLM API Key 缺失
3. LLM 调用失败
4. LLM 输出不是合法 JSON
5. Schema 校验失败

错误响应统一包含：

```json
{
  "error_code": "...",
  "message": "..."
}
```

## 10. 测试与示例

### Task 6.1 示例数据

文件：

1. `examples/sample_jd.txt`
2. `examples/sample_current_resume.md`
3. `examples/sample_experience_materials.txt`
4. `examples/sample_response.json`

### Task 6.2 API 测试

文件：

```text
tests/test_api.py
```

### Task 6.3 Agent 测试

当前重点测试模块：

1. `MaterialStructurer`
2. `JDAnalyzer`
3. `MatchAnalyzer`
4. `TruthfulnessGuard`

## 11. 当前推荐优化方向

后续如果继续优化，优先级建议：

1. 压缩 `analyze_match` 输入上下文
2. 压缩 `rewrite_resume` 输入上下文
3. 压缩 `check_truthfulness` 输入上下文
4. 继续扩展缓存
5. 评估后半段并行化

## 12. 最小可运行版本定义

当前最小可运行版本必须满足：

1. 可以启动服务：

```bash
uvicorn app.main:app --reload
```

2. 可以调用：

```text
POST /optimize_resume
```

3. 输入：

```json
{
  "job_description": "...",
  "current_resume": "...",
  "experience_materials_raw": "..."
}
```

4. 输出至少包含：

```json
{
  "structured_profile": {},
  "optimized_resume": "...",
  "change_log": [],
  "follow_up_questions": []
}
```

5. 不允许输出明显无依据的编造内容
