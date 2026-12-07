from __future__ import annotations

import base64
import io
import json
import sys
import webbrowser
import zipfile
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import profile_core as core  # noqa: E402
import resume_generator as rg  # noqa: E402

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>简历档案与官网一键投递控制台</title>
  <style>
    :root {
      --bg: #f4f7fb; --card: #ffffff; --text: #0f172a; --muted: #64748b;
      --border: #e2e8f0; --primary: #2563eb; --primary-hover: #1d4ed8;
      --success: #059669; --warn: #d97706; --danger: #dc2626;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0; font-family: "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
      background: var(--bg); color: var(--text); line-height: 1.5;
    }
    header {
      background: linear-gradient(135deg, #1e3a8a, #2563eb 60%, #0ea5e9);
      color: #fff; padding: 18px 28px; display: flex; justify-content: space-between; align-items: center;
      box-shadow: 0 2px 12px rgba(37, 99, 235, 0.2); flex-wrap: wrap; gap: 12px;
    }
    header h1 { margin: 0; font-size: 20px; }
    header p { margin: 4px 0 0; font-size: 13px; opacity: 0.9; }
    .header-actions { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
    .badge {
      background: rgba(255,255,255,0.2); padding: 6px 12px; border-radius: 999px;
      font-size: 13px; font-weight: 600;
    }
    .container { max-width: 1120px; margin: 20px auto; padding: 0 18px 44px; }
    .tabs { display: flex; gap: 10px; margin-bottom: 18px; flex-wrap: wrap; }
    .tab-btn {
      border: 1px solid var(--border); background: var(--card); color: var(--text);
      padding: 10px 18px; border-radius: 10px; cursor: pointer; font-weight: 600; font-size: 14px;
    }
    .tab-btn.active { background: var(--primary); color: #fff; border-color: var(--primary); }
    .panel { display: none; }
    .panel.active { display: block; }
    .card {
      background: var(--card); border: 1px solid var(--border); border-radius: 14px;
      padding: 20px; margin-bottom: 16px; box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
    }
    .card h2 { margin: 0 0 14px; font-size: 16px; border-left: 4px solid var(--primary); padding-left: 10px; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }
    label { display: block; font-size: 12px; font-weight: 600; color: var(--muted); margin-bottom: 4px; }
    input, select, textarea {
      width: 100%; padding: 9px 11px; border: 1px solid var(--border); border-radius: 8px;
      font-size: 14px; font-family: inherit; background: #fff;
    }
    textarea { min-height: 82px; resize: vertical; }
    .btn {
      border: none; border-radius: 8px; padding: 9px 15px; font-size: 13.5px; font-weight: 600;
      cursor: pointer; background: var(--primary); color: #fff; display: inline-block; text-decoration: none;
    }
    .btn:hover { background: var(--primary-hover); }
    .btn-outline { background: #fff; color: var(--primary); border: 1px solid var(--primary); }
    .btn-success { background: var(--success); }
    .btn-danger { background: var(--danger); padding: 5px 10px; font-size: 12px; }
    .btn-light { background: rgba(255,255,255,0.18); color: #fff; border: 1px solid rgba(255,255,255,0.4); }
    .row-item {
      border: 1px dashed #cbd5e1; border-radius: 10px; padding: 14px; margin-bottom: 12px; background: #f8fafc;
    }
    .row-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; gap: 10px; flex-wrap: wrap; }
    .status-bar {
      display: flex; gap: 12px; align-items: center; flex-wrap: wrap;
      background: #eff6ff; border: 1px solid #bfdbfe; padding: 12px 16px; border-radius: 10px; margin-bottom: 16px;
    }
    .pill { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 12px; font-weight: 600; }
    .pill-ok { background: #d1fae5; color: #065f46; }
    .pill-warn { background: #fef3c7; color: #92400e; }
    .rec-card {
      border: 1px solid var(--border); border-radius: 12px; padding: 16px; margin-bottom: 12px;
      display: flex; justify-content: space-between; gap: 16px; flex-wrap: wrap; align-items: center;
    }
    .rec-meta { flex: 1; min-width: 260px; }
    .rec-actions { display: flex; flex-direction: column; gap: 8px; min-width: 190px; }
    .toast {
      position: fixed; right: 20px; bottom: 20px; background: #0f172a; color: #fff;
      padding: 12px 18px; border-radius: 10px; display: none; z-index: 999; font-size: 14px;
    }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--border); vertical-align: middle; }
    th { color: var(--muted); font-weight: 600; }
    details summary { cursor: pointer; font-weight: 600; color: var(--primary); }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>简历档案与官网一键投递控制台</h1>
      <p>本地存储 · 隐私不出本机 · 一键生成高清简历 · 智能推荐官网并配合短信验证码自动化投递</p>
    </div>
    <div class="header-actions">
      <button class="btn btn-light" onclick="importSample()">导入脱敏示例档案</button>
      <div class="badge" id="scoreBadge">档案完整度: --%</div>
    </div>
  </header>

  <div class="container">
    <div class="tabs">
      <button class="tab-btn active" onclick="switchTab('profile', this)">1. 个人与简历档案</button>
      <button class="tab-btn" onclick="switchTab('recommend', this)">2. 公司与岗位推荐</button>
      <button class="tab-btn" onclick="switchTab('history', this)">3. 投递记录台账</button>
    </div>

    <!-- Tab 1: Profile -->
    <div id="tab-profile" class="panel active">
      <div class="status-bar" id="validationBox">正在加载校验状态...</div>

      <div class="card" style="background:#f8fafc;">
        <div class="row-head" style="margin-bottom:4px;">
          <h2 style="margin:0;">已有简历文件？一键上传提取文字与联系信息</h2>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
            <input type="file" id="resumeUploadInput" accept=".pdf,.docx,.md,.txt" style="width:auto;padding:5px;" />
            <button class="btn btn-outline" onclick="uploadAndExtract()">提取并自动预填</button>
          </div>
        </div>
        <div id="extractResultBox" style="display:none;margin-top:10px;">
          <label>提取出的简历原文（可复制补充到下方经历或直接发给 AI 助手结构化解析）</label>
          <textarea id="extractedText" style="min-height:110px;font-size:12.5px;"></textarea>
        </div>
      </div>

      <div class="card">
        <h2>基础与实名信息（官网网申核心字段）</h2>
        <div class="grid">
          <div><label>姓名 *</label><input id="b_name" placeholder="张三" /></div>
          <div><label>性别</label><select id="b_gender"><option value="">自动/选择</option><option>男</option><option>女</option></select></div>
          <div><label>手机号 *（用于短信登录）</label><input id="b_phone" placeholder="13800138000" /></div>
          <div><label>常用邮箱 *</label><input id="b_email" placeholder="name@example.com" /></div>
          <div><label>身份证号（银行/国企/部分校招必填）</label><input id="b_id_number" placeholder="18位身份证号" /></div>
          <div><label>出生日期</label><input id="b_birthday" placeholder="YYYY-MM-DD" /></div>
          <div><label>政治面貌</label><select id="b_political"><option value="">请选择</option><option>共青团员</option><option>中共党员</option><option>中共预备党员</option><option>群众</option><option>民主党派</option></select></div>
          <div><label>籍贯 / 生源地</label><input id="b_hometown" placeholder="如：浙江省杭州市" /></div>
          <div><label>现居城市</label><input id="b_current_city" placeholder="如：北京市" /></div>
          <div><label>民族</label><input id="b_ethnicity" placeholder="汉族" /></div>
          <div><label>紧急联系人姓名</label><input id="b_em_name" placeholder="家人姓名" /></div>
          <div><label>紧急联系人关系</label><input id="b_em_rel" placeholder="父亲 / 母亲" /></div>
          <div><label>紧急联系人电话</label><input id="b_em_phone" placeholder="13900139000" /></div>
        </div>
      </div>

      <div class="card">
        <h2>求职意向与附件简历</h2>
        <div class="grid">
          <div><label>招聘类型</label><select id="p_type"><option>校招</option><option>实习</option><option>社招</option></select></div>
          <div><label>目标岗位 *（逗号分隔）</label><input id="p_roles" placeholder="后端开发, 大模型算法, Agent开发" /></div>
          <div><label>期望城市（逗号分隔）</label><input id="p_cities" placeholder="北京, 上海, 杭州, 深圳" /></div>
          <div><label>毕业年份</label><input id="p_grad" placeholder="如：2026" /></div>
          <div><label>最快到岗 / 实习时长</label><input id="p_avail" placeholder="随时到岗 / 可实习6个月" /></div>
          <div><label>期望薪资</label><input id="p_salary" placeholder="面议 或 20k-30k" /></div>
          <div><label>偏好行业（逗号分隔）</label><input id="p_industries" placeholder="互联网, AI大模型, 金融科技" /></div>
          <div><label>技能关键词（逗号分隔）</label><input id="skills" placeholder="Python, Java, Spring Boot, PyTorch, LLM, Go" /></div>
        </div>
        <div class="grid" style="margin-top:12px;">
          <div><label>附件简历 PDF 本地绝对路径</label><input id="resume_pdf" placeholder="留空可点下方「一键生成简历」自动生成并绑定" /></div>
          <div><label>英语四级成绩</label><input id="en_cet4" placeholder="如：560" /></div>
          <div><label>英语六级成绩</label><input id="en_cet6" placeholder="如：540" /></div>
          <div><label>GitHub / 个人主页链接</label><input id="link_github" placeholder="https://github.com/username" /></div>
        </div>
      </div>

      <div class="card">
        <div class="row-head">
          <h2 style="margin:0;">教育经历 *</h2>
          <button class="btn btn-outline" onclick="addEdu()">+ 添加教育经历</button>
        </div>
        <div id="eduList"></div>
      </div>

      <div class="card">
        <div class="row-head">
          <h2 style="margin:0;">实习 / 工作经历</h2>
          <button class="btn btn-outline" onclick="addIntern()">+ 添加实习经历</button>
        </div>
        <div id="internList"></div>
      </div>

      <div class="card">
        <div class="row-head">
          <h2 style="margin:0;">项目经历</h2>
          <button class="btn btn-outline" onclick="addProject()">+ 添加项目经历</button>
        </div>
        <div id="projectList"></div>
      </div>

      <div class="card">
        <div class="row-head"><h2 style="margin:0;">获奖情况与自我评价</h2></div>
        <div class="grid">
          <div><label>获奖情况（每行一条）</label><textarea id="awards" placeholder="ACM程序设计竞赛省级二等奖&#10;国家励志奖学金"></textarea></div>
          <div><label>自我评价（官网常见150-300字简介）</label><textarea id="self_eval" placeholder="具备扎实的后端与AI工程实践经验..."></textarea></div>
        </div>
      </div>

      <div class="card" style="background:#f8fafc;">
        <div class="row-head">
          <div>
            <h2 style="margin:0;">没有现成简历？根据已填信息一键生成专业简历</h2>
            <p style="margin:4px 0 0;font-size:12px;color:var(--muted);">自动生成高清 A4 PDF + Word (.docx) + 网页预览，并自动绑定到上方「附件简历 PDF 路径」用于官网投递（敏感身份证号不会印在简历上）。</p>
          </div>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
            <select id="resumeTemplate" style="width:auto;">
              <option value="modern">现代深蓝技术版</option>
              <option value="classic">经典黑白ATS版（银行/国企推荐）</option>
            </select>
            <button class="btn" onclick="generateResumeNow()">一键生成简历 (PDF + Word)</button>
            <a class="btn btn-outline" href="/api/resume-preview?template=modern" target="_blank">在线预览/打印</a>
          </div>
        </div>
        <div id="genResultBox" style="margin-top:10px;font-size:13px;color:var(--muted);"></div>
      </div>

      <div style="display:flex; gap:12px; justify-content:flex-end;">
        <button class="btn btn-success" onclick="saveProfileData()">保存本地档案并刷新推荐</button>
      </div>
    </div>

    <!-- Tab 2: Recommend -->
    <div id="tab-recommend" class="panel">
      <div class="card">
        <div class="row-head">
          <h2 style="margin:0;">为你智能匹配的公司与官方投递入口</h2>
          <div style="display:flex; gap:8px;">
            <select id="recTypeFilter" onchange="loadRecommendations()" style="width:auto;">
              <option value="">按档案默认类型</option>
              <option value="校招">校招</option>
              <option value="实习">实习</option>
              <option value="社招">社招</option>
            </select>
            <button class="btn" onclick="loadRecommendations()">刷新推荐</button>
          </div>
        </div>

        <details style="margin-bottom:14px;padding:10px 14px;background:#f8fafc;border:1px solid var(--border);border-radius:10px;">
          <summary>+ 添加自定义目标公司 / 校招官网</summary>
          <div class="grid" style="margin-top:10px;">
            <div><label>公司名称 *</label><input id="cp_name" placeholder="如：宇树科技" /></div>
            <div><label>官网投递 URL *</label><input id="cp_url" placeholder="https://..." /></div>
            <div><label>主招岗位（逗号分隔）</label><input id="cp_roles" placeholder="嵌入式开发, 机器人算法" /></div>
            <div><label>城市（逗号分隔）</label><input id="cp_cities" placeholder="杭州, 上海" /></div>
            <div><label>技术标签（逗号分隔）</label><input id="cp_tags" placeholder="C++, Python, ROS" /></div>
            <div><label>备注</label><input id="cp_tips" placeholder="如：官网支持手机号验证码登录" /></div>
          </div>
          <div style="margin-top:10px;text-align:right;">
            <button class="btn btn-success" onclick="addCustomCompany()">保存自定义公司</button>
          </div>
        </details>

        <p style="color:var(--muted); font-size:13px; margin-top:0;">
          <strong>两种投递方式任选</strong>：① 有 AI IDE 时，点「复制一键投递指令」交给 Antigravity 全自动跑（含验证码对话协作）；② <strong>无 AI IDE 独立使用</strong>，可安装浏览器扩展点「打开招聘官网」后一键自动填表。
        </p>
        <div style="margin-bottom:14px;padding:10px 14px;background:#eff6ff;border:1px solid #bfdbfe;border-radius:10px;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
          <div style="font-size:12.5px;color:#1e3a8a;">
            <strong>独立浏览器填表扩展（Edge / Chrome）：</strong> 打开 <code>edge://extensions</code> → 开启「开发人员模式」→ 加载仓库里的 <code>browser_extension</code> 文件夹（或下载压缩包解压加载）。
          </div>
          <a class="btn btn-outline" href="/api/download-extension.zip">下载浏览器扩展 (.zip)</a>
        </div>
        <div id="recList"></div>
      </div>
    </div>

    <!-- Tab 3: History -->
    <div id="tab-history" class="panel">
      <div class="card">
        <div class="row-head">
          <h2 style="margin:0;">投递记录台账</h2>
          <div style="display:flex;gap:8px;">
            <a class="btn btn-outline" href="/api/applications/export.csv">导出 CSV</a>
            <button class="btn btn-outline" onclick="loadHistory()">刷新记录</button>
          </div>
        </div>
        <div id="historyTable"></div>
      </div>
    </div>
  </div>

  <div class="toast" id="toast"></div>

  <script>
    let state = null;
    const STATUS_OPTIONS = ["pending_sms", "pending_captcha", "filled", "submitted", "failed", "skipped"];

    function toast(msg) {
      const el = document.getElementById("toast");
      el.textContent = msg; el.style.display = "block";
      setTimeout(() => el.style.display = "none", 2600);
    }

    function switchTab(name, btn) {
      document.querySelectorAll(".panel").forEach(p => p.classList.remove("active"));
      document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
      document.getElementById("tab-" + name).classList.add("active");
      btn.classList.add("active");
      if (name === "recommend") loadRecommendations();
      if (name === "history") loadHistory();
    }

    function splitCsv(v) { return (v || "").split(/[,，]/).map(s => s.trim()).filter(Boolean); }
    function esc(v) {
      return String(v ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
    }

    function renderEdu() {
      const box = document.getElementById("eduList");
      box.innerHTML = (state.education || []).map((e, i) => `
        <div class="row-item">
          <div class="row-head"><strong>教育经历 #${i+1}</strong><button class="btn btn-danger" onclick="state.education.splice(${i},1);renderEdu()">删除</button></div>
          <div class="grid">
            <div><label>学校名称</label><input value="${esc(e.school)}" onchange="state.education[${i}].school=this.value"/></div>
            <div><label>学历</label><input value="${esc(e.degree)}" placeholder="本科/硕士/博士" onchange="state.education[${i}].degree=this.value"/></div>
            <div><label>专业</label><input value="${esc(e.major)}" onchange="state.education[${i}].major=this.value"/></div>
            <div><label>学院</label><input value="${esc(e.college)}" onchange="state.education[${i}].college=this.value"/></div>
            <div><label>入学时间</label><input value="${esc(e.start_date)}" placeholder="2022-09" onchange="state.education[${i}].start_date=this.value"/></div>
            <div><label>毕业时间</label><input value="${esc(e.end_date)}" placeholder="2026-06" onchange="state.education[${i}].end_date=this.value"/></div>
            <div><label>GPA / 排名</label><input value="${esc(e.gpa)}" placeholder="3.8/4.0 (前10%)" onchange="state.education[${i}].gpa=this.value"/></div>
          </div>
        </div>
      `).join("") || "<p style='color:var(--muted);font-size:13px;'>暂无教育经历，请点击右上角添加。</p>";
    }

    function renderIntern() {
      const box = document.getElementById("internList");
      box.innerHTML = (state.internships || []).map((it, i) => `
        <div class="row-item">
          <div class="row-head"><strong>实习经历 #${i+1}</strong><button class="btn btn-danger" onclick="state.internships.splice(${i},1);renderIntern()">删除</button></div>
          <div class="grid">
            <div><label>公司名称</label><input value="${esc(it.company)}" onchange="state.internships[${i}].company=this.value"/></div>
            <div><label>职位名称</label><input value="${esc(it.role)}" onchange="state.internships[${i}].role=this.value"/></div>
            <div><label>开始时间</label><input value="${esc(it.start_date)}" placeholder="2025-06" onchange="state.internships[${i}].start_date=this.value"/></div>
            <div><label>结束时间</label><input value="${esc(it.end_date)}" placeholder="2025-09" onchange="state.internships[${i}].end_date=this.value"/></div>
            <div><label>城市</label><input value="${esc(it.city)}" onchange="state.internships[${i}].city=this.value"/></div>
          </div>
          <div style="margin-top:8px;"><label>工作内容与成果描述</label><textarea onchange="state.internships[${i}].description=this.value">${esc(it.description)}</textarea></div>
        </div>
      `).join("") || "<p style='color:var(--muted);font-size:13px;'>暂无实习经历，可点击右上角添加。</p>";
    }

    function renderProjects() {
      const box = document.getElementById("projectList");
      box.innerHTML = (state.projects || []).map((pj, i) => `
        <div class="row-item">
          <div class="row-head"><strong>项目经历 #${i+1}</strong><button class="btn btn-danger" onclick="state.projects.splice(${i},1);renderProjects()">删除</button></div>
          <div class="grid">
            <div><label>项目名称</label><input value="${esc(pj.name)}" onchange="state.projects[${i}].name=this.value"/></div>
            <div><label>担任角色</label><input value="${esc(pj.role)}" onchange="state.projects[${i}].role=this.value"/></div>
            <div><label>技术栈</label><input value="${esc(pj.tech_stack)}" onchange="state.projects[${i}].tech_stack=this.value"/></div>
            <div><label>起止时间</label><input value="${esc(pj.start_date)}" placeholder="2025-01 ~ 2025-05" onchange="state.projects[${i}].start_date=this.value"/></div>
          </div>
          <div style="margin-top:8px;"><label>项目描述与量化产出</label><textarea onchange="state.projects[${i}].description=this.value">${esc(pj.description)}</textarea></div>
        </div>
      `).join("") || "<p style='color:var(--muted);font-size:13px;'>暂无项目经历，可点击右上角添加。</p>";
    }

    function addEdu() { state.education.push({school:"",degree:"本科",major:"",college:"",start_date:"",end_date:"",gpa:""}); renderEdu(); }
    function addIntern() { state.internships.push({company:"",role:"",start_date:"",end_date:"",city:"",description:""}); renderIntern(); }
    function addProject() { state.projects.push({name:"",role:"",tech_stack:"",start_date:"",description:""}); renderProjects(); }

    function populateForm(data) {
      state = data.profile;
      const b = state.basic || {}, p = state.job_preferences || {}, en = state.english || {}, lk = state.links || {};
      const em = b.emergency_contact || {};
      document.getElementById("b_name").value = b.name || "";
      document.getElementById("b_gender").value = b.gender || "";
      document.getElementById("b_phone").value = b.phone || "";
      document.getElementById("b_email").value = b.email || "";
      document.getElementById("b_id_number").value = b.id_number || "";
      document.getElementById("b_birthday").value = b.birthday || "";
      document.getElementById("b_political").value = b.political_status || "";
      document.getElementById("b_hometown").value = b.hometown || "";
      document.getElementById("b_current_city").value = b.current_city || "";
      document.getElementById("b_ethnicity").value = b.ethnicity || "汉族";
      document.getElementById("b_em_name").value = em.name || "";
      document.getElementById("b_em_rel").value = em.relation || "";
      document.getElementById("b_em_phone").value = em.phone || "";
      document.getElementById("p_type").value = p.recruit_type || "校招";
      document.getElementById("p_roles").value = (p.target_roles || []).join(", ");
      document.getElementById("p_cities").value = (p.expected_cities || []).join(", ");
      document.getElementById("p_grad").value = p.graduation_year || "";
      document.getElementById("p_avail").value = p.available_date || "";
      document.getElementById("p_salary").value = p.expected_salary || "";
      document.getElementById("p_industries").value = (p.industries || []).join(", ");
      document.getElementById("skills").value = (state.skills || []).join(", ");
      document.getElementById("resume_pdf").value = state.resume_pdf || "";
      document.getElementById("en_cet4").value = en.cet4_score || "";
      document.getElementById("en_cet6").value = en.cet6_score || "";
      document.getElementById("link_github").value = lk.github || "";
      document.getElementById("awards").value = (state.awards || []).join("\n");
      document.getElementById("self_eval").value = state.self_evaluation || "";
      renderEdu(); renderIntern(); renderProjects();
      renderValidation(data.validation);
    }

    function renderValidation(v) {
      document.getElementById("scoreBadge").textContent = "档案完整度: " + v.completeness_score + "%";
      const missing = [...(v.missing_required || []), ...(v.warnings || [])];
      document.getElementById("validationBox").innerHTML = `
        <span class="pill ${v.ready_for_general ? 'pill-ok' : 'pill-warn'}">常规官网: ${v.ready_for_general ? '就绪' : '待补全'}</span>
        <span class="pill ${v.ready_for_soe_bank ? 'pill-ok' : 'pill-warn'}">国企/银行网申: ${v.ready_for_soe_bank ? '就绪' : '缺实名/政治面貌等'}</span>
        <span style="font-size:13px;color:#334155;">${missing.length ? "待处理: " + esc(missing.join("；")) : "核心字段校验通过，可直接开始推荐与一键投递！"}</span>
      `;
    }

    function collectFormIntoState() {
      state.basic = {
        ...state.basic,
        name: document.getElementById("b_name").value.trim(),
        gender: document.getElementById("b_gender").value,
        phone: document.getElementById("b_phone").value.trim(),
        email: document.getElementById("b_email").value.trim(),
        id_number: document.getElementById("b_id_number").value.trim().toUpperCase(),
        birthday: document.getElementById("b_birthday").value.trim(),
        political_status: document.getElementById("b_political").value,
        hometown: document.getElementById("b_hometown").value.trim(),
        current_city: document.getElementById("b_current_city").value.trim(),
        ethnicity: document.getElementById("b_ethnicity").value.trim(),
        emergency_contact: {
          name: document.getElementById("b_em_name").value.trim(),
          relation: document.getElementById("b_em_rel").value.trim(),
          phone: document.getElementById("b_em_phone").value.trim(),
        },
      };
      state.job_preferences = {
        recruit_type: document.getElementById("p_type").value,
        target_roles: splitCsv(document.getElementById("p_roles").value),
        expected_cities: splitCsv(document.getElementById("p_cities").value),
        graduation_year: document.getElementById("p_grad").value.trim(),
        available_date: document.getElementById("p_avail").value.trim(),
        expected_salary: document.getElementById("p_salary").value.trim(),
        industries: splitCsv(document.getElementById("p_industries").value),
      };
      state.skills = splitCsv(document.getElementById("skills").value);
      state.resume_pdf = document.getElementById("resume_pdf").value.trim();
      state.english = { ...state.english, cet4_score: document.getElementById("en_cet4").value.trim(), cet6_score: document.getElementById("en_cet6").value.trim() };
      state.links = { ...state.links, github: document.getElementById("link_github").value.trim() };
      state.awards = document.getElementById("awards").value.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
      state.self_evaluation = document.getElementById("self_eval").value.trim();
    }

    async function saveProfileData() {
      collectFormIntoState();
      const resp = await fetch("/api/profile", {
        method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(state)
      });
      const res = await resp.json();
      populateForm(res);
      toast("档案已保存到本地！");
    }

    async function importSample() {
      const resp = await fetch("/api/import-sample", { method: "POST" });
      const res = await resp.json();
      if (res.error) { toast(res.error); return; }
      populateForm(res);
      toast("已导入脱敏示例档案！可点击生成简历或查看推荐。");
    }

    async function uploadAndExtract() {
      const input = document.getElementById("resumeUploadInput");
      if (!input.files || !input.files.length) { toast("请先选择本地 .pdf / .docx / .md / .txt 文件"); return; }
      const file = input.files[0];
      const buf = await file.arrayBuffer();
      const bytes = new Uint8Array(buf);
      let bin = "";
      for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
      const resp = await fetch("/api/extract-resume", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({ filename: file.name, content_base64: btoa(bin) })
      });
      const data = await resp.json();
      if (!data.ok) { toast(data.error || "解析失败"); return; }
      document.getElementById("extractResultBox").style.display = "block";
      document.getElementById("extractedText").value = data.text || "";
      const h = data.hints || {};
      if (h.phone && !document.getElementById("b_phone").value) document.getElementById("b_phone").value = h.phone;
      if (h.email && !document.getElementById("b_email").value) document.getElementById("b_email").value = h.email;
      if (h.github && !document.getElementById("link_github").value) document.getElementById("link_github").value = h.github;
      if (h.skills && h.skills.length && !document.getElementById("skills").value) document.getElementById("skills").value = h.skills.join(", ");
      toast("已提取简历文字并自动预填基础字段！");
    }

    async function generateResumeNow() {
      collectFormIntoState();
      await fetch("/api/profile", { method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(state) });
      const tpl = document.getElementById("resumeTemplate").value;
      const box = document.getElementById("genResultBox");
      box.textContent = "正在生成 PDF 与 Word 简历，请稍候...";
      const resp = await fetch("/api/generate-resume", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({ template: tpl, formats: ["html", "pdf", "docx", "md"], bind_to_profile: true })
      });
      const data = await resp.json();
      if (!data.ok) { box.innerHTML = `<span style="color:var(--danger);">生成失败：${esc(data.error || "请先填写基本信息")}</span>`; return; }
      if (data.profile_sync) populateForm(data.profile_sync);
      const files = data.files || {};
      const links = [];
      if (files.pdf) links.push(`<a href="/api/download-resume?path=${encodeURIComponent(files.pdf)}" target="_blank">下载 PDF 简历</a>`);
      if (files.docx) links.push(`<a href="/api/download-resume?path=${encodeURIComponent(files.docx)}" target="_blank">下载 Word (.docx)</a>`);
      links.push(`<a href="/api/resume-preview?template=${encodeURIComponent(tpl)}" target="_blank">新标签页预览/打印</a>`);
      box.innerHTML = `<span class="pill pill-ok">已生成并自动绑定附件路径</span> ${links.join(" &nbsp;|&nbsp; ")}<div style="margin-top:4px;">PDF 路径：<code>${esc(data.resume_pdf || "")}</code></div>`;
      toast("简历已生成并自动绑定到档案！");
    }

    async function loadRecommendations() {
      const rt = document.getElementById("recTypeFilter").value;
      const resp = await fetch("/api/recommend" + (rt ? "?recruit_type=" + encodeURIComponent(rt) : ""));
      const data = await resp.json();
      document.getElementById("recList").innerHTML = (data.recommendations || []).map(r => {
        const promptText = `用 resume-auto-apply 技能帮我投递【${r.name}】的「${(r.recommended_roles||[])[0] || "匹配岗位"}」（官网：${r.portal_url}），需要手机验证码时提醒我回复。`;
        return `
          <div class="rec-card">
            <div class="rec-meta">
              <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
                <strong style="font-size:16px;">${esc(r.name)}</strong>
                <span class="pill pill-ok">匹配度 ${r.match_score}</span>
                <span class="pill" style="background:#e0e7ff;color:#3730a3;">${esc(r.ats_type)}</span>
                ${r.is_custom ? '<span class="pill" style="background:#fae8ff;color:#86198f;">自定义</span>' : ''}
                ${r.already_applied ? '<span class="pill pill-warn">已记录投递</span>' : ''}
              </div>
              <div style="margin:6px 0;font-size:14px;">推荐岗位：<strong>${esc((r.recommended_roles||[]).join(" / "))}</strong></div>
              <div style="font-size:12px;color:var(--muted);">${esc((r.reasons||[]).join(" · "))}</div>
              ${r.missing_portal_fields && r.missing_portal_fields.length ? `<div style="font-size:12px;color:var(--warn);margin-top:4px;">该官网常需补充：${esc(r.missing_portal_fields.join("、"))}</div>` : ""}
              <div style="font-size:12px;color:#475569;margin-top:4px;">提示：${esc(r.tips)}</div>
            </div>
            <div class="rec-actions">
              <a class="btn btn-outline" style="text-align:center;" href="${esc(r.portal_url)}" target="_blank">打开招聘官网</a>
              <button class="btn" onclick='copyPrompt(${JSON.stringify(promptText)})'>复制一键投递指令</button>
              ${r.is_custom ? `<button class="btn btn-danger" onclick='deleteCustomCompany(${JSON.stringify(r.id)})'>删除自定义公司</button>` : ""}
            </div>
          </div>
        `;
      }).join("");
    }

    async function addCustomCompany() {
      const payload = {
        name: document.getElementById("cp_name").value.trim(),
        campus_url: document.getElementById("cp_url").value.trim(),
        roles: splitCsv(document.getElementById("cp_roles").value),
        cities: splitCsv(document.getElementById("cp_cities").value),
        tags: splitCsv(document.getElementById("cp_tags").value),
        tips: document.getElementById("cp_tips").value.trim(),
      };
      const resp = await fetch("/api/custom-portals", {
        method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload)
      });
      const res = await resp.json();
      if (!res.ok) { toast(res.error || "添加失败"); return; }
      ["cp_name","cp_url","cp_roles","cp_cities","cp_tags","cp_tips"].forEach(id => document.getElementById(id).value = "");
      toast("已添加自定义公司！");
      loadRecommendations();
    }

    async function deleteCustomCompany(id) {
      await fetch("/api/custom-portals?id=" + encodeURIComponent(id), { method: "DELETE" });
      toast("已删除自定义公司");
      loadRecommendations();
    }

    async function copyPrompt(text) {
      await navigator.clipboard.writeText(text);
      toast("已复制投递指令！可直接发给 Antigravity 助手执行");
    }

    async function loadHistory() {
      const resp = await fetch("/api/applications");
      const data = await resp.json();
      const rows = data.applications || [];
      if (!rows.length) {
        document.getElementById("historyTable").innerHTML = "<p style='color:var(--muted);'>暂无投递记录。</p>";
        return;
      }
      document.getElementById("historyTable").innerHTML = `
        <table>
          <thead><tr><th>时间</th><th>公司</th><th>岗位</th><th>状态</th><th>手机号</th><th>备注</th><th>操作</th></tr></thead>
          <tbody>
            ${rows.slice().reverse().map(r => `
              <tr>
                <td>${esc(r.updated_at)}</td>
                <td><strong>${esc(r.company)}</strong></td>
                <td>${esc(r.role)}</td>
                <td>
                  <select style="width:auto;padding:4px 8px;font-size:12.5px;" onchange='updateAppStatus(${JSON.stringify(r.id)}, this.value)'>
                    ${STATUS_OPTIONS.map(st => `<option value="${st}" ${r.status===st?"selected":""}>${st}</option>`).join("")}
                  </select>
                </td>
                <td>${esc(r.phone_used || "-")}</td>
                <td>${esc(r.notes || "")}</td>
                <td><button class="btn btn-danger" onclick='deleteAppRecord(${JSON.stringify(r.id)})'>删除</button></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      `;
    }

    async function updateAppStatus(id, status) {
      await fetch("/api/applications/update", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({ id, status })
      });
      toast("状态已更新为 " + status);
    }

    async function deleteAppRecord(id) {
      await fetch("/api/applications?id=" + encodeURIComponent(id), { method: "DELETE" });
      toast("已删除记录");
      loadHistory();
    }

    fetch("/api/profile").then(r => r.json()).then(populateForm);
  </script>
</body>
</html>
"""


def make_handler(data_dir: Path | None = None) -> type[BaseHTTPRequestHandler]:
    class DashboardHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_cors_headers(self) -> None:
            origin = self.headers.get("Origin", "")
            allowed_prefixes = (
                "chrome-extension://",
                "extension://",
                "moz-extension://",
                "http://127.0.0.1",
                "http://localhost",
            )
            if origin and any(origin.startswith(p) for p in allowed_prefixes):
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")

        def do_OPTIONS(self) -> None:
            self.send_response(HTTPStatus.NO_CONTENT)
            self._send_cors_headers()
            self.end_headers()

        def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _send_html(self, html: str) -> None:
            raw = html.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self._send_cors_headers()
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path in {"/", "/index.html"}:
                self._send_html(HTML_PAGE)
                return
            if parsed.path == "/api/profile":
                profile = core.load_profile(data_dir)
                self._send_json({"profile": profile, "validation": core.validate_profile(profile)})
                return
            if parsed.path == "/api/recommend":
                qs = parse_qs(parsed.query)
                rt = qs.get("recruit_type", [None])[0]
                profile = core.load_profile(data_dir)
                recs = core.recommend_companies(
                    profile=profile,
                    portals=core.load_portals(data_dir=data_dir),
                    applications=core.load_applications(data_dir),
                    recruit_type=rt,
                    top_k=25,
                )
                self._send_json({"recommendations": recs})
                return
            if parsed.path == "/api/applications":
                self._send_json({"applications": core.load_applications(data_dir)})
                return
            if parsed.path == "/api/applications/export.csv":
                csv_text = ("\ufeff" + core.export_applications_csv(data_dir)).encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self._send_cors_headers()
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Length", str(len(csv_text)))
                self.send_header("Content-Disposition", 'attachment; filename="applications.csv"')
                self.end_headers()
                self.wfile.write(csv_text)
                return
            if parsed.path == "/api/download-extension.zip":
                ext_dir = Path(__file__).resolve().parents[3] / "browser_extension"
                if not ext_dir.is_dir():
                    self._send_json({"error": "Extension directory not found"}, status=HTTPStatus.NOT_FOUND)
                    return
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                    for item in sorted(ext_dir.rglob("*")):
                        if item.is_file():
                            zf.write(item, arcname=f"resume-auto-apply-extension/{item.relative_to(ext_dir).as_posix()}")
                raw = buf.getvalue()
                self.send_response(HTTPStatus.OK)
                self._send_cors_headers()
                self.send_header("Content-Type", "application/zip")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Content-Disposition", 'attachment; filename="resume-auto-apply-extension.zip"')
                self.end_headers()
                self.wfile.write(raw)
                return
            if parsed.path == "/api/resume-preview":
                qs = parse_qs(parsed.query)
                tpl = qs.get("template", ["modern"])[0]
                profile = core.load_profile(data_dir)
                self._send_html(rg.render_resume_html(profile, template=tpl))
                return
            if parsed.path == "/api/download-resume":
                qs = parse_qs(parsed.query)
                req_path = Path(qs.get("path", [""])[0]).resolve()
                allowed_root = (core.ensure_data_dir(data_dir) / "generated_resumes").resolve()
                if not str(req_path).startswith(str(allowed_root)) or not req_path.is_file():
                    self._send_json({"error": "File not found"}, status=HTTPStatus.NOT_FOUND)
                    return
                ctype = (
                    "application/pdf"
                    if req_path.suffix.lower() == ".pdf"
                    else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                )
                raw = req_path.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Content-Disposition", f'attachment; filename="{req_path.name}"')
                self.end_headers()
                self.wfile.write(raw)
                return
            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length) if length > 0 else b"{}"
            try:
                payload = json.loads(body.decode("utf-8")) if body else {}
            except json.JSONDecodeError:
                self._send_json({"error": "Invalid JSON"}, status=HTTPStatus.BAD_REQUEST)
                return

            if parsed.path == "/api/profile":
                if not isinstance(payload, dict):
                    self._send_json({"error": "Profile must be JSON object"}, status=HTTPStatus.BAD_REQUEST)
                    return
                core.save_profile(payload, data_dir)
                profile = core.load_profile(data_dir)
                self._send_json({"profile": profile, "validation": core.validate_profile(profile)})
                return

            if parsed.path == "/api/import-sample":
                sample = core.load_sample_profile()
                core.save_profile(sample, data_dir)
                profile = core.load_profile(data_dir)
                self._send_json({"profile": profile, "validation": core.validate_profile(profile)})
                return

            if parsed.path == "/api/extract-resume":
                filename = str(payload.get("filename", "resume.txt"))
                b64 = str(payload.get("content_base64", ""))
                try:
                    raw = base64.b64decode(b64)
                    res = core.extract_resume_bytes(filename, raw)
                    if res.get("ok"):
                        res["hints"] = core.extract_quick_hints(res.get("text", ""))
                    self._send_json(res)
                except Exception as exc:
                    self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return

            if parsed.path == "/api/custom-portals":
                try:
                    item = core.add_custom_portal(payload, data_dir=data_dir)
                    self._send_json({"ok": True, "item": item})
                except ValueError as exc:
                    self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return

            if parsed.path == "/api/applications":
                entry = core.log_application(
                    company=str(payload.get("company", "")),
                    role=str(payload.get("role", "")),
                    portal_url=str(payload.get("portal_url", "")),
                    status=str(payload.get("status", "submitted")),
                    notes=str(payload.get("notes", "")),
                    phone_used=str(payload.get("phone_used", "")),
                    data_dir=data_dir,
                )
                self._send_json({"ok": True, "entry": entry})
                return

            if parsed.path == "/api/applications/update":
                updated = core.update_application_status(
                    record_id=str(payload.get("id", "")),
                    status=str(payload.get("status", "submitted")),
                    notes=payload.get("notes"),
                    data_dir=data_dir,
                )
                if updated is None:
                    self._send_json({"ok": False, "error": "Record not found"}, status=HTTPStatus.NOT_FOUND)
                else:
                    self._send_json({"ok": True, "entry": updated})
                return

            if parsed.path == "/api/generate-resume":
                profile = core.load_profile(data_dir)
                tpl = str(payload.get("template", "modern"))
                fmts = payload.get("formats") or ["html", "pdf", "docx", "md"]
                bind = bool(payload.get("bind_to_profile", True))
                res = rg.generate_resume_files(
                    profile=profile,
                    data_dir=data_dir,
                    template=tpl,
                    formats=list(fmts),
                    bind_to_profile=bind,
                )
                updated = core.load_profile(data_dir)
                self._send_json(
                    {
                        "ok": res["ok"],
                        "template": res["template"],
                        "pdf_engine": res["pdf_engine"],
                        "files": res["files"],
                        "resume_pdf": res["resume_pdf"],
                        "profile_sync": {
                            "profile": updated,
                            "validation": core.validate_profile(updated),
                        },
                    }
                )
                return

            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)

        def do_DELETE(self) -> None:
            parsed = urlparse(self.path)
            qs = parse_qs(parsed.query)
            target_id = qs.get("id", [""])[0]
            if parsed.path == "/api/custom-portals":
                ok = core.delete_custom_portal(target_id, data_dir=data_dir)
                self._send_json({"ok": ok})
                return
            if parsed.path == "/api/applications":
                ok = core.delete_application(target_id, data_dir=data_dir)
                self._send_json({"ok": ok})
                return
            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)

    return DashboardHandler


def create_server(host: str = "127.0.0.1", port: int = 18765, data_dir: Path | None = None) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), make_handler(data_dir))


def serve_ui(
    host: str = "127.0.0.1",
    port: int = 18765,
    open_browser: bool = True,
    data_dir: Path | None = None,
) -> None:
    try:
        server = create_server(host=host, port=port, data_dir=data_dir)
    except OSError:
        server = create_server(host=host, port=0, data_dir=data_dir)
    actual_port = server.server_address[1]
    url = f"http://{host}:{actual_port}/"
    print(f"Resume Auto-Apply UI running at {url}", flush=True)
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
