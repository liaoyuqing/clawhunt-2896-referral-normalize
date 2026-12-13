"""把 pytest 收集到的用例按文件与用例名落成清单，供 README 与工单证据引用。"""

from __future__ import annotations

import collections
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "--no-header", "-p", "no:randomly"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if completed.returncode != 0:
        sys.stderr.write(completed.stderr)
        return completed.returncode
    by_file: dict[str, list[str]] = collections.defaultdict(list)
    for line in completed.stdout.splitlines():
        line = line.strip()
        if "::" not in line:
            continue
        file_part, case = line.split("::", 1)
        by_file[file_part].append(case)
    total = sum(len(items) for items in by_file.values())
    lines = ["# 用例清单（pytest --collect-only 实采）", "", "合计：**" + str(total) + "** 条", ""]
    lines.append("| 文件 | 条数 |")
    lines.append("| --- | --- |")
    for name in sorted(by_file):
        lines.append("| " + name + " | " + str(len(by_file[name])) + " |")
    lines.append("")
    for name in sorted(by_file):
        lines.append("## " + name)
        lines.append("")
        for case in by_file[name]:
            lines.append("- " + case)
        lines.append("")
    out = ROOT / "docs" / "checks" / "test-inventory.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("collected=" + str(total))
    for name in sorted(by_file):
        print(name + " " + str(len(by_file[name])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
