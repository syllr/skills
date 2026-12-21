#!/usr/bin/env python3
"""从 Gitee PR 文件列表计算行级评论的 position。

输入为 `gitee api -p "/repos/{owner}/{repo}/pulls/{number}/files"` 的 JSON。
position 是 PR diff 中的相对位置（1 起算，含每个 `@@` 行），不是新文件绝对行号。
新增文件（new_file=true）Gitee 实测可直接填目标行号 new_line。

用法：
  python3 scripts/pr_position.py --files-json /tmp/pr-files.json \
      --file docs/L1/README.md --line 167

  python3 scripts/pr_position.py --files-json /tmp/pr-files.json \
      --file docs/L1/README.md --text "要定位的代码文本"

输出 JSON，含 anchorable / position / new_line / kind / text。
退出码：0 可锚定，2 不可锚定或未找到，3 输入错误。
"""

import argparse
import json
import re
import sys
from pathlib import Path

HUNK_RE = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def load_files(path):
    """读取 PR 文件列表或单个 patch diff。"""
    raw = Path(path).read_text(encoding="utf-8", errors="replace")
    if raw.lstrip().startswith(("{", "[")):
        data = json.loads(raw, strict=False)
        if isinstance(data, dict):
            data = [data]
        files = {}
        for item in data:
            if not isinstance(item, dict):
                continue
            name = item.get("filename") or item.get("new_path")
            patch = item.get("patch")
            if isinstance(patch, dict):
                diff = patch.get("diff") or ""
                name = patch.get("new_path") or name
            elif isinstance(patch, str):
                diff = patch
            else:
                diff = item.get("diff") or ""
            if name:
                is_new = (
                    item.get("new_file") is True
                    or item.get("status") == "added"
                    or (isinstance(patch, dict) and patch.get("new_file") is True)
                )
                files[name] = {
                    "diff": diff,
                    "new_file": is_new,
                }
        return files
    return {"": {"diff": raw, "new_file": False}}


def parse_diff(diff):
    """把 patch.diff 解析成带 position 的记录列表；空 patch 返回 None。"""
    if not diff:
        return None
    lines = diff.splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith("@@")), None)
    if start is None:
        return None

    records = []
    position = 0
    new_line = 0
    old_line = 0
    for line in lines[start:]:
        position += 1
        if line.startswith("@@"):
            match = HUNK_RE.match(line)
            if not match:
                return None
            old_line, new_line = int(match.group(1)), int(match.group(2))
            records.append({
                "position": position,
                "kind": "hunk",
                "new_line": None,
                "text": line,
            })
            continue
        if line.startswith("\\"):
            records.append({
                "position": position,
                "kind": "marker",
                "new_line": None,
                "text": line,
            })
            continue
        if line.startswith("+"):
            kind = "add"
        elif line.startswith("-"):
            kind = "del"
        else:
            kind = "context"
        records.append({
            "position": position,
            "kind": kind,
            "new_line": new_line if kind in ("add", "context") else None,
            "text": line,
        })
        if kind in ("add", "context"):
            new_line += 1
        if kind in ("del", "context"):
            old_line += 1
    return records


def judge(record):
    if record is None:
        return False, "该行不在 diff 内，无法锚定，改写进 PR 总评论 body"
    if record["kind"] in ("hunk", "marker"):
        return False, "hunk 头或文件尾标记不可评论"
    if record["kind"] == "del":
        return False, "删除行已不存在，改挂配对的 + 行或写进 PR 总评论 body"
    if record["kind"] == "context":
        return False, "上下文行（未改动）挂不上，改挂 + 行或写进 PR 总评论 body"
    return True, "可挂行级评论"


def main():
    parser = argparse.ArgumentParser(description="计算 Gitee PR 行级评论 position")
    parser.add_argument("--files-json", required=True, help="pulls/{number}/files 的 JSON 文件")
    parser.add_argument("--file", required=True, help="PR diff 中的文件相对路径")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--line", type=int, help="目标新文件行号（new_line）")
    group.add_argument("--text", help="目标行包含的文本")
    args = parser.parse_args()

    files = load_files(args.files_json)
    if args.file not in files:
        print(json.dumps({
            "ok": False, "anchorable": False, "error": "file_not_in_patch",
            "file": args.file,
            "hint": "文件不在 PR diff 内；文件名使用仓库相对路径，不要在名外加引号或 .git",
        }, ensure_ascii=False, indent=2))
        return 2

    entry = files[args.file]
    records = parse_diff(entry["diff"])
    if records is None:
        print(json.dumps({
            "ok": False, "anchorable": False, "error": "empty_patch",
            "file": args.file,
            "hint": "该文件 patch 为空（大文件常见），不能行级锚定，改写进 PR 总评论 body",
        }, ensure_ascii=False, indent=2))
        return 2

    targets = []
    if args.line is not None:
        record = next((r for r in records if r["new_line"] == args.line), None)
        if record is not None:
            targets.append(record)
    else:
        targets = [
            r for r in records
            if r["new_line"] is not None and args.text in r["text"]
        ]
        targets.sort(key=lambda r: (r["kind"] != "add", r["new_line"]))

    if not targets:
        print(json.dumps({
            "ok": False, "anchorable": False, "error": "line_not_in_diff",
            "file": args.file,
            "line": args.line,
            "hint": "目标行不在 diff 范围内；确认行号或改用 --text 定位",
        }, ensure_ascii=False, indent=2))
        return 2

    if args.text is not None:
        matches = []
        for record in targets[:20]:
            anchorable, reason = judge(record)
            position = record["new_line"] if entry["new_file"] else record["position"]
            matches.append({
                "position": position,
                "new_line": record["new_line"],
                "kind": record["kind"],
                "anchorable": anchorable,
                "reason": reason,
                "text": record["text"][:200],
            })
        ok = any(item["anchorable"] for item in matches)
        print(json.dumps({
            "ok": ok, "anchorable": ok, "file": args.file, "matches": matches,
        }, ensure_ascii=False, indent=2))
        return 0 if ok else 2

    record = targets[0]
    anchorable, reason = judge(record)
    position = record["new_line"] if entry["new_file"] else record["position"]
    print(json.dumps({
        "ok": True,
        "anchorable": anchorable,
        "reason": reason,
        "file": args.file,
        "new_line": record["new_line"],
        "position": position,
        "kind": record["kind"],
        "text": record["text"][:200],
    }, ensure_ascii=False, indent=2))
    return 0 if anchorable else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        sys.exit(3)
