# AGENTS.md

你正在开发一个 JD 驱动的简历自动调整 Agent。

## 必须先阅读

开始任何编码前，必须先阅读：

- design.md
- task.md

不要自行改变需求范围。

## 项目目标

实现一个 FastAPI 后端服务。

用户输入：

- job_description
- current_resume
- experience_materials_raw

系统输出必须包含：

- structured_profile
- optimized_resume
- change_log
- follow_up_questions

## 第一版边界

第一版只做：

- FastAPI 后端 API
- 文本输入
- OpenAI-compatible LLM Client
- JD 分析
- 当前简历分析
- 完整经历素材库结构化
- 简历改写
- 真实性校验

第一版不做：

- 前端页面
- PDF 解析
- DOCX 解析
- 数据库存储
- 登录系统
- 自动投递
- 多岗位批量生成

## 强约束

不得编造：

- 工作经历
- 项目经历
- 科研经历
- 学历
- 公司
- 学校
- 证书
- 奖项
- 技能栈
- 量化指标
- 排名
- 时间
- 论文发表状态

所有优化内容必须能从 current_resume、experience_materials_raw 或 evidence_map 中找到依据。

如果没有依据，不要写入 optimized_resume，应该进入 follow_up_questions。

## 开发方式

必须严格按照 task.md 的 Phase 顺序开发。

每次只做一个 Phase 或一个 Task。

不要一次性实现整个项目。

每个阶段完成后必须说明：

1. 修改了哪些文件
2. 为什么这样实现
3. 如何运行或测试
4. 是否还有未完成事项

## 测试要求

优先使用 pytest。

如果当前阶段还不能调用真实 LLM，可以使用 mock LLM。

不要依赖真实 API Key 才能运行基础测试。

## 代码风格

- Python 代码保持清晰、可维护。
- Agent 模块只依赖 LLMClientProtocol。
- 不要在代码中硬编码 API Key。
- 错误响应不能泄露敏感信息。