---
name: resume-auto-apply
description: >-
  End-to-end job application workflow: collect and validate candidate profile
  (name, Chinese ID card, phone, email, education, internships, projects, resume PDF),
  recommend matching companies and official career-site positions, and automate
  official website form-filling and submission using win-desktop-mcp desktop browser
  control with clean pause-and-resume for SMS verification codes.
---

# 智能简历推荐与招聘官网一键投递 (Resume Auto-Apply)

本技能将本地求职档案管理、公司与岗位推荐、桌面浏览器自动化（Windows 推荐 `win-desktop-mcp`）以及「短信验证码人机协同暂停-续传」串联为完整的一键投递闭环。

## 核心工具与目录

- CLI / Web 工具脚本（相对本技能目录）：[job_apply_tool.py](./scripts/job_apply_tool.py)（安装为包后也可直接运行 `resume-auto-apply`）
- 候选人档案存储：`~/.gemini/job-apply/profile.json`（仅存本机，严禁上传或提交至代码仓库）
- 投递台账存储：`~/.gemini/job-apply/applications.json`
- 自定义公司入口：`~/.gemini/job-apply/custom_portals.json`
- 招聘官网特征库：[portals.json](./references/portals.json)
- 官网字段映射规范：[field_mapping.md](./references/field_mapping.md)

---

## 执行流程（6 个阶段）

### 阶段 1：收集并校验候选人档案

1. 先运行本技能同目录下的 `scripts/job_apply_tool.py` 检查本机档案状态（或直接执行 `resume-auto-apply validate`）：
   ```powershell
   python "./scripts/job_apply_tool.py" validate
   ```
   *(若从全局插件目录调用，路径为 `~/.gemini/config/plugins/resume-auto-apply/skills/resume-auto-apply/scripts/job_apply_tool.py`)*
2. 若尚未建档或信息不全，支持以下 3 种零门槛录入方式：
   - **对话直接粘贴**：让用户发送简历全文或口述关键信息（姓名、手机号、邮箱、身份证号、学校专业起止时间、GPA、实习/项目经历、期望岗位与城市、简历 PDF 路径），由你整理为符合 `profile.json` 结构的 JSON 并通过 `import-json` 写入。
   - **解析本地简历文件**：若用户提供 `.docx` / `.md` / `.txt` / `.pdf` 路径，先运行 `extract-text <路径>` 提取文本再补齐缺失项。
   - **启动本地可视化填报页**：以 `IsDaemon=true` 启动：
     ```powershell
     python "./scripts/job_apply_tool.py" ui --port 18765
     ```
     页面支持一键「导入脱敏示例档案」、网页上传旧简历自动提取文本、以及「一键生成简历」。
3. 校验注意与「无简历自动生成」：
   - 若候选人**没有现成简历文件**（`resume_pdf` 为空或用户表示“我没有简历”），直接衔接同插件下的 **`resume-builder`** 技能（按 STAR 法则润色描述并运行 `generate-resume` 一键生成高清 A4 PDF + Word 简历，并自动写入 `profile.resume_pdf`）。
   - 投递**银行/国企/部分大厂校招**时，`id_number`（18 位身份证号）、`political_status`、`english.cet4_score/cet6_score` 往往必填；常规互联网厂若缺身份证号也可先推荐，但需提前提醒。

---

### 阶段 2：智能推荐公司与岗位

1. 运行本地匹配引擎获取高契合度公司清单与官网入口：
   ```powershell
   python "./scripts/job_apply_tool.py" recommend --top 10
   ```
2. 若用户需要最新在招具体岗位 JD（例如“2027 届秋招后端”“上海大模型实习”），结合 `search_web` 检索当前开放批次的真实职位链接，不要凭记忆编造截止日期或具体岗号。
3. 向用户输出清晰推荐表（序号 | 公司名称 | 推荐岗位 | 招聘类型 | 匹配理由 | 官网入口 | 缺项提醒）并**等待用户确认投递范围**。

---

### 阶段 3：打开招聘官网（优先 `win-desktop-mcp` 桌面浏览器）

- **Windows + `win-desktop-mcp`（推荐）**：直接操作本机 Microsoft Edge / Chrome，保留登录 Cookie 并原生处理 Windows 文件上传对话框：
  1. 若 Edge 未打开目标网址，使用 `desktop_windows(action="launch", command="msedge.exe", args=["--force-renderer-accessibility", "<目标官网URL>"], wait_window=true, snapshot=true)`；若 Edge 已运行，使用 `focus` + `desktop_batch`（`Ctrl+L` → `type` URL → `Enter` → `wait_stable`）。
  2. 遵守 `win-desktop-fast` 规则：批量动作一次 `desktop_batch` 完成；默认 `include_screenshot=False`；中文/长文本用 `method="paste"`；UIA 树不足时用 `desktop_ocr`。
- **非 Windows 或未启用 `win-desktop-mcp`**：回退使用内置 `browser` 子代理打开官网完成检索/填表（遇验证码或本地文件上传受限时明确提示用户配合操作）。

---

### 阶段 4：短信验证码登录协作协议（关键）

当页面出现手机验证码登录时，严格按以下步骤执行：

1. 使用 `desktop_batch` 填入 `profile.basic.phone`、勾选协议（如有），并点击「获取验证码」/「发送验证码」。
2. **立即检查是否触发人机验证**：若页面出现**图形验证码、滑块拼图、点选文字或 Cloudflare Turnstile** 等任何反爬校验：**严禁尝试自动破解、计算或绕过**！
3. **立即暂停并在对话中回复用户**（不要空转等待）：
   > 「已向 **138\*\*\*\*1234** 发送【**{公司名}**】官网登录验证码。请你在浏览器窗口中顺便完成如有的人机滑块/图形验证，并直接在这里回复我收到的**短信验证码**，我收到后立刻继续自动填表和投递。」
4. 用户回复验证码后，切回浏览器填入验证码、点击登录并确认跳转成功。

---

### 阶段 5：自动填表、PDF 简历上传与投递

参照 [field_mapping.md](./references/field_mapping.md) 映射字段：

1. **优先利用「上传/解析简历」**：先上传 `profile.resume_pdf` 触发官网自动解析（Windows「打开」文件对话框用 `desktop_batch` 填入完整路径并回车），再补全缺失项。
2. **逐段核对并补全剩余字段**：核对基础信息、教育时间线与 GPA、实习/项目职责、技能与自我评价；学校/城市联想框输入后 `sleep(400ms)` 点选联想项。
3. **最终提交安全门禁**：检查必填项无报错；若系统提示「本批次仅可投递 N 个志愿且不可修改」或存在未预填主观开放题（超过 100 字），**先向用户确认再提交**；否则按一键投递指示提交并等待「投递成功」提示。

---

### 阶段 6：记录台账并准备下一家

每次投递后立即更新本地台账（同公司同岗位的 `pending_sms`/`filled` 记录会自动更新为最新状态）：

```powershell
python "./scripts/job_apply_tool.py" log --company "<公司>" --role "<岗位>" --url "<URL>" --status submitted --notes "<备注>"
```

批量投递时逐家推进并汇总台账（已投递 / 待验证码 / 需手动处理），保证全程可断点续投、不重复投递。
