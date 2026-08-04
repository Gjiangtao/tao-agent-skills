#!/usr/bin/env python3
"""Validate that a manual setup guide contains only evidenced manual work."""

from __future__ import annotations

import re
import sys
from pathlib import Path


AUDIT_HEADER = (
    "| 功能 | CLI 命令 | help/schema 证据 | 所需 scope | 是否需要用户确认 | "
    "dry-run/执行/读回结果 | 分类 |"
)
ALL_CATEGORIES = {
    "AUTO_DONE",
    "CLI_UNSUPPORTED",
    "PERMISSION_BLOCKED",
    "POLICY_BLOCKED",
    "HUMAN_ACCEPTANCE",
}
MANUAL_CATEGORIES = ALL_CATEGORIES - {"AUTO_DONE"}
REQUIRED_ITEM_HEADINGS = (
    "分类",
    "阻断证据",
    "CLI 尝试记录",
    "解除阻断后的 Agent 后续动作",
)
VAGUE_EVIDENCE = ("复杂", "没试过", "不确定", "尚未验证", "暂未验证")


def fail(errors: list[str]) -> int:
    for error in errors:
        print(f"FAIL: {error}", file=sys.stderr)
    return 1


def section_body(text: str, heading: str) -> str | None:
    pattern = rf"(?ms)^## {re.escape(heading)}\s*$\n(.*?)(?=^## |\Z)"
    match = re.search(pattern, text)
    return match.group(1) if match else None


def manual_items(text: str) -> list[tuple[str, str]]:
    pattern = re.compile(r"(?ms)^## 人工项\s*\d*[:：]\s*(.+?)\s*$\n(.*?)(?=^## 人工项\s*\d*[:：]|^## |\Z)")
    return [(match.group(1).strip(), match.group(2)) for match in pattern.finditer(text)]


def subsection(item: str, heading: str) -> str | None:
    pattern = rf"(?ms)^### {re.escape(heading)}\s*$\n(.*?)(?=^### |^## |\Z)"
    match = re.search(pattern, item)
    return match.group(1).strip() if match else None


def extract_categories(text: str) -> set[str]:
    return set(re.findall(r"\b(?:AUTO_DONE|CLI_UNSUPPORTED|PERMISSION_BLOCKED|POLICY_BLOCKED|HUMAN_ACCEPTANCE)\b", text))


def validate(path: Path) -> list[str]:
    errors: list[str] = []
    text = path.read_text(encoding="utf-8")
    audit = section_body(text, "自动化能力审计")
    if audit is None:
        errors.append("缺少“自动化能力审计”章节")
    else:
        if AUDIT_HEADER not in audit:
            errors.append("自动化能力审计缺少标准表头")
        rows = [line for line in audit.splitlines() if line.startswith("|")]
        data_rows = [line for line in rows if not re.fullmatch(r"\|[\s|:-]+\|", line) and line != AUDIT_HEADER]
        if not data_rows:
            errors.append("自动化能力审计至少需要一条真实能力记录")
        for index, row in enumerate(data_rows, start=1):
            categories = extract_categories(row)
            if len(categories) != 1:
                errors.append(f"自动化能力审计第 {index} 条记录必须且只能有一个有效分类")

    items = manual_items(text)
    if not items:
        errors.append("缺少机器可识别的“## 人工项 N：名称”章节")
        return errors

    for title, item in items:
        fields: dict[str, str] = {}
        for heading in REQUIRED_ITEM_HEADINGS:
            value = subsection(item, heading)
            if not value:
                errors.append(f"人工项“{title}”缺少“{heading}”")
            else:
                fields[heading] = value
        if len(fields) != len(REQUIRED_ITEM_HEADINGS):
            continue

        categories = extract_categories(fields["分类"])
        if len(categories) != 1:
            errors.append(f"人工项“{title}”必须且只能填写一个分类")
            continue
        category = next(iter(categories))
        if category not in MANUAL_CATEGORIES:
            errors.append(f"人工项“{title}”不得使用分类 {category}")

        evidence = fields["阻断证据"]
        if any(term in evidence for term in VAGUE_EVIDENCE):
            errors.append(f"人工项“{title}”的阻断证据使用了模糊降级理由")

        combined = f"{evidence}\n{fields['CLI 尝试记录']}"
        if category == "CLI_UNSUPPORTED" and not re.search(
            r"(--help|schema|guide|缺少.{0,12}(命令|能力|字段|动作)|未提供)", combined, re.I
        ):
            errors.append(f"人工项“{title}”的 CLI_UNSUPPORTED 缺少 help/schema/命令缺口证据")
        elif category == "PERMISSION_BLOCKED" and not re.search(
            r"([a-z][a-z0-9_.-]*:[a-z0-9_.:-]+|scope|forbidden|permission|权限)", combined, re.I
        ):
            errors.append(f"人工项“{title}”的 PERMISSION_BLOCKED 缺少 scope 或权限错误")
        elif category == "POLICY_BLOCKED" and not re.search(
            r"(组织|管理员|安全策略|policy|tenant)", combined, re.I
        ):
            errors.append(f"人工项“{title}”的 POLICY_BLOCKED 缺少组织或策略证据")
        elif category == "HUMAN_ACCEPTANCE" and not re.search(
            r"(手机|视觉|真实定时|运行日志|现实环境|人工验收|实际收件)", combined
        ):
            errors.append(f"人工项“{title}”的 HUMAN_ACCEPTANCE 缺少不可由 CLI 替代的验收说明")

    return errors


def main() -> int:
    if len(sys.argv) != 2:
        print("用法: validate_manual_guide.py <manual-setup-guide.md>", file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    if not path.is_file():
        print(f"FAIL: 文件不存在: {path}", file=sys.stderr)
        return 2
    errors = validate(path)
    if errors:
        return fail(errors)
    print(f"PASS: manual guide contract: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
