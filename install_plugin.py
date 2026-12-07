from __future__ import annotations

import argparse
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
DEFAULT_TARGET = Path.home() / ".gemini" / "config" / "plugins" / "resume-auto-apply"

COPY_ITEMS = [
    "plugin.json",
    "README.md",
    "LICENSE",
    "pyproject.toml",
    "assets",
    "browser_extension",
    "examples",
    "skills",
    "tests",
]

IGNORE_PATTERNS = shutil.ignore_patterns(
    "__pycache__",
    "*.pyc",
    "*.pyo",
    ".pytest_cache",
    "profile.json",
    "applications.json",
    "custom_portals.json",
    "generated_resumes",
)


def install_plugin(target_dir: Path = DEFAULT_TARGET) -> Path:
    target_dir.mkdir(parents=True, exist_ok=True)
    for rel in COPY_ITEMS:
        src = REPO_ROOT / rel
        dst = target_dir / rel
        if not src.exists():
            continue
        if src.is_dir():
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src, dst, ignore=IGNORE_PATTERNS)
        else:
            shutil.copy2(src, dst)
    return target_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="同步安装 resume-auto-apply 到 Antigravity 插件目录")
    parser.add_argument("--target", default=str(DEFAULT_TARGET), help="目标插件目录")
    args = parser.parse_args()
    installed = install_plugin(Path(args.target))
    print(f"Synced plugin to: {installed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
