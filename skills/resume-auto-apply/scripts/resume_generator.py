from __future__ import annotations

import datetime as dt
import html
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import profile_core as core  # noqa: E402

BROWSER_CANDIDATES = [
    # Windows
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    # macOS
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    # Linux
    "/usr/bin/microsoft-edge",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
]


def find_browser_executable() -> str | None:
    for path in BROWSER_CANDIDATES:
        if os.path.exists(path):
            return path
    for cmd in ("msedge", "microsoft-edge", "chrome", "google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(cmd)
        if found:
            return found
    return None


def _safe_filename(text: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\s]+', "_", text.strip())
    return cleaned.strip("_") or "candidate"


def _esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


def _format_bullets_html(text: str) -> str:
    lines = [ln.strip(" •-·\t") for ln in str(text or "").splitlines() if ln.strip()]
    if not lines:
        return ""
    if len(lines) == 1:
        return f"<p class='desc-p'>{_esc(lines[0])}</p>"
    items = "".join(f"<li>{_esc(ln)}</li>" for ln in lines)
    return f"<ul class='bullets'>{items}</ul>"


def render_resume_html(profile: dict[str, Any], template: str = "modern") -> str:
    """Render an A4-ready, ATS-friendly HTML resume from profile.json."""
    basic = profile.get("basic", {})
    prefs = profile.get("job_preferences", {})
    english = profile.get("english", {})
    links = profile.get("links", {})
    edu_list = profile.get("education", [])
    intern_list = profile.get("internships", [])
    proj_list = profile.get("projects", [])
    skills = [str(s).strip() for s in profile.get("skills", []) if str(s).strip()]
    awards = [str(a).strip() for a in profile.get("awards", []) if str(a).strip()]
    self_eval = str(profile.get("self_evaluation", "")).strip()

    name = str(basic.get("name", "")).strip() or "候选人"
    target_roles = [str(r).strip() for r in prefs.get("target_roles", []) if str(r).strip()]
    expected_cities = [str(c).strip() for c in prefs.get("expected_cities", []) if str(c).strip()]

    headline_parts: list[str] = []
    if target_roles:
        headline_parts.append("求职意向：" + " / ".join(target_roles[:3]))
    if expected_cities:
        headline_parts.append("期望城市：" + "、".join(expected_cities[:3]))
    if prefs.get("available_date"):
        headline_parts.append(str(prefs["available_date"]))

    contact_parts: list[str] = []
    if basic.get("phone"):
        contact_parts.append(f"电话：{basic['phone']}")
    if basic.get("email"):
        contact_parts.append(f"邮箱：{basic['email']}")
    if basic.get("gender") or basic.get("birthday"):
        meta = " ".join(x for x in [basic.get("gender", ""), basic.get("birthday", "")] if x)
        contact_parts.append(meta)
    if basic.get("current_city"):
        contact_parts.append(f"现居：{basic['current_city']}")
    if basic.get("political_status"):
        contact_parts.append(f"政治面貌：{basic['political_status']}")
    if links.get("github"):
        contact_parts.append(f"GitHub：{links['github']}")
    if links.get("portfolio"):
        contact_parts.append(f"主页：{links['portfolio']}")

    accent = "#1e3a8a" if template == "modern" else "#111827"
    sub_accent = "#2563eb" if template == "modern" else "#374151"
    header_bg = "#f8fafc" if template == "modern" else "#ffffff"
    tag_bg = "#eff6ff" if template == "modern" else "#f3f4f6"
    tag_border = "#bfdbfe" if template == "modern" else "#d1d5db"

    sections: list[str] = []

    if edu_list:
        edu_rows = []
        for ed in edu_list:
            period = " ~ ".join(x for x in [ed.get("start_date", ""), ed.get("end_date", "")] if x)
            sub_bits = [
                x
                for x in [
                    ed.get("degree", ""),
                    ed.get("college", ""),
                    ed.get("major", ""),
                    f"GPA/排名：{ed['gpa']}" if ed.get("gpa") else "",
                ]
                if x
            ]
            edu_rows.append(
                f"""
                <div class="item">
                  <div class="item-head">
                    <span class="item-title">{_esc(ed.get("school", ""))}</span>
                    <span class="item-period">{_esc(period)}</span>
                  </div>
                  <div class="item-sub">{_esc(" | ".join(sub_bits))}</div>
                </div>
                """
            )
        sections.append(f"<section><h2>教育背景</h2>{''.join(edu_rows)}</section>")

    if intern_list:
        intern_rows = []
        for it in intern_list:
            period = " ~ ".join(x for x in [it.get("start_date", ""), it.get("end_date", "")] if x)
            title_parts = [x for x in [it.get("company", ""), it.get("role", "")] if x]
            city = f"（{it['city']}）" if it.get("city") else ""
            intern_rows.append(
                f"""
                <div class="item">
                  <div class="item-head">
                    <span class="item-title">{_esc(" · ".join(title_parts))}<span class="muted">{_esc(city)}</span></span>
                    <span class="item-period">{_esc(period)}</span>
                  </div>
                  {_format_bullets_html(it.get("description", ""))}
                </div>
                """
            )
        sections.append(f"<section><h2>实习 / 工作经历</h2>{''.join(intern_rows)}</section>")

    if proj_list:
        proj_rows = []
        for pj in proj_list:
            period = " ~ ".join(x for x in [pj.get("start_date", ""), pj.get("end_date", "")] if x)
            role_part = f" | {pj['role']}" if pj.get("role") else ""
            tech_part = f"<div class='item-sub'>技术栈：{_esc(pj['tech_stack'])}</div>" if pj.get("tech_stack") else ""
            proj_rows.append(
                f"""
                <div class="item">
                  <div class="item-head">
                    <span class="item-title">{_esc(pj.get("name", ""))}{_esc(role_part)}</span>
                    <span class="item-period">{_esc(period)}</span>
                  </div>
                  {tech_part}
                  {_format_bullets_html(pj.get("description", ""))}
                </div>
                """
            )
        sections.append(f"<section><h2>项目经历</h2>{''.join(proj_rows)}</section>")

    skill_blocks: list[str] = []
    if skills:
        tags = "".join(f"<span class='tag'>{_esc(s)}</span>" for s in skills)
        skill_blocks.append(f"<div class='tag-wrap'>{tags}</div>")
    en_bits: list[str] = []
    if english.get("cet4_score"):
        en_bits.append(f"CET-4：{english['cet4_score']}")
    if english.get("cet6_score"):
        en_bits.append(f"CET-6：{english['cet6_score']}")
    if english.get("ielts_or_toefl"):
        en_bits.append(f"雅思/托福：{english['ielts_or_toefl']}")
    if en_bits:
        skill_blocks.append(f"<p class='desc-p'><strong>语言能力：</strong>{_esc(' | '.join(en_bits))}</p>")
    if skill_blocks:
        sections.append(f"<section><h2>专业技能</h2>{''.join(skill_blocks)}</section>")

    if awards:
        award_items = "".join(f"<li>{_esc(a)}</li>" for a in awards)
        sections.append(f"<section><h2>荣誉奖项</h2><ul class='bullets'>{award_items}</ul></section>")

    if self_eval:
        sections.append(f"<section><h2>个人总结</h2><p class='desc-p'>{_esc(self_eval)}</p></section>")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <title>{_esc(name)} - 个人简历</title>
  <style>
    @page {{ size: A4; margin: 12mm 14mm; }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", "Segoe UI", sans-serif;
      color: #1f2937;
      background: #ffffff;
      font-size: 13px;
      line-height: 1.55;
    }}
    .page {{ max-width: 800px; margin: 0 auto; }}
    .resume-header {{
      background: {header_bg};
      border-bottom: 2.5px solid {accent};
      padding: 14px 16px 12px;
      margin-bottom: 14px;
      border-radius: 6px 6px 0 0;
    }}
    .resume-header h1 {{ margin: 0; font-size: 24px; color: {accent}; letter-spacing: 1px; }}
    .headline {{ margin-top: 4px; font-size: 13.5px; font-weight: 600; color: {sub_accent}; }}
    .contact {{ margin-top: 6px; font-size: 12px; color: #4b5563; display: flex; flex-wrap: wrap; gap: 6px 16px; }}
    section {{ margin-bottom: 13px; }}
    h2 {{ margin: 0 0 8px; font-size: 14.5px; color: {accent}; border-bottom: 1px solid #d1d5db; padding-bottom: 3px; letter-spacing: 0.5px; }}
    .item {{ margin-bottom: 9px; page-break-inside: avoid; }}
    .item-head {{ display: flex; justify-content: space-between; align-items: baseline; gap: 12px; }}
    .item-title {{ font-weight: 700; font-size: 13.5px; color: #111827; }}
    .item-period {{ font-size: 12px; color: #4b5563; white-space: nowrap; }}
    .item-sub {{ font-size: 12.5px; color: #374151; margin-top: 2px; }}
    .muted {{ font-weight: 400; color: #6b7280; font-size: 12px; }}
    .desc-p {{ margin: 4px 0 0; color: #374151; }}
    .bullets {{ margin: 4px 0 0; padding-left: 18px; color: #374151; }}
    .bullets li {{ margin-bottom: 2px; }}
    .tag-wrap {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 4px; }}
    .tag {{ background: {tag_bg}; border: 1px solid {tag_border}; color: {accent}; padding: 2px 8px; border-radius: 4px; font-size: 12px; font-weight: 600; }}
  </style>
</head>
<body>
  <div class="page">
    <header class="resume-header">
      <h1>{_esc(name)}</h1>
      {f"<div class='headline'>{_esc(' · '.join(headline_parts))}</div>" if headline_parts else ""}
      <div class="contact">
        {"".join(f"<span>{_esc(c)}</span>" for c in contact_parts)}
      </div>
    </header>
    {"".join(sections)}
  </div>
</body>
</html>
"""


def render_resume_markdown(profile: dict[str, Any]) -> str:
    basic = profile.get("basic", {})
    prefs = profile.get("job_preferences", {})
    english = profile.get("english", {})
    name = str(basic.get("name", "")).strip() or "候选人"
    lines: list[str] = [f"# {name}"]
    roles = ", ".join(prefs.get("target_roles", []))
    cities = ", ".join(prefs.get("expected_cities", []))
    if roles or cities:
        lines.append(f"**求职意向**：{roles or '待定'} | **期望城市**：{cities or '不限'}")
    contact = [
        f"手机：{basic['phone']}" if basic.get("phone") else "",
        f"邮箱：{basic['email']}" if basic.get("email") else "",
        f"现居：{basic['current_city']}" if basic.get("current_city") else "",
    ]
    lines.append(" | ".join(x for x in contact if x))
    lines.append("")

    if profile.get("education"):
        lines.append("## 教育背景")
        for ed in profile["education"]:
            lines.append(
                f"- **{ed.get('school', '')}** | {ed.get('degree', '')} · {ed.get('major', '')} "
                f"({ed.get('start_date', '')} ~ {ed.get('end_date', '')})"
                + (f" | GPA: {ed['gpa']}" if ed.get("gpa") else "")
            )
        lines.append("")

    if profile.get("internships"):
        lines.append("## 实习经历")
        for it in profile["internships"]:
            lines.append(
                f"### {it.get('company', '')} - {it.get('role', '')} ({it.get('start_date', '')} ~ {it.get('end_date', '')})"
            )
            for row in str(it.get("description", "")).splitlines():
                if row.strip():
                    lines.append(f"- {row.strip()}")
        lines.append("")

    if profile.get("projects"):
        lines.append("## 项目经历")
        for pj in profile["projects"]:
            lines.append(f"### {pj.get('name', '')} ({pj.get('role', '')})")
            if pj.get("tech_stack"):
                lines.append(f"- 技术栈：{pj['tech_stack']}")
            for row in str(pj.get("description", "")).splitlines():
                if row.strip():
                    lines.append(f"- {row.strip()}")
        lines.append("")

    if profile.get("skills"):
        lines.append("## 专业技能")
        lines.append(", ".join(profile["skills"]))
        if english.get("cet4_score") or english.get("cet6_score"):
            lines.append(
                f"- 英语：CET-4 {english.get('cet4_score', '-')}, CET-6 {english.get('cet6_score', '-')}"
            )
        lines.append("")

    if profile.get("awards"):
        lines.append("## 荣誉奖项")
        for aw in profile["awards"]:
            lines.append(f"- {aw}")
        lines.append("")

    if profile.get("self_evaluation"):
        lines.append("## 个人总结")
        lines.append(profile["self_evaluation"])

    return "\n".join(lines).strip() + "\n"


def _export_pdf_with_browser(html_path: Path, pdf_path: Path) -> bool:
    browser = find_browser_executable()
    if not browser:
        return False
    url = html_path.resolve().as_uri()
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-first-run",
        "--no-default-browser-check",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path.resolve()}",
        url,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    return res.returncode == 0 and pdf_path.exists() and pdf_path.stat().st_size > 500


def _export_pdf_with_reportlab(profile: dict[str, Any], pdf_path: Path) -> bool:
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.cidfonts import UnicodeCIDFont
        from reportlab.pdfgen import canvas
    except ImportError:
        return False

    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    c = canvas.Canvas(str(pdf_path), pagesize=A4)
    c.setFont("STSong-Light", 11)
    y = 800
    for line in render_resume_markdown(profile).splitlines():
        clean = line.replace("#", "").replace("**", "").strip()
        if not clean:
            y -= 8
            continue
        if y < 50:
            c.showPage()
            c.setFont("STSong-Light", 11)
            y = 800
        c.drawString(45, y, clean[:88])
        y -= 16
    c.save()
    return pdf_path.exists() and pdf_path.stat().st_size > 200


def _export_docx(profile: dict[str, Any], docx_path: Path) -> bool:
    try:
        from docx import Document
        from docx.shared import Pt
    except ImportError:
        return False

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Microsoft YaHei"
    style.font.size = Pt(10.5)

    basic = profile.get("basic", {})
    prefs = profile.get("job_preferences", {})
    name = str(basic.get("name", "")).strip() or "候选人"
    doc.add_heading(name, level=0)

    info_parts = [
        f"电话：{basic['phone']}" if basic.get("phone") else "",
        f"邮箱：{basic['email']}" if basic.get("email") else "",
        f"意向岗位：{' / '.join(prefs.get('target_roles', []))}" if prefs.get("target_roles") else "",
        f"期望城市：{'、'.join(prefs.get('expected_cities', []))}" if prefs.get("expected_cities") else "",
    ]
    doc.add_paragraph(" | ".join(x for x in info_parts if x))

    if profile.get("education"):
        doc.add_heading("教育背景", level=1)
        for ed in profile["education"]:
            doc.add_paragraph(
                f"{ed.get('school', '')}  |  {ed.get('degree', '')} · {ed.get('major', '')}  "
                f"({ed.get('start_date', '')} ~ {ed.get('end_date', '')})"
                + (f"  GPA: {ed['gpa']}" if ed.get("gpa") else "")
            )

    if profile.get("internships"):
        doc.add_heading("实习 / 工作经历", level=1)
        for it in profile["internships"]:
            doc.add_paragraph(
                f"{it.get('company', '')} - {it.get('role', '')} ({it.get('start_date', '')} ~ {it.get('end_date', '')})",
                style="List Bullet",
            )
            if it.get("description"):
                doc.add_paragraph(str(it["description"]))

    if profile.get("projects"):
        doc.add_heading("项目经历", level=1)
        for pj in profile["projects"]:
            doc.add_paragraph(
                f"{pj.get('name', '')} ({pj.get('role', '')})  技术栈：{pj.get('tech_stack', '')}",
                style="List Bullet",
            )
            if pj.get("description"):
                doc.add_paragraph(str(pj["description"]))

    if profile.get("skills"):
        doc.add_heading("专业技能", level=1)
        doc.add_paragraph("、".join(profile["skills"]))

    if profile.get("awards"):
        doc.add_heading("荣誉奖项", level=1)
        for aw in profile["awards"]:
            doc.add_paragraph(str(aw), style="List Bullet")

    if profile.get("self_evaluation"):
        doc.add_heading("个人总结", level=1)
        doc.add_paragraph(str(profile["self_evaluation"]))

    doc.save(str(docx_path))
    return docx_path.exists()


def generate_resume_files(
    profile: dict[str, Any],
    data_dir: Path | None = None,
    template: str = "modern",
    formats: list[str] | None = None,
    bind_to_profile: bool = True,
) -> dict[str, Any]:
    """Generate resume files (.html, .pdf, .docx, .md) and optionally bind resume_pdf."""
    req_formats = {f.strip().lower() for f in (formats or ["html", "pdf", "docx", "md"]) if f.strip()}
    out_dir = core.ensure_data_dir(data_dir) / "generated_resumes"
    out_dir.mkdir(parents=True, exist_ok=True)

    basic = profile.get("basic", {})
    prefs = profile.get("job_preferences", {})
    name = _safe_filename(str(basic.get("name", "") or "候选人"))
    role = _safe_filename((prefs.get("target_roles") or ["通用岗位"])[0])
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    stem = f"{name}_{role}_简历_{stamp}"

    html_content = render_resume_html(profile, template=template)
    html_path = out_dir / f"{stem}.html"
    if "html" in req_formats or "pdf" in req_formats:
        html_path.write_text(html_content, encoding="utf-8")

    files: dict[str, str] = {}
    if "html" in req_formats:
        files["html"] = str(html_path)

    if "md" in req_formats:
        md_path = out_dir / f"{stem}.md"
        md_path.write_text(render_resume_markdown(profile), encoding="utf-8")
        files["md"] = str(md_path)

    pdf_engine = None
    if "pdf" in req_formats:
        pdf_path = out_dir / f"{stem}.pdf"
        if _export_pdf_with_browser(html_path, pdf_path):
            pdf_engine = "browser_headless"
            files["pdf"] = str(pdf_path)
        elif _export_pdf_with_reportlab(profile, pdf_path):
            pdf_engine = "reportlab"
            files["pdf"] = str(pdf_path)
        if "html" not in req_formats and html_path.exists():
            html_path.unlink(missing_ok=True)

    if "docx" in req_formats:
        docx_path = out_dir / f"{stem}.docx"
        if _export_docx(profile, docx_path):
            files["docx"] = str(docx_path)

    if bind_to_profile and "pdf" in files:
        profile["resume_pdf"] = files["pdf"]
        core.save_profile(profile, data_dir)

    return {
        "ok": bool(files),
        "template": template,
        "pdf_engine": pdf_engine,
        "files": files,
        "resume_pdf": files.get("pdf", profile.get("resume_pdf", "")),
        "html": html_content,
    }
