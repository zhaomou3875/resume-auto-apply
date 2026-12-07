from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import profile_core as core  # noqa: E402


def _print_json(data: Any) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def cmd_init(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir) if args.data_dir else None
    pfile = core.profile_file(data_dir)
    created = False
    if args.sample:
        core.save_profile(core.load_sample_profile(), data_dir)
        created = True
    elif not pfile.exists() or args.force:
        core.save_profile(core.default_profile(), data_dir)
        created = True
    afile = core.applications_file(data_dir)
    if not afile.exists() or args.force:
        core.save_applications([], data_dir)
    _print_json(
        {
            "ok": True,
            "created": created,
            "profile_path": str(pfile),
            "applications_path": str(afile),
        }
    )
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir) if args.data_dir else None
    profile = core.load_profile(data_dir)
    if args.mask_id and profile["basic"].get("id_number"):
        raw_id = profile["basic"]["id_number"]
        if len(raw_id) >= 10:
            profile["basic"]["id_number"] = f"{raw_id[:4]}**********{raw_id[-4:]}"
    _print_json(profile)
    return 0


def cmd_import_json(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir) if args.data_dir else None
    raw_text = Path(args.file).read_text(encoding="utf-8") if args.file else sys.stdin.read()
    patch = json.loads(raw_text)
    if not isinstance(patch, dict):
        raise ValueError("导入的 JSON 顶层必须是对象")
    current = core.load_profile(data_dir)
    merged = core.deep_merge(current, patch)
    saved = core.save_profile(merged, data_dir)
    validation = core.validate_profile(core.load_profile(data_dir))
    _print_json({"ok": True, "profile_path": str(saved), "validation": validation})
    return 0


def cmd_extract_text(args: argparse.Namespace) -> int:
    result = core.extract_resume_text(Path(args.path))
    if result.get("ok"):
        result["hints"] = core.extract_quick_hints(result.get("text", ""))
    _print_json(result)
    return 0 if result.get("ok") else 1


def cmd_validate(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir) if args.data_dir else None
    profile = core.load_profile(data_dir)
    _print_json(core.validate_profile(profile))
    return 0


def cmd_recommend(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir) if args.data_dir else None
    profile = core.load_profile(data_dir)
    portals = core.load_portals(data_dir=data_dir)
    apps = core.load_applications(data_dir)
    recs = core.recommend_companies(
        profile=profile,
        portals=portals,
        applications=apps,
        recruit_type=args.recruit_type,
        top_k=args.top,
    )
    _print_json(
        {
            "recruit_type": args.recruit_type or profile["job_preferences"].get("recruit_type", "校招"),
            "count": len(recs),
            "recommendations": recs,
        }
    )
    return 0


def cmd_log(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir) if args.data_dir else None
    profile = core.load_profile(data_dir)
    phone = args.phone or str(profile.get("basic", {}).get("phone", ""))
    entry = core.log_application(
        company=args.company,
        role=args.role,
        portal_url=args.url,
        status=args.status,
        notes=args.notes,
        phone_used=phone,
        data_dir=data_dir,
        upsert=not args.no_upsert,
    )
    _print_json({"ok": True, "entry": entry})
    return 0


def cmd_history(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir) if args.data_dir else None
    records = core.load_applications(data_dir)
    summary: dict[str, int] = {}
    for rec in records:
        st = str(rec.get("status", "unknown"))
        summary[st] = summary.get(st, 0) + 1
    _print_json({"total": len(records), "summary": summary, "applications": records})
    return 0


def cmd_generate_resume(args: argparse.Namespace) -> int:
    import resume_generator as rg

    data_dir = Path(args.data_dir) if args.data_dir else None
    profile = core.load_profile(data_dir)
    formats = [f.strip() for f in args.formats.split(",") if f.strip()]
    res = rg.generate_resume_files(
        profile=profile,
        data_dir=data_dir,
        template=args.template,
        formats=formats,
        bind_to_profile=not args.no_bind,
    )
    res_out = {k: v for k, v in res.items() if k != "html"}
    _print_json(res_out)
    return 0 if res.get("ok") else 1


def cmd_ui(args: argparse.Namespace) -> int:
    import web_ui

    data_dir = Path(args.data_dir) if args.data_dir else None
    web_ui.serve_ui(host=args.host, port=args.port, open_browser=not args.no_browser, data_dir=data_dir)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="resume-auto-apply",
        description="求职信息管理、高清简历生成、公司岗位推荐与投递台账 CLI/Web 工具",
    )
    parser.add_argument("--data-dir", help="自定义本地数据目录（默认 ~/.gemini/job-apply）")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="初始化本地 profile.json 与 applications.json")
    p_init.add_argument("--force", action="store_true", help="重置为默认空模板")
    p_init.add_argument("--sample", action="store_true", help="直接加载脱敏示例档案用于快速体验")
    p_init.set_defaults(func=cmd_init)

    p_show = sub.add_parser("show", help="查看当前候选人档案 JSON")
    p_show.add_argument("--mask-id", action="store_true", help="脱敏显示身份证号")
    p_show.set_defaults(func=cmd_show)

    p_imp = sub.add_parser("import-json", help="从 JSON 文件或 stdin 合并更新档案")
    p_imp.add_argument("--file", help="JSON 文件路径（不填则从 stdin 读取）")
    p_imp.set_defaults(func=cmd_import_json)

    p_ext = sub.add_parser("extract-text", help="提取 .docx / .txt / .md / .pdf 简历文本")
    p_ext.add_argument("path", help="简历文件路径")
    p_ext.set_defaults(func=cmd_extract_text)

    p_val = sub.add_parser("validate", help="校验投递必填项与身份证/手机号格式")
    p_val.set_defaults(func=cmd_validate)

    p_rec = sub.add_parser("recommend", help="根据个人背景推荐公司与官网岗位")
    p_rec.add_argument("--recruit-type", choices=["校招", "实习", "社招"], help="覆盖默认招聘类型")
    p_rec.add_argument("--top", type=int, default=10, help="返回推荐数量")
    p_rec.set_defaults(func=cmd_recommend)

    p_log = sub.add_parser("log", help="记录或更新一次官网投递状态")
    p_log.add_argument("--company", required=True)
    p_log.add_argument("--role", required=True)
    p_log.add_argument("--url", default="")
    p_log.add_argument(
        "--status",
        required=True,
        choices=["pending_sms", "pending_captcha", "filled", "submitted", "failed", "skipped"],
    )
    p_log.add_argument("--notes", default="")
    p_log.add_argument("--phone", default="")
    p_log.add_argument("--no-upsert", action="store_true", help="总是追加新记录而不更新待处理记录")
    p_log.set_defaults(func=cmd_log)

    p_hist = sub.add_parser("history", help="查看所有投递记录与统计")
    p_hist.set_defaults(func=cmd_history)

    p_gen = sub.add_parser("generate-resume", help="根据档案一键生成高清 PDF / Word / HTML 简历")
    p_gen.add_argument("--template", choices=["modern", "classic"], default="modern", help="简历排版模板")
    p_gen.add_argument("--formats", default="html,pdf,docx,md", help="导出格式，逗号分隔")
    p_gen.add_argument("--no-bind", action="store_true", help="不自动覆盖 profile.json 中的 resume_pdf")
    p_gen.set_defaults(func=cmd_generate_resume)

    p_ui = sub.add_parser("ui", help="启动本地可视化简历填报与推荐控制台")
    p_ui.add_argument("--host", default="127.0.0.1")
    p_ui.add_argument("--port", type=int, default=18765)
    p_ui.add_argument("--no-browser", action="store_true", help="只启动服务不自动打开浏览器")
    p_ui.set_defaults(func=cmd_ui)

    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
