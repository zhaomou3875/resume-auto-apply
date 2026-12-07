# resume-auto-apply — 智能简历生成、公司推荐与官网一键投递工具

[![CI](https://img.shields.io/badge/tests-unittest-blue)](#开发与测试)
[![Python](https://img.shields.io/badge/python-3.10%2B-green)](#快速开始)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)

**`resume-auto-apply`** 是一个**本地优先（Local-First）**的求职自动化工具与 Antigravity Skill 插件。它把「个人信息建档 → STAR 法则一键生成高清 PDF/Word 简历 → 企业官网智能匹配推荐 → 桌面浏览器自动填表与短信验证码人机协作 → 投递台账跟踪」打通成一条完整闭环。

---

## 核心特性

- **本地可视化控制台 + CLI**：零前端构建依赖，开箱即用。支持表单录入、一键导入脱敏示例档案、上传旧简历（`.docx`/`.pdf`/`.md`/`.txt`）提取文本并自动预填基础信息。
- **内置 `resume-builder` 一键生成专业简历**：没有现成简历也能一键生成 **现代深蓝版 / 经典黑白 ATS 版** 的 A4 高清 PDF（优先 Edge/Chrome Headless 渲染文字可选中 PDF，`reportlab` 自动兜底）、Word（`.docx`）、HTML 与 Markdown，并自动绑定附件路径。
- **隐私数据不出本机**：身份证号（支持 GB 11643-1999 校验码校验与性别/生日自动推导）、手机号、紧急联系人仅存储在本地 `~/.gemini/job-apply/profile.json`，生成对外简历时自动屏蔽敏感证件字段。
- **企业与岗位匹配引擎**：内置 23 家主流互联网 / AI 大模型 / 硬件 / 车企 / 银行 / 央企官方招聘入口与 ATS 特征库（[portals.json](./skills/resume-auto-apply/references/portals.json)），同时支持在页面新增自定义目标公司。
- **桌面浏览器自动化 + 短信验证码暂停协议**：配合 Windows 桌面 MCP（如 `win-desktop-mcp`）直接操作 Edge/Chrome 官网页面、上传本地 PDF 简历；遇到手机短信验证码或滑块/图形验证时**严格暂停交由用户处理，不尝试绕过反爬/验证码**，用户回复验证码后立即接续填表投递。
- **投递记录台账**：支持状态流转（`pending_sms` / `pending_captcha` / `filled` / `submitted` / `failed` / `skipped`）、手动调整、防重复提醒与导出 CSV。

---

## 双模式工作流（独立使用 / AI IDE 全自动均支持）

1. **纯独立模式（无需任何 AI IDE）**：`本地 Web 控制台` + `Chrome/Edge 一键填表扩展（browser_extension/）` —— 建档、STAR 简历排版导出 PDF/Word、公司匹配、打开官网手动完成短信登录后**点一下扩展图标自动填充所有网申字段**并记入台账。
2. **AI IDE 全自动模式（Antigravity + `win-desktop-mcp`）**：保留完整智能协作 —— AI 帮你用 STAR 法则改写润色经历、联网搜索最新在招职位、操作桌面浏览器自动上传 PDF 与逐页填表，并在短信验证码环节暂停等你回复后继续提交。

```mermaid
flowchart LR
    A[建档/上传旧简历/导入示例] --> B{已有 PDF 简历?}
    B -- 无 --> C[resume-builder: 生成 PDF/DOCX]
    B -- 有 --> D[校验必填项与身份证/手机号]
    C --> D
    D --> E[智能推荐公司 & 官网入口]
    E --> F1[纯独立模式: 浏览器扩展一键填表]
    E --> F2[AI IDE 模式: win-desktop-mcp + 短信暂停回填]
    F1 --> J[写入本地投递台账 applications.json]
    F2 --> J
```

---

## 快速开始

### 1. 环境准备

核心控制台与匹配引擎仅依赖 **Python 3.10+ 标准库** 即可运行；如需生成 `.docx`、使用 `reportlab` PDF 兜底或提取 `.pdf` 文本，建议安装可选依赖：

```bash
pip install -e ".[full]"
```

*(如不安装可编辑包，也可直接用 `python skills/resume-auto-apply/scripts/job_apply_tool.py ...` 运行。)*

### 2. 启动本地可视化控制台

```bash
resume-auto-apply ui
# 或不安装直接运行：
python skills/resume-auto-apply/scripts/job_apply_tool.py ui
```

启动后自动在浏览器打开 `http://127.0.0.1:18765/`（若端口被系统占用会自动切换可用端口）：
1. 可先点击顶部 **「导入脱敏示例档案」** 快速体验完整流程，或上传已有 `.docx`/`.pdf` 简历提取文字；
2. 填好信息后点击 **「一键生成简历 (PDF + Word)」** 即可预览/下载并自动绑定；
3. 切到 **「2. 公司与岗位推荐」** 查看匹配度、添加自定义公司，或复制一键投递指令发给 AI 助手。

### 3. 常用 CLI 命令

```bash
# 加载脱敏示例档案（或使用 init 创建空模板）
python skills/resume-auto-apply/scripts/job_apply_tool.py init --sample

# 校验档案完整度与身份证/手机号格式
python skills/resume-auto-apply/scripts/job_apply_tool.py validate

# 一键生成现代深蓝版 PDF/DOCX/HTML 简历并绑定到档案
python skills/resume-auto-apply/scripts/job_apply_tool.py generate-resume --template modern

# 推荐匹配公司与官网入口
python skills/resume-auto-apply/scripts/job_apply_tool.py recommend --top 10

# 记录 / 查看投递台账
python skills/resume-auto-apply/scripts/job_apply_tool.py log --company "字节跳动" --role "后端开发" --status submitted
python skills/resume-auto-apply/scripts/job_apply_tool.py history
```

### 4. 安装独立浏览器自动填表扩展（无需 AI IDE 也能一键填表）

1. 在 Edge 打开 `edge://extensions`（或 Chrome 打开 `chrome://extensions`），打开右上角 **「开发人员模式」**；
2. 点击 **「加载解压缩的扩展」**，选择本仓库的 `browser_extension/` 目录（或在本地控制台「公司与岗位推荐」页点击 **「下载浏览器扩展 (.zip)」** 解压加载）；
3. 扩展会自动从 `http://127.0.0.1:18765` 同步你的档案（未开控制台时也可直接在扩展弹窗选择本地 `profile.json` 缓存）。登录任意招聘官网后点击扩展弹窗的 **「一键自动填充当前招聘页」** 即可。

---

## 作为 Antigravity Plugin 安装（AI IDE 全自动模式）

1. 运行同步安装脚本，将本仓库安装到 `~/.gemini/config/plugins/resume-auto-apply`：
   ```bash
   python install_plugin.py
   ```
2. **（Windows 桌面官网自动填表推荐）** 在 `~/.gemini/config/mcp_config.json` 中配置 `win-desktop-mcp`（可选）：
   ```json
   {
     "mcpServers": {
       "win-desktop-mcp": {
         "command": "D:\\win-desktop-mcp\\.venv\\Scripts\\win-desktop-mcp.exe",
         "args": []
       }
     }
   }
   ```
   *(非 Windows 环境或未配置 `win-desktop-mcp` 时，仍可使用本地 Web 控制台、简历生成、推荐引擎与内置浏览器能力。)*

---

## 目录结构

```text
resume-auto-apply/
├── plugin.json                                     # Antigravity 插件清单
├── pyproject.toml                                  # Python 包与可选依赖配置
├── install_plugin.py                               # 同步安装至 ~/.gemini/config/plugins/
├── LICENSE                                         # MIT License
├── .github/workflows/ci.yml                        # GitHub Actions 跨平台测试
├── assets/logo.svg                                 # 插件图标
├── browser_extension/                              # 独立 Edge/Chrome Manifest V3 自动填表扩展
├── examples/sample_profile.json                    # 脱敏示例档案
├── skills/
│   ├── resume-auto-apply/
│   │   ├── SKILL.md                                # 官网一键投递完整工作流规范
│   │   ├── references/
│   │   │   ├── portals.json                        # 23+ 主流招聘官网与 ATS 特征库
│   │   │   └── field_mapping.md                    # 常见网申字段同义词映射表
│   │   └── scripts/
│   │       ├── profile_core.py                     # 档案校验、简历解析、推荐引擎与台账
│   │       ├── resume_generator.py                 # 多模板 HTML/PDF/DOCX/MD 生成器
│   │       ├── web_ui.py                           # 本地 Web 控制台与 HTTP API
│   │       └── job_apply_tool.py                   # CLI 入口
│   └── resume-builder/
│       └── SKILL.md                                # STAR 法则简历制作与润色技能
└── tests/
    └── test_job_apply_tool.py                      # 核心逻辑、生成器与 HTTP 接口单元测试
```

---

## 开发与测试

```bash
python -m unittest discover -s tests -v
```

---

## 隐私与合规声明

- **本地数据隔离**：候选人个人隐私信息默认仅保存在 `~/.gemini/job-apply/`，仓库 `.gitignore` 已屏蔽 `profile.json`、`applications.json`、`custom_portals.json` 与 `generated_resumes/`。
- **人机校验合规**：本工具仅辅助个人合法投递自己选择的招聘官网；遇到短信验证码、图形验证码、滑块或人机验证时，一律暂停交由用户本人完成，不包含任何破解或绕过反爬机制的功能。
