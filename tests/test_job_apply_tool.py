from __future__ import annotations

import base64
import io
import json
import sys
import tempfile
import threading
import unittest
import urllib.request
import zipfile
from pathlib import Path

SCRIPTS_DIR = (
    Path(__file__).resolve().parent.parent
    / "skills"
    / "resume-auto-apply"
    / "scripts"
)
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import job_apply_tool  # noqa: E402
import profile_core as core  # noqa: E402
import resume_generator as rg  # noqa: E402
import web_ui  # noqa: E402


def make_valid_id(prefix17: str = "11010519990101123") -> str:
    weights = core.ID_WEIGHTS
    total = sum(int(prefix17[i]) * weights[i] for i in range(17))
    return prefix17 + core.ID_CHECKSUM_MAP[total % 11]


def build_sample_docx_bytes(text: str) -> bytes:
    buf = io.BytesIO()
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body>"
        "</w:document>"
    )
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", xml)
    return buf.getvalue()


class TestJobApplyTool(unittest.TestCase):
    def test_chinese_id_and_sample_profile(self) -> None:
        sample = core.load_sample_profile()
        val = core.validate_profile(sample)
        self.assertTrue(val["ready_for_general"])
        self.assertTrue(val["ready_for_soe_bank"])

        valid_id = make_valid_id("33010620020518001")
        ok, msg = core.validate_chinese_id(valid_id)
        self.assertTrue(ok, msg)
        self.assertFalse(core.validate_chinese_id(valid_id[:-1] + "9")[0])

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            profile = core.default_profile()
            profile["basic"]["name"] = "李华"
            profile["basic"]["id_number"] = valid_id
            core.save_profile(profile, data_dir)
            loaded = core.load_profile(data_dir)
            self.assertEqual(loaded["basic"]["birthday"], "2002-05-18")
            self.assertEqual(loaded["basic"]["gender"], "男")

    def test_extract_recommend_custom_portal_and_upsert_log(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            docx_path = data_dir / "resume.docx"
            docx_path.write_bytes(
                build_sample_docx_bytes("张三 13800138000 zhangsan@example.com Python Spring Boot")
            )

            ext = core.extract_resume_text(docx_path)
            self.assertTrue(ext["ok"])
            hints = core.extract_quick_hints(ext["text"])
            self.assertEqual(hints["phone"], "13800138000")
            self.assertIn("Python", hints["skills"])

            rc = job_apply_tool.main(["--data-dir", str(data_dir), "init", "--sample"])
            self.assertEqual(rc, 0)

            custom = core.add_custom_portal(
                {
                    "name": "测试自定义科技",
                    "campus_url": "https://example.com/jobs",
                    "roles": ["后端开发"],
                    "cities": ["北京"],
                    "tags": ["Java", "Spring Boot"],
                },
                data_dir=data_dir,
            )
            portals = core.load_portals(data_dir=data_dir)
            self.assertTrue(any(c["id"] == custom["id"] for c in portals))

            recs = core.recommend_companies(core.load_profile(data_dir), portals, top_k=10)
            self.assertTrue(any(r["is_custom"] for r in recs))

            # Upsert behavior: pending_sms -> submitted updates same record
            e1 = core.log_application("字节跳动", "后端开发", "https://jobs.bytedance.com", "pending_sms", data_dir=data_dir)
            e2 = core.log_application("字节跳动", "后端开发", "https://jobs.bytedance.com", "submitted", "已完成", data_dir=data_dir)
            self.assertEqual(e1["id"], e2["id"])
            apps = core.load_applications(data_dir)
            self.assertEqual(len(apps), 1)
            self.assertEqual(apps[0]["status"], "submitted")
            self.assertIn("字节跳动", core.export_applications_csv(data_dir))

            self.assertTrue(core.delete_custom_portal(custom["id"], data_dir=data_dir))

    def test_web_ui_end_to_end_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            server = web_ui.create_server(host="127.0.0.1", port=0, data_dir=data_dir)
            port = server.server_address[1]
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/") as resp:
                    self.assertIn("简历档案与官网一键投递控制台", resp.read().decode("utf-8"))

                # Import sample profile
                req_sample = urllib.request.Request(f"http://127.0.0.1:{port}/api/import-sample", data=b"{}", method="POST")
                with urllib.request.urlopen(req_sample) as resp:
                    sample_res = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(sample_res["validation"]["ready_for_general"])

                # Upload & extract docx
                b64 = base64.b64encode(build_sample_docx_bytes("王五 13912345678 PyTorch LLM")).decode("ascii")
                req_ext = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/extract-resume",
                    data=json.dumps({"filename": "cv.docx", "content_base64": b64}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req_ext) as resp:
                    ext_res = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(ext_res["ok"])
                    self.assertEqual(ext_res["hints"]["phone"], "13912345678")

                # Add custom company
                req_cp = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/custom-portals",
                    data=json.dumps({"name": "新星AI", "campus_url": "https://ai.example.com", "roles": ["Agent开发工程师"]}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req_cp) as resp:
                    cp_res = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(cp_res["ok"])

                # Generate resume
                req_gen = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/generate-resume",
                    data=json.dumps({"template": "modern", "formats": ["html", "pdf", "docx", "md"]}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req_gen) as resp:
                    gen_res = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(gen_res["ok"])
                    self.assertIn("pdf", gen_res["files"])
                    self.assertTrue(Path(gen_res["files"]["pdf"]).exists())

                # Log, update, export CSV, delete application
                req_log = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/applications",
                    data=json.dumps({"company": "新星AI", "role": "Agent开发工程师", "status": "pending_sms"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req_log) as resp:
                    app_id = json.loads(resp.read().decode("utf-8"))["entry"]["id"]

                req_upd = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/applications/update",
                    data=json.dumps({"id": app_id, "status": "submitted"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req_upd) as resp:
                    self.assertEqual(json.loads(resp.read().decode("utf-8"))["entry"]["status"], "submitted")

                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/applications/export.csv") as resp:
                    self.assertIn("新星AI", resp.read().decode("utf-8"))

                req_del = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/applications?id={app_id}", method="DELETE"
                )
                with urllib.request.urlopen(req_del) as resp:
                    self.assertTrue(json.loads(resp.read().decode("utf-8"))["ok"])

                # Download browser extension zip
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/download-extension.zip") as resp:
                    zip_bytes = resp.read()
                    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
                        self.assertIn("resume-auto-apply-extension/manifest.json", zf.namelist())

                # CORS allows extension origin but blocks arbitrary external origins
                req_ext_origin = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/profile",
                    headers={"Origin": "chrome-extension://abcdefghijklmnop"},
                )
                with urllib.request.urlopen(req_ext_origin) as resp:
                    self.assertEqual(resp.headers.get("Access-Control-Allow-Origin"), "chrome-extension://abcdefghijklmnop")

                req_evil_origin = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/profile",
                    headers={"Origin": "https://evil.example.com"},
                )
                with urllib.request.urlopen(req_evil_origin) as resp:
                    self.assertIsNone(resp.headers.get("Access-Control-Allow-Origin"))
            finally:
                server.shutdown()
                server.server_close()

    def test_resume_generator_omits_sensitive_id(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            secret_id = make_valid_id("11010519990101123")
            profile = core.default_profile()
            profile["basic"].update(
                {"name": "赵六", "phone": "13700137000", "email": "zhao@example.com", "id_number": secret_id}
            )
            profile["education"] = [{"school": "上海交通大学", "degree": "硕士", "major": "软件工程"}]
            res = rg.generate_resume_files(profile, data_dir=data_dir, template="classic")
            self.assertTrue(res["ok"])
            self.assertNotIn(secret_id, res["html"])


if __name__ == "__main__":
    unittest.main()
