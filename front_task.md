# front_task.md：JD Resume Agent 前端实现任务单

## 1. 说明

当前 `task.md` 的第一版边界只覆盖后端 API。本文件单独描述一个最小可用前端的实现计划，用来在不改变后端主链路的前提下，为当前项目补一个可交互的 Web 界面。

本文件的目标不是做完整前端产品，而是做一个：

1. 可本地运行
2. 可直接调用 `/optimize_resume`
3. 可展示核心结果
4. 便于调试和演示

的最小前端。

## 2. 当前后端链路

前端最终对接的核心接口是：

```text
POST /optimize_resume
```

它返回的当前核心字段为：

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

前端第一版必须围绕这组字段来设计。

## 3. 技术方案

第一版前端采用：

1. FastAPI 静态页面
2. `HTML + CSS + Vanilla JS`

原因：

1. 不需要新建 React / Vue 工程
2. 与当前 FastAPI 项目集成最简单
3. 实现成本低
4. 更适合当前 MVP 阶段

## 4. 目录规划

建议新增：

```text
app/
  static/
    index.html
    styles.css
    app.js
```

职责划分：

1. `index.html`
   - 页面结构
2. `styles.css`
   - 页面样式
3. `app.js`
   - 表单读取、API 调用、结果渲染、错误处理

## 5. 实现总顺序

建议按下面 6 个步骤实现，不要跳步骤。

### Step 1：先把页面入口挂起来

目标：

1. 新建前端静态文件
2. 修改 `app/main.py`
3. 浏览器访问 `/` 能看到页面

这一阶段先不要求有完整表单，也不要求能发请求。

输出：

1. 一个可打开的空白或占位页面
2. 后端静态资源挂载成功

依赖：

1. 无

验收标准：

1. 启动后端后访问 `http://127.0.0.1:8000/`
2. 页面能正常加载

---

### Step 2：实现输入表单

目标：

把前端最基本的输入区域搭起来。

必须包含：

1. `job_description`
2. `current_resume`
3. `experience_materials_raw`

建议同时加：

1. `target_language`
2. `resume_style`
3. `output_format`

这一阶段先只完成：

1. 页面布局
2. 文本框
3. 按钮

先不要求真正调用 API。

输出：

1. 左侧输入区
2. `开始优化` 按钮

依赖：

1. Step 1 已完成

验收标准：

1. 页面可填写三段核心输入
2. 页面布局不混乱

---

### Step 3：接通 `/optimize_resume`

目标：

让前端真正发请求到后端。

需要在 `app.js` 里完成：

1. 读取表单值
2. 组装 JSON 请求体
3. 调用 `POST /optimize_resume`
4. 显示加载状态
5. 处理成功和失败响应

这一阶段先不追求好看的展示，只要能拿到结果即可。

输出：

1. 成功请求
2. 基本错误提示

依赖：

1. Step 2 已完成

验收标准：

1. 点击按钮后能真实调用后端
2. 后端报错时能看到 `error_code` 和 `message`
3. 成功时能拿到 JSON 结果

---

### Step 4：先展示主结果

目标：

优先把用户最关心的结果展示出来。

优先展示：

1. `optimized_resume`
2. `change_log`
3. `follow_up_questions`

推荐展示方式：

1. `optimized_resume`
   - 大文本区域
2. `change_log`
   - 卡片列表
3. `follow_up_questions`
   - 问题列表

这一阶段不要先做调试 JSON 面板，先把主结果体验做好。

输出：

1. 右侧主结果区

依赖：

1. Step 3 已完成

验收标准：

1. 用户能直接看到优化后的简历
2. 用户能看懂改了什么
3. 用户能看懂还缺哪些信息

---

### Step 5：补调试分析面板

目标：

把后端分析结果也可视化出来，便于调试。

展示：

1. `structured_profile`
2. `jd_analysis`
3. `match_analysis`

建议方式：

1. 折叠面板
2. `pre` 标签展示格式化 JSON

这一阶段是“调试友好化”，不是主体验优先级。

输出：

1. 调试面板区

依赖：

1. Step 4 已完成

验收标准：

1. 可以展开查看三份结构化分析结果
2. 不影响主结果阅读

---

### Step 6：最后做交互和体验优化

目标：

让页面更顺手、更适合演示。

建议补这些：

1. 加载中动画或状态提示
2. 请求耗时显示
3. 错误卡片样式
4. `optimized_resume` 复制按钮
5. 风险等级颜色区分
6. 移动端单栏适配

这一阶段不改核心逻辑，只做体验增强。

输出：

1. 更可用的前端 Demo

依赖：

1. Step 5 已完成

验收标准：

1. 桌面端和移动端都基本可用
2. 错误和加载状态清晰
3. Demo 可直接用于演示

## 6. 为什么这样分批

这样拆的好处是：

1. 每一步都能独立验收
2. 页面不会一开始就过度复杂
3. 出问题时容易定位
4. 你可以随时停在某一步，仍然有一个可工作的版本

## 7. 每一步对应修改文件

### Step 1

修改：

1. `app/main.py`
2. `app/static/index.html`
3. `app/static/styles.css`
4. `app/static/app.js`

### Step 2

主要修改：

1. `app/static/index.html`
2. `app/static/styles.css`

### Step 3

主要修改：

1. `app/static/app.js`

### Step 4

主要修改：

1. `app/static/index.html`
2. `app/static/app.js`
3. `app/static/styles.css`

### Step 5

主要修改：

1. `app/static/index.html`
2. `app/static/app.js`
3. `app/static/styles.css`

### Step 6

主要修改：

1. `app/static/styles.css`
2. `app/static/app.js`

## 8. 推荐页面结构

第一版推荐采用：

```text
页面
  顶部标题区
  主体双栏
    左栏：输入区
    右栏：结果区
      主结果
      调试结果
```

具体顺序建议：

1. 顶部标题
2. 输入区
3. 操作区
4. `optimized_resume`
5. `change_log`
6. `follow_up_questions`
7. `structured_profile / jd_analysis / match_analysis`

## 9. 最小可运行前端定义

最小可运行前端必须满足：

1. 访问 `/` 能打开页面
2. 能填写三段核心输入：
   - `job_description`
   - `current_resume`
   - `experience_materials_raw`
3. 能调用 `POST /optimize_resume`
4. 能显示：
   - `optimized_resume`
   - `change_log`
   - `follow_up_questions`
5. 请求失败时能展示：
   - `error_code`
   - `message`

## 10. 当前推荐执行方式

如果现在开始做，建议严格按这个顺序推进：

1. 先做 Step 1
2. 再做 Step 2
3. 再做 Step 3
4. 主结果先做 Step 4
5. 调试区再做 Step 5
6. 最后做 Step 6

不要一开始就同时做页面样式、API、结果渲染和调试面板，这样会增加返工成本。
