---
name: resume-builder
description: >-
  Generate a polished, ATS-friendly Chinese resume (PDF, DOCX, HTML, Markdown)
  from the candidate's structured profile or raw notes when they do not have an
  existing resume file, applying STAR-method bullet refinement and target-role
  keyword alignment, then automatically binding the generated PDF to profile.json.
---

# 智能简历一键制作与润色 (Resume Builder)

当求职者**没有现成简历**，或需要针对某个目标岗位**重新排版生成一份 ATS 友好的高清 PDF/Word 简历**时，按以下规范执行。

## 一、核心原则（成熟简历制作方法论）

1. **严禁虚构经历**：只能基于候选人提供的事实进行结构化提炼、动词强化与表达润色；缺少数据指标时保留动作与结果或提示用户补充，不要凭空捏造百分比。
2. **STAR 法则重构经历描述**：
   - 将平铺直叙的「负责某某模块」改写为：**`动作动词 + 业务场景/技术方案 + 量化/可验证结果`**。
   - 每段实习或核心项目控制在 **3~4 条** 精炼要点（每条换行输出，生成器会自动排版为清晰条目列表）。
3. **岗位关键词对齐（ATS 友好）**：
   - 对照目标岗位把 `skills` 与经历描述中的核心技术栈/方法论显性前置。
   - **敏感隐私隔离**：身份证号、政治面貌、紧急联系人等纯网申字段绝不会印在对外投递简历版面上。
4. **控制篇幅**：应届生/实习生优先控制在 **1 页 A4** 内。

---

## 二、执行步骤

1. **读取并核对档案内容**（通过同插件下 `../resume-auto-apply/scripts/job_apply_tool.py` 或 `resume-auto-apply` 命令）：
   ```powershell
   python "../resume-auto-apply/scripts/job_apply_tool.py" show --mask-id
   ```
   *(若从全局插件目录运行，对应脚本位于 `~/.gemini/config/plugins/resume-auto-apply/skills/resume-auto-apply/scripts/job_apply_tool.py`)*
2. **智能润色并回写（可选但推荐）**：
   - 若用户填写的 `internships[].description`、`projects[].description` 或 `self_evaluation` 过于简略，先按 STAR 法则润色为清晰的分行要点，征得用户确认后通过 `import-json` 写入 `profile.json`。
3. **一键生成多格式简历并自动绑定 `resume_pdf`**：
   ```powershell
   python "../resume-auto-apply/scripts/job_apply_tool.py" generate-resume --template modern --formats html,pdf,docx,md
   ```
   - `--template modern`：现代深蓝技术/通用版（默认）。
   - `--template classic`：经典黑白单栏 ATS 版（适合银行/国企/传统大厂）。
   - 优先调用本机 Edge/Chrome Headless 输出高清可选中文字的 A4 PDF（并带 `reportlab` 兜底），同时把生成的 `.pdf` 路径自动绑定到 `profile.resume_pdf`。
4. **交付与衔接投递**：告知生成文件路径（`.pdf` / `.docx` / `.html`），若需投递可直接衔接 `resume-auto-apply` 推荐公司并一键网申。
