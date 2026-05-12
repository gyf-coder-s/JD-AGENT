# design.md：JD 驱动简历优化 Agent 设计文档

## 1. 项目概述

本项目是一个基于 FastAPI 的后端服务，用于根据目标岗位 JD 自动生成更贴合岗位要求的简历版本。

用户输入三段文本：

1. `job_description`
2. `current_resume`
3. `experience_materials_raw`

系统使用 OpenAI-compatible LLM 完成：

1. 完整经历素材结构化
2. JD 结构化分析
3. JD 与结构化素材匹配分析
4. 简历改写
5. 真实性校验
6. 关键词覆盖检查
7. 最终结果组装

第一版只做后端 API，不做前端，不做 PDF / DOCX 解析，不做数据库持久化。

## 2. 设计约束

### 2.1 产品边界

第一版只支持：

1. FastAPI 后端 API
2. 文本输入
3. OpenAI-compatible LLM
4. JD 分析
5. 完整经历素材库结构化
6. JD 驱动的素材筛选与简历改写
7. 真实性校验

第一版不做：

1. 前端页面
2. 用户登录
3. PDF / DOCX 上传解析
4. DOCX 导出
5. 数据库存储
6. 自动投递
7. 多岗位批量优化

### 2.2 强真实性约束

系统不得编造以下内容：

1. 工作经历
2. 项目经历
3. 科研经历
4. 学历
5. 公司或学校名称
6. 奖项、证书、竞赛结果
7. 技能栈
8. 量化指标
9. 时间信息

所有优化后的表述必须能从以下来源之一找到依据：

1. `current_resume`
2. `experience_materials_raw`
3. `structured_profile.evidence_map`

如果没有依据：

1. 不写入最终 `optimized_resume`
2. 放入 `follow_up_questions`
3. 必要时放入 `risk_points`

## 3. 输入输出设计

### 3.1 输入

请求体：

```json
{
  "job_description": "目标岗位 JD",
  "current_resume": "当前简历文本",
  "experience_materials_raw": "完整经历素材库文本",
  "target_language": "zh",
  "resume_style": "balanced",
  "output_format": "markdown",
  "position_level": "auto",
  "constraints": {}
}
```

其中前三个字段必填：

1. `job_description`
2. `current_resume`
3. `experience_materials_raw`

### 3.2 最终输出

当前最终 API 响应结构为：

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

核心字段说明：

1. `structured_profile`
   从当前简历和完整素材库中抽取出的结构化候选人画像。
2. `jd_analysis`
   从 JD 中抽取出的目标岗位结构化要求。
3. `match_analysis`
   从 `structured_profile` 中找出匹配 JD 的内容、可补入简历的内容、缺失项与风险项。
4. `optimized_resume`
   优化后的简历文本。
5. `change_log`
   改写记录，每条包含 before / after / reason / evidence / risk_level。
6. `follow_up_questions`
   需要用户补充确认的问题。

### 3.3 与旧版本的差异

当前版本已经移除：

1. `ResumeParser`
2. `resume_analysis`

原因是当前链路不再单独分析“当前简历已有内容”，而是直接基于：

1. `JDAnalysis`
2. `StructuredProfile`

完成素材筛选与简历组织分析。

## 4. 核心业务流程

### 4.1 当前主链路

```text
用户输入 JD + 当前简历 + 完整经历素材库
    -> 输入校验
    -> 并行执行：
       - MaterialStructurer：结构化完整经历素材
       - JDAnalyzer：分析岗位 JD
    -> MatchAnalyzer：从 StructuredProfile 中筛选匹配 JD 的内容
    -> ResumeRewriter：生成优化后的简历初稿
    -> TruthfulnessGuard：真实性校验
    -> KeywordCoverageChecker：关键词覆盖检查
    -> OutputFormatter：组装最终响应
    -> 返回结果
```

### 4.2 编排伪代码

```python
structured_profile, jd_analysis = await asyncio.gather(
    structure_materials_async(...),
    analyze_jd_async(...),
)

match_analysis = analyze_match(
    llm=llm,
    jd_analysis=jd_analysis,
    structured_profile=structured_profile,
)

rewrite_result = rewrite_resume(
    llm=llm,
    request=request,
    jd_analysis=jd_analysis,
    structured_profile=structured_profile,
    match_analysis=match_analysis,
)

truthfulness_result = check_truthfulness(
    llm=llm,
    draft_resume=rewrite_result.optimized_resume,
    current_resume=request.current_resume,
    experience_materials_raw=request.experience_materials_raw,
    structured_profile=structured_profile,
    change_log=rewrite_result.change_log,
)

keyword_result = check_keyword_coverage(
    optimized_resume=truthfulness_result.optimized_resume,
    jd_analysis=jd_analysis,
)

final_result = format_output(
    structured_profile=structured_profile,
    jd_analysis=jd_analysis,
    match_analysis=match_analysis,
    optimized_resume=truthfulness_result.optimized_resume,
    change_log=truthfulness_result.change_log,
    follow_up_questions=truthfulness_result.follow_up_questions,
    keyword_result=keyword_result,
)
```

## 5. 模块设计

### 5.1 MaterialStructurer

文件：

```text
app/agents/material_structurer.py
```

职责：

1. 接收 `current_resume` 与 `experience_materials_raw`
2. 抽取教育、技能、项目、科研、实习、工作、奖项、竞赛、社会经历等
3. 生成 `StructuredProfile`
4. 尽量为重要字段生成 `evidence_map`
5. 不确定信息放入 `uncertain_information`

### 5.2 JDAnalyzer

文件：

```text
app/agents/jd_analyzer.py
```

职责：

1. 解析目标岗位
2. 提取岗位级别
3. 提取职责、必备技能、加分技能
4. 提取关键词与隐性要求
5. 输出 `JDAnalysis`

### 5.3 MatchAnalyzer

文件：

```text
app/agents/match_analyzer.py
```

当前职责：

1. 只分析 `JDAnalysis` 与 `StructuredProfile`
2. 找出与 JD 强匹配的内容
3. 找出虽然不是最强匹配、但适合写入简历的补充内容
4. 找出缺失且不能编造的信息
5. 给出 `risk_points` 和 `optimization_strategy`

注意：

1. 它不再依赖 `ResumeParser`
2. 它不再分析单独的 `resume_analysis`

### 5.4 ResumeRewriter

文件：

```text
app/agents/resume_rewriter.py
```

职责：

1. 基于 `request`、`jd_analysis`、`structured_profile`、`match_analysis`
2. 选择最相关素材
3. 生成优化后的完整简历
4. 生成 `change_log`

### 5.5 TruthfulnessGuard

文件：

```text
app/agents/truthfulness_guard.py
```

职责：

1. 检查改写后的简历是否有依据
2. 基于 `current_resume`、`experience_materials_raw`、`structured_profile`、`change_log`
3. 清理高风险表述
4. 生成 `follow_up_questions`

### 5.6 KeywordCoverageChecker

文件：

```text
app/agents/keyword_checker.py
```

职责：

1. 规则统计 JD 关键词覆盖情况
2. 输出 covered / missing

### 5.7 OutputFormatter

文件：

```text
app/agents/output_formatter.py
```

职责：

1. 汇总最终结果
2. 保证响应结构稳定

## 6. 性能设计

### 6.1 当前已实现的性能优化

1. `structure_materials` 与 `analyze_jd` 并行执行
2. 前两步支持进程内缓存
3. 关键词覆盖检查采用规则实现，不额外调用 LLM

### 6.2 当前未实现但可继续优化

1. `analyze_match` 输入压缩
2. `rewrite_resume` 输入压缩
3. `check_truthfulness` 输入压缩
4. 更细粒度缓存

## 7. 最小可运行定义

当前最小可运行版本需要满足：

1. 能启动 FastAPI 服务
2. 能调用 `POST /optimize_resume`
3. 能返回：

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

4. 不输出明显无依据的编造内容
