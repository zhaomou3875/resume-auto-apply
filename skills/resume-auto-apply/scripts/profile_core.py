from __future__ import annotations

import copy
import csv
import datetime as dt
import io
import json
import os
import re
import tempfile
import uuid
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

DEFAULT_DATA_DIR = Path.home() / ".gemini" / "job-apply"
PORTALS_PATH = Path(__file__).resolve().parent.parent / "references" / "portals.json"
SAMPLE_PROFILE_PATH = Path(__file__).resolve().parents[3] / "examples" / "sample_profile.json"

ID_WEIGHTS = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
ID_CHECKSUM_MAP = "10X98765432"

KNOWN_SKILLS = [
    "Python", "Java", "Go", "C++", "C#", "JavaScript", "TypeScript", "Rust",
    "Spring Boot", "Spring", "React", "Vue", "Node.js", "MySQL", "PostgreSQL",
    "Redis", "Kafka", "Docker", "Kubernetes", "Linux", "PyTorch", "TensorFlow",
    "LLM", "RAG", "Agent", "CUDA", "vLLM", "Unity", "Unreal", "HarmonyOS",
    "Flink", "Spark", "SQL", "Git",
]


def default_profile() -> dict[str, Any]:
    """Return a clean template containing standard Chinese career-portal fields."""
    return {
        "basic": {
            "name": "",
            "gender": "",
            "id_type": "居民身份证",
            "id_number": "",
            "phone": "",
            "email": "",
            "birthday": "",
            "ethnicity": "汉族",
            "political_status": "",
            "hometown": "",
            "current_city": "",
            "marital_status": "未婚",
            "emergency_contact": {
                "name": "",
                "relation": "",
                "phone": "",
            },
        },
        "job_preferences": {
            "recruit_type": "校招",
            "target_roles": [],
            "expected_cities": [],
            "expected_salary": "",
            "available_date": "随时到岗",
            "graduation_year": "",
            "industries": [],
        },
        "education": [],
        "english": {
            "cet4_score": "",
            "cet6_score": "",
            "ielts_or_toefl": "",
        },
        "internships": [],
        "projects": [],
        "skills": [],
        "awards": [],
        "links": {
            "github": "",
            "portfolio": "",
            "blog": "",
        },
        "self_evaluation": "",
        "resume_pdf": "",
        "custom_qa": {},
    }


def deep_merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge patch into a copy of base, replacing lists and scalars."""
    out = copy.deepcopy(base)
    for key, val in patch.items():
        if isinstance(val, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], val)
        else:
            out[key] = copy.deepcopy(val)
    return out


def ensure_data_dir(data_dir: Path | None = None) -> Path:
    target = data_dir or DEFAULT_DATA_DIR
    target.mkdir(parents=True, exist_ok=True)
    return target


def profile_file(data_dir: Path | None = None) -> Path:
    return ensure_data_dir(data_dir) / "profile.json"


def applications_file(data_dir: Path | None = None) -> Path:
    return ensure_data_dir(data_dir) / "applications.json"


def custom_portals_file(data_dir: Path | None = None) -> Path:
    return ensure_data_dir(data_dir) / "custom_portals.json"


def atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.stem + "_", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            try:
                os.remove(tmp_name)
            except OSError:
                pass


def load_profile(data_dir: Path | None = None) -> dict[str, Any]:
    pfile = profile_file(data_dir)
    base = default_profile()
    if not pfile.exists():
        return base
    raw = json.loads(pfile.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        return base
    return deep_merge(base, raw)


def save_profile(profile: dict[str, Any], data_dir: Path | None = None) -> Path:
    merged = deep_merge(default_profile(), profile)
    id_num = str(merged["basic"].get("id_number", "")).strip().upper()
    if id_num:
        merged["basic"]["id_number"] = id_num
        ok, _ = validate_chinese_id(id_num)
        if ok:
            if not merged["basic"].get("birthday"):
                merged["basic"]["birthday"] = f"{id_num[6:10]}-{id_num[10:12]}-{id_num[12:14]}"
            if not merged["basic"].get("gender"):
                merged["basic"]["gender"] = "男" if int(id_num[16]) % 2 == 1 else "女"
    pfile = profile_file(data_dir)
    atomic_write_json(pfile, merged)
    return pfile


def load_sample_profile() -> dict[str, Any]:
    if not SAMPLE_PROFILE_PATH.exists():
        raise FileNotFoundError(f"示例档案不存在: {SAMPLE_PROFILE_PATH}")
    raw = json.loads(SAMPLE_PROFILE_PATH.read_text(encoding="utf-8"))
    return deep_merge(default_profile(), raw)


def load_custom_portals(data_dir: Path | None = None) -> list[dict[str, Any]]:
    cfile = custom_portals_file(data_dir)
    if not cfile.exists():
        return []
    raw = json.loads(cfile.read_text(encoding="utf-8"))
    return raw if isinstance(raw, list) else []


def save_custom_portals(items: list[dict[str, Any]], data_dir: Path | None = None) -> Path:
    cfile = custom_portals_file(data_dir)
    atomic_write_json(cfile, items)
    return cfile


def add_custom_portal(entry: dict[str, Any], data_dir: Path | None = None) -> dict[str, Any]:
    name = str(entry.get("name", "")).strip()
    if not name:
        raise ValueError("公司名称不能为空")
    url = str(entry.get("campus_url") or entry.get("portal_url") or "").strip()
    if not url:
        raise ValueError("官网投递 URL 不能为空")
    item = {
        "id": str(entry.get("id") or f"custom_{uuid.uuid4().hex[:8]}"),
        "name": name,
        "category": str(entry.get("category") or "自定义目标企业").strip(),
        "ats_type": str(entry.get("ats_type") or "自定义官网").strip(),
        "campus_url": url,
        "social_url": str(entry.get("social_url") or url).strip(),
        "intern_url": str(entry.get("intern_url") or url).strip(),
        "login_methods": list(entry.get("login_methods") or ["sms"]),
        "cities": [str(c).strip() for c in (entry.get("cities") or []) if str(c).strip()],
        "roles": [str(r).strip() for r in (entry.get("roles") or []) if str(r).strip()],
        "tags": [str(t).strip() for t in (entry.get("tags") or []) if str(t).strip()],
        "required_fields": list(entry.get("required_fields") or ["name", "phone", "email", "education", "resume_pdf"]),
        "often_extra_fields": list(entry.get("often_extra_fields") or []),
        "tips": str(entry.get("tips") or "用户自定义添加的官网投递入口").strip(),
        "is_custom": True,
    }
    items = [x for x in load_custom_portals(data_dir) if x.get("id") != item["id"]]
    items.append(item)
    save_custom_portals(items, data_dir)
    return item


def delete_custom_portal(company_id: str, data_dir: Path | None = None) -> bool:
    items = load_custom_portals(data_dir)
    filtered = [x for x in items if x.get("id") != company_id]
    if len(filtered) == len(items):
        return False
    save_custom_portals(filtered, data_dir)
    return True


def load_portals(portals_path: Path | None = None, data_dir: Path | None = None) -> list[dict[str, Any]]:
    target = portals_path or PORTALS_PATH
    data = json.loads(target.read_text(encoding="utf-8"))
    builtin = list(data.get("companies", []))
    custom = load_custom_portals(data_dir)
    merged_by_id: dict[str, dict[str, Any]] = {str(c["id"]): c for c in builtin}
    for c in custom:
        c_copy = dict(c)
        c_copy["is_custom"] = True
        merged_by_id[str(c_copy["id"])] = c_copy
    return list(merged_by_id.values())


def load_applications(data_dir: Path | None = None) -> list[dict[str, Any]]:
    afile = applications_file(data_dir)
    if not afile.exists():
        return []
    raw = json.loads(afile.read_text(encoding="utf-8"))
    return raw if isinstance(raw, list) else []


def save_applications(records: list[dict[str, Any]], data_dir: Path | None = None) -> Path:
    afile = applications_file(data_dir)
    atomic_write_json(afile, records)
    return afile


def validate_chinese_id(id_number: str) -> tuple[bool, str]:
    """Validate an 18-digit Chinese Resident ID number per GB 11643-1999."""
    code = id_number.strip().upper()
    if not re.fullmatch(r"\d{17}[\dX]", code):
        return False, "身份证号需为18位数字（末位可为X）"
    try:
        birth = dt.date(int(code[6:10]), int(code[10:12]), int(code[12:14]))
    except ValueError:
        return False, "身份证号中的出生日期无效"
    if birth > dt.date.today() or birth.year < 1940:
        return False, "身份证号中的出生年份超出合理范围"
    total = sum(int(code[i]) * ID_WEIGHTS[i] for i in range(17))
    expected = ID_CHECKSUM_MAP[total % 11]
    if code[17] != expected:
        return False, f"身份证号校验位不匹配（应为 {expected}）"
    return True, "ok"


def validate_profile(profile: dict[str, Any]) -> dict[str, Any]:
    """Evaluate profile readiness for general tech portals and strict SOE/bank portals."""
    basic = profile.get("basic", {})
    prefs = profile.get("job_preferences", {})
    edu = profile.get("education", [])
    internships = profile.get("internships", [])
    projects = profile.get("projects", [])
    english = profile.get("english", {})
    skills = profile.get("skills", [])

    missing_required: list[str] = []
    missing_recommended: list[str] = []
    warnings: list[str] = []

    if not str(basic.get("name", "")).strip():
        missing_required.append("basic.name (姓名)")

    phone = str(basic.get("phone", "")).strip()
    if not phone:
        missing_required.append("basic.phone (手机号)")
    elif not re.fullmatch(r"1[3-9]\d{9}", phone):
        warnings.append("手机号格式看起来不是标准中国大陆11位手机号")

    email = str(basic.get("email", "")).strip()
    if not email:
        missing_required.append("basic.email (常用邮箱)")
    elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        warnings.append("邮箱格式不合法")

    id_num = str(basic.get("id_number", "")).strip()
    if not id_num:
        missing_recommended.append("basic.id_number (身份证号，银行/国企/部分大厂校招必填)")
    else:
        ok_id, reason = validate_chinese_id(id_num)
        if not ok_id:
            warnings.append(reason)

    if not edu:
        missing_required.append("education (至少一条教育经历)")
    else:
        first_edu = edu[0]
        if not first_edu.get("school") or not first_edu.get("major"):
            warnings.append("第一条教育经历缺少学校或专业")

    if not prefs.get("target_roles"):
        missing_required.append("job_preferences.target_roles (期望投递岗位)")

    if not prefs.get("expected_cities"):
        missing_recommended.append("job_preferences.expected_cities (期望工作城市)")

    if not internships and not projects:
        missing_recommended.append("internships / projects (实习或项目经历)")

    if not skills:
        missing_recommended.append("skills (技能关键词，用于公司岗位匹配)")

    resume_pdf = str(profile.get("resume_pdf", "")).strip()
    if not resume_pdf:
        missing_recommended.append("resume_pdf (附件简历PDF路径，官网自动上传用)")
    elif not Path(resume_pdf).exists():
        warnings.append(f"附件简历文件不存在: {resume_pdf}")

    if not str(basic.get("political_status", "")).strip():
        missing_recommended.append("basic.political_status (政治面貌，国企/银行网申常用)")
    if not str(english.get("cet4_score", "")).strip() and not str(english.get("cet6_score", "")).strip():
        missing_recommended.append("english.cet4_score / cet6_score (四六级成绩，国企/银行/部分硬件厂常用)")

    checks = [
        bool(str(basic.get("name", "")).strip()),
        bool(re.fullmatch(r"1[3-9]\d{9}", phone)),
        bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)),
        bool(id_num) and validate_chinese_id(id_num)[0],
        bool(edu),
        bool(prefs.get("target_roles")),
        bool(prefs.get("expected_cities")),
        bool(internships or projects),
        bool(skills),
        bool(resume_pdf) and Path(resume_pdf).exists(),
    ]
    score = int(round(sum(checks) / len(checks) * 100))

    return {
        "completeness_score": score,
        "ready_for_general": len(missing_required) == 0 and not any("手机号" in w or "邮箱" in w for w in warnings),
        "ready_for_soe_bank": (
            len(missing_required) == 0
            and bool(id_num)
            and validate_chinese_id(id_num)[0]
            and bool(str(basic.get("political_status", "")).strip())
        ),
        "missing_required": missing_required,
        "missing_recommended": missing_recommended,
        "warnings": warnings,
    }


def extract_resume_bytes(filename: str, raw: bytes) -> dict[str, Any]:
    """Extract plain text from uploaded bytes (.txt, .md, .docx, .pdf)."""
    suffix = Path(filename).suffix.lower()

    if suffix in {".txt", ".md", ".json"}:
        return {"ok": True, "format": suffix, "text": raw.decode("utf-8", errors="ignore")}

    if suffix == ".docx":
        with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        paragraphs: list[str] = []
        for p in root.iter():
            if p.tag.endswith("}p"):
                texts = [t.text for t in p.iter() if t.tag.endswith("}t") and t.text]
                line = "".join(texts).strip()
                if line:
                    paragraphs.append(line)
        return {"ok": True, "format": ".docx", "text": "\n".join(paragraphs)}

    if suffix == ".pdf":
        for mod_name in ("pypdf", "PyPDF2", "pdfplumber"):
            try:
                mod = __import__(mod_name)
                if mod_name == "pdfplumber":
                    with mod.open(io.BytesIO(raw)) as pdf:
                        text = "\n".join((page.extract_text() or "") for page in pdf.pages)
                else:
                    reader = mod.PdfReader(io.BytesIO(raw))
                    text = "\n".join((page.extract_text() or "") for page in reader.pages)
                return {"ok": True, "format": ".pdf", "extractor": mod_name, "text": text.strip()}
            except ImportError:
                continue
        return {
            "ok": False,
            "format": ".pdf",
            "error": "未安装 pypdf/pdfplumber，请安装 `pip install pypdf` 或直接把简历文字粘贴给助手。",
        }

    return {"ok": False, "format": suffix, "error": f"暂不支持该格式: {suffix}"}


def extract_resume_text(file_path: Path) -> dict[str, Any]:
    """Extract plain text from a local .txt, .md, .docx, or .pdf resume file."""
    if not file_path.exists():
        raise FileNotFoundError(f"文件不存在: {file_path}")
    return extract_resume_bytes(file_path.name, file_path.read_bytes())


def extract_quick_hints(text: str) -> dict[str, Any]:
    """Best-effort extraction of phone, email, GitHub URL, and known skill tags."""
    hints: dict[str, Any] = {}
    phone_m = re.search(r"(?<!\d)(1[3-9]\d{9})(?!\d)", text)
    if phone_m:
        hints["phone"] = phone_m.group(1)
    email_m = re.search(r"([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})", text)
    if email_m:
        hints["email"] = email_m.group(1)
    gh_m = re.search(r"(https?://github\.com/[A-Za-z0-9_.-]+)", text)
    if gh_m:
        hints["github"] = gh_m.group(1)
    low = text.lower()
    matched_skills = [sk for sk in KNOWN_SKILLS if re.search(rf"(?<![a-z0-9]){re.escape(sk.lower())}(?![a-z0-9])", low)]
    if matched_skills:
        hints["skills"] = matched_skills
    return hints


def _normalize_tokens(items: list[str]) -> set[str]:
    tokens: set[str] = set()
    for item in items:
        for part in re.split(r"[\s,/，、;；|+]+", str(item).lower()):
            part = part.strip()
            if len(part) >= 2:
                tokens.add(part)
        whole = str(item).strip().lower()
        if whole:
            tokens.add(whole)
    return tokens


def _choose_portal_url(company: dict[str, Any], recruit_type: str) -> str:
    if "实习" in recruit_type:
        return str(company.get("intern_url") or company.get("campus_url") or company.get("social_url") or "")
    if "社招" in recruit_type:
        return str(company.get("social_url") or company.get("campus_url") or "")
    return str(company.get("campus_url") or company.get("social_url") or "")


def _check_company_missing_fields(profile: dict[str, Any], company: dict[str, Any]) -> list[str]:
    basic = profile.get("basic", {})
    english = profile.get("english", {})
    missing: list[str] = []
    for field in company.get("required_fields", []):
        if field == "id_number" and not str(basic.get("id_number", "")).strip():
            missing.append("身份证号")
        elif field == "english_level" and not (
            str(english.get("cet4_score", "")).strip()
            or str(english.get("cet6_score", "")).strip()
            or str(english.get("ielts_or_toefl", "")).strip()
        ):
            missing.append("英语成绩(四六级)")
        elif field == "political_status" and not str(basic.get("political_status", "")).strip():
            missing.append("政治面貌")
        elif field == "resume_pdf" and not str(profile.get("resume_pdf", "")).strip():
            missing.append("附件简历PDF")
        elif field == "education" and not profile.get("education"):
            missing.append("教育经历")
    return missing


def recommend_companies(
    profile: dict[str, Any],
    portals: list[dict[str, Any]],
    applications: list[dict[str, Any]] | None = None,
    recruit_type: str | None = None,
    top_k: int = 10,
) -> list[dict[str, Any]]:
    """Rank companies and matching positions from portals.json for a candidate profile."""
    prefs = profile.get("job_preferences", {})
    eff_recruit = recruit_type or str(prefs.get("recruit_type") or "校招")

    target_roles = [str(r) for r in prefs.get("target_roles", []) if str(r).strip()]
    expected_cities = {str(c).strip() for c in prefs.get("expected_cities", []) if str(c).strip()}
    industries = [str(i).strip().lower() for i in prefs.get("industries", []) if str(i).strip()]

    corpus_parts = [str(s) for s in profile.get("skills", [])]
    for it in profile.get("internships", []):
        corpus_parts.extend([str(it.get("role", "")), str(it.get("description", ""))])
    for pj in profile.get("projects", []):
        corpus_parts.extend([str(pj.get("name", "")), str(pj.get("tech_stack", "")), str(pj.get("description", ""))])
    for ed in profile.get("education", []):
        corpus_parts.append(str(ed.get("major", "")))
    corpus_text = " ".join(corpus_parts).lower()
    skill_tokens = _normalize_tokens(profile.get("skills", []))

    applied_companies = {
        str(rec.get("company", "")).strip()
        for rec in (applications or [])
        if rec.get("status") in {"submitted", "filled"}
    }

    scored: list[dict[str, Any]] = []
    for comp in portals:
        score = 0.0
        reasons: list[str] = []
        matched_roles: list[str] = []

        comp_roles = [str(r) for r in comp.get("roles", [])]
        for cr in comp_roles:
            cr_low = cr.lower()
            for tr in target_roles:
                tr_low = tr.lower()
                if tr_low in cr_low or cr_low in tr_low or any(
                    tok in cr_low for tok in _normalize_tokens([tr]) if len(tok) >= 2
                ):
                    if cr not in matched_roles:
                        matched_roles.append(cr)
        if matched_roles:
            score += 40.0 + min(15.0, (len(matched_roles) - 1) * 5.0)
            reasons.append(f"匹配岗位: {', '.join(matched_roles[:3])}")
        elif not target_roles:
            score += 15.0
            matched_roles = comp_roles[:2]

        matched_tags: list[str] = []
        for tag in comp.get("tags", []):
            tag_low = str(tag).lower()
            if tag_low in skill_tokens or tag_low in corpus_text:
                matched_tags.append(str(tag))
        if matched_tags:
            score += min(30.0, len(matched_tags) * 6.5)
            reasons.append(f"技术/背景契合: {', '.join(matched_tags[:4])}")

        comp_cities = [str(c) for c in comp.get("cities", [])]
        matched_cities = [c for c in comp_cities if c in expected_cities]
        if matched_cities:
            score += 15.0
            reasons.append(f"开放城市含: {', '.join(matched_cities[:3])}")
        elif not expected_cities:
            score += 5.0

        cat_low = str(comp.get("category", "")).lower()
        if industries and any(ind in cat_low for ind in industries):
            score += 10.0
            reasons.append(f"行业匹配: {comp.get('category')}")

        if comp.get("is_custom"):
            score += 15.0
            reasons.append("用户自定义关注企业")

        already_applied = comp["name"] in applied_companies
        if already_applied:
            score -= 25.0

        if not matched_roles:
            matched_roles = comp_roles[:2] or target_roles[:2]

        scored.append(
            {
                "id": comp["id"],
                "name": comp["name"],
                "category": comp["category"],
                "ats_type": comp["ats_type"],
                "recruit_type": eff_recruit,
                "portal_url": _choose_portal_url(comp, eff_recruit),
                "recommended_roles": matched_roles[:3],
                "cities": comp_cities,
                "login_methods": comp.get("login_methods", ["sms"]),
                "match_score": round(max(0.0, min(100.0, score)), 1),
                "reasons": reasons or ["官方招聘入口，支持在线投递"],
                "missing_portal_fields": _check_company_missing_fields(profile, comp),
                "already_applied": already_applied,
                "is_custom": bool(comp.get("is_custom", False)),
                "tips": comp.get("tips", ""),
            }
        )

    scored.sort(key=lambda item: (-item["match_score"], item["already_applied"], item["name"]))
    return scored[:top_k]


def log_application(
    company: str,
    role: str,
    portal_url: str,
    status: str,
    notes: str = "",
    phone_used: str = "",
    data_dir: Path | None = None,
    upsert: bool = True,
) -> dict[str, Any]:
    """Append or upsert an application record in applications.json."""
    records = load_applications(data_dir)
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    masked_phone = (
        f"{phone_used[:3]}****{phone_used[-4:]}" if len(phone_used) >= 7 else phone_used
    )
    if upsert:
        for rec in reversed(records):
            if (
                rec.get("company") == company
                and rec.get("role") == role
                and rec.get("status") in {"pending_sms", "pending_captcha", "filled"}
            ):
                rec["status"] = status
                if portal_url:
                    rec["portal_url"] = portal_url
                if notes:
                    rec["notes"] = notes
                if masked_phone:
                    rec["phone_used"] = masked_phone
                rec["updated_at"] = now
                save_applications(records, data_dir)
                return rec

    entry = {
        "id": f"app_{uuid.uuid4().hex[:8]}",
        "company": company,
        "role": role,
        "portal_url": portal_url,
        "status": status,
        "phone_used": masked_phone,
        "notes": notes,
        "updated_at": now,
    }
    records.append(entry)
    save_applications(records, data_dir)
    return entry


def update_application_status(
    record_id: str,
    status: str,
    notes: str | None = None,
    data_dir: Path | None = None,
) -> dict[str, Any] | None:
    records = load_applications(data_dir)
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for rec in records:
        if rec.get("id") == record_id:
            rec["status"] = status
            if notes is not None:
                rec["notes"] = notes
            rec["updated_at"] = now
            save_applications(records, data_dir)
            return rec
    return None


def delete_application(record_id: str, data_dir: Path | None = None) -> bool:
    records = load_applications(data_dir)
    filtered = [r for r in records if r.get("id") != record_id]
    if len(filtered) == len(records):
        return False
    save_applications(filtered, data_dir)
    return True


def export_applications_csv(data_dir: Path | None = None) -> str:
    records = load_applications(data_dir)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["ID", "更新时间", "公司", "岗位", "状态", "手机号", "官网URL", "备注"])
    for r in records:
        writer.writerow(
            [
                r.get("id", ""),
                r.get("updated_at", ""),
                r.get("company", ""),
                r.get("role", ""),
                r.get("status", ""),
                r.get("phone_used", ""),
                r.get("portal_url", ""),
                r.get("notes", ""),
            ]
        )
    return buf.getvalue()
