#!/usr/bin/env python3
# ruff: noqa: RUF001, RUF002, RUF003, D415
"""本地简体中文翻译工具：覆盖表（overrides.tsv）<-> PO 文件。

背景与约定见同目录上一级的 README.md。

子命令：
  check   校验覆盖表（字段、msgid 是否存在、占位符是否一致）
  apply   把覆盖表写入前端/后端 zh_Hans PO 文件（只改目标 msgstr 行，保持其余内容不变）
  export  从 PO 文件导出指定条目为覆盖表格式 TSV
  stats   统计前端/后端 zh_Hans PO 的已译/未译数量

依赖：polib（在 inventree-dev 环境执行过 `pip install polib`）。
"""

from __future__ import annotations

import argparse
import difflib
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

try:
    import polib
except ImportError:  # pragma: no cover
    sys.exit('缺少依赖 polib：请先安装（pip install polib）')

LOCALIZATION_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]

DEFAULT_OVERRIDES = LOCALIZATION_DIR / 'overrides.tsv'
DEFAULT_FE_PO = REPO_ROOT / 'src/frontend/src/locales/zh_Hans/messages.po'
DEFAULT_BE_PO = REPO_ROOT / 'src/backend/InvenTree/locale/zh_Hans/LC_MESSAGES/django.po'

HEADER = ['catalog', 'msgid', 'msgstr', 'note']
CATALOG_ALIASES = {'frontend': 'frontend', 'backend': 'backend', 'both': 'both'}
PO_PATHS = {
    'frontend': 'src/frontend/src/locales/zh_Hans/messages.po',
    'backend': 'src/backend/InvenTree/locale/zh_Hans/LC_MESSAGES/django.po',
}

# 占位符/富文本标签提取：
#   Lingui / Python: {count}、{0}、{self} 等
#   Lingui 富文本: <0> </0> <0/> <1>...
#   Django gettext: %(name)s、%s、%d、%%
BRACE_RE = re.compile(r'\{[^{}\n]+\}')
TAG_RE = re.compile(r'</?\d+/?>')
PCT_RE = re.compile(r'%\([^)]+\)[#0\- +]?\d*(?:\.\d+)?[a-zA-Z]|%[sdifr]|%%')

_TSV_UNESCAPE = {'n': '\n', 't': '\t', 'r': '\r', '\\': '\\'}
_PO_UNESCAPE = {'n': '\n', 't': '\t', 'r': '\r', '"': '"', '\\': '\\'}


# --------------------------------------------------------------------------- #
# TSV helpers
# --------------------------------------------------------------------------- #
def tsv_unescape(value: str) -> str:
    """还原 TSV 字段中的转义序列。"""
    if '\\' not in value:
        return value
    out: list[str] = []
    i = 0
    while i < len(value):
        ch = value[i]
        if ch == '\\' and i + 1 < len(value):
            nxt = value[i + 1]
            if nxt in _TSV_UNESCAPE:
                out.append(_TSV_UNESCAPE[nxt])
                i += 2
                continue
        out.append(ch)
        i += 1
    return ''.join(out)


def tsv_escape(value: str) -> str:
    """把字段中的换行、制表符、回车与反斜杠转义，便于写入单行 TSV。"""
    return (
        value
        .replace('\\', '\\\\')
        .replace('\t', '\\t')
        .replace('\n', '\\n')
        .replace('\r', '\\r')
    )


@dataclass
class OverrideRow:
    """覆盖表中的一行：源行号、目标目录、msgid、译文与备注。"""

    line: int
    catalog: str
    msgid: str
    msgstr: str
    note: str = ''


def load_overrides(path: Path) -> tuple[list[OverrideRow], list[str]]:
    """读取 overrides.tsv；返回 (rows, errors)。"""
    rows: list[OverrideRow] = []
    errors: list[str] = []
    if not path.exists():
        return rows, [f'覆盖表不存在：{path}']
    header_seen = False
    with path.open('r', encoding='utf-8-sig', newline='') as fh:
        for lineno, raw in enumerate(fh, 1):
            line = raw.rstrip('\r\n')
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            parts = line.split('\t')
            if not header_seen:
                header_seen = True
                if parts != HEADER:
                    errors.append(
                        f'第 {lineno} 行：表头应为 "{" TAB ".join(HEADER)}"，实际为 {line!r}'
                    )
                continue
            if len(parts) == 3:
                parts.append('')
            if len(parts) != 4:
                errors.append(
                    f'第 {lineno} 行：应为 4 列（catalog/msgid/msgstr/note），实际 {len(parts)} 列'
                )
                continue
            catalog, msgid, msgstr, note = (tsv_unescape(p) for p in parts)
            rows.append(OverrideRow(lineno, catalog.strip(), msgid, msgstr, note))
    if not header_seen:
        errors.append(f'覆盖表为空或缺少表头：{path}')
    return rows, errors


# --------------------------------------------------------------------------- #
# PO helpers
# --------------------------------------------------------------------------- #
def load_po_entries(
    path: Path,
) -> tuple[dict[str, polib.POEntry], list[str], dict[str, str]]:
    """用 polib 解析 PO；返回 (有效条目 msgid->entry, 重复 msgid, msgid->msgstr)。"""
    po = polib.pofile(str(path))
    entries: dict[str, polib.POEntry] = {}
    duplicates: list[str] = []
    msgstrs: dict[str, str] = {}
    for entry in po:
        if entry.obsolete or entry.msgid == '':
            continue
        if entry.msgid in entries:
            duplicates.append(entry.msgid)
        entries[entry.msgid] = entry
        msgstrs[entry.msgid] = entry.msgstr
    return entries, duplicates, msgstrs


def placeholder_tokens(text: str) -> list[str]:
    """提取文本中的占位符与富文本标签，并排序返回。"""
    tokens: list[str] = []
    tokens.extend(BRACE_RE.findall(text))
    tokens.extend(TAG_RE.findall(text))
    tokens.extend(PCT_RE.findall(text))
    return sorted(tokens)


def _po_unquote(text: str) -> str:
    text = text.strip()
    if len(text) < 2 or text[0] != '"' or text[-1] != '"':
        raise ValueError(f'无法解析 PO 字符串：{text!r}')
    inner = text[1:-1]
    out: list[str] = []
    i = 0
    while i < len(inner):
        ch = inner[i]
        if ch == '\\' and i + 1 < len(inner):
            nxt = inner[i + 1]
            out.append(_PO_UNESCAPE.get(nxt, '\\' + nxt))
            i += 2
        else:
            out.append(ch)
            i += 1
    return ''.join(out)


def _po_quote(value: str) -> str:
    escaped = (
        value
        .replace('\\', '\\\\')
        .replace('"', '\\"')
        .replace('\n', '\\n')
        .replace('\t', '\\t')
        .replace('\r', '\\r')
    )
    return f'"{escaped}"'


def _parse_po_block(
    block: list[str],
) -> tuple[str | None, str | None, int | None, int | None]:
    """解析一个 PO 条目块。

    返回 (msgid, msgstr, msgstr_start_idx, msgstr_end_idx)；不可编辑的块
    （obsolete、无 msgid/msgstr）返回 None 值。
    """
    if any(line.startswith('#~') for line in block):
        return None, None, None, None
    msgid: str | None = None
    msgstr: str | None = None
    msgstr_start: int | None = None
    msgstr_end: int | None = None
    i = 0
    n = len(block)
    while i < n:
        line = block[i]
        if line.startswith('msgid '):
            parts: list[str] = [_po_unquote(line[len('msgid ') :])]
            i += 1
            while i < n and block[i].lstrip().startswith('"'):
                parts.append(_po_unquote(block[i]))
                i += 1
            msgid = ''.join(parts)
            continue
        if line.startswith('msgstr '):
            start = i
            parts = [_po_unquote(line[len('msgstr ') :])]
            i += 1
            while i < n and block[i].lstrip().startswith('"'):
                parts.append(_po_unquote(block[i]))
                i += 1
            msgstr = ''.join(parts)
            msgstr_start, msgstr_end = start, i
            continue
        i += 1
    return msgid, msgstr, msgstr_start, msgstr_end


def patch_po_file(path: Path, updates: dict[str, str]) -> dict[str, int]:
    """在 PO 文件中只替换目标条目的 msgstr 行，其余内容逐行保持原样。

    返回 {'updated': ..., 'already': ..., 'not_found': ...} 计数。
    """
    with path.open('r', encoding='utf-8', newline='') as fh:
        text = fh.read()
    lines = text.splitlines(keepends=True)

    # 找出所有连续非空行块（PO 条目之间以空行分隔）
    blocks: list[tuple[int, int]] = []
    start: int | None = None
    for idx, line in enumerate(lines):
        if line.strip() == '':
            if start is not None:
                blocks.append((start, idx))
                start = None
        elif start is None:
            start = idx
    if start is not None:
        blocks.append((start, len(lines)))

    edits: list[tuple[int, int, list[str]]] = []
    result = {'updated': 0, 'already': 0}
    seen: set[str] = set()

    for b_start, b_end in blocks:
        block = lines[b_start:b_end]
        try:
            msgid, msgstr, m_start, m_end = _parse_po_block(block)
        except ValueError as exc:
            raise SystemExit(f'{path}: 解析失败（行 {b_start + 1}）：{exc}') from exc
        if msgid is None or msgstr is None or m_start is None or m_end is None:
            continue
        if msgid == '' or msgid not in updates:
            continue
        seen.add(msgid)
        new_value = updates[msgid]
        if msgstr == new_value:
            result['already'] += 1
            continue
        # 保留原来的行尾换行符
        last_line = block[m_end - 1]
        eol = last_line[len(last_line.rstrip('\r\n')) :] or '\n'
        new_line = f'msgstr {_po_quote(new_value)}{eol}'
        edits.append((b_start + m_start, b_start + m_end, [new_line]))
        result['updated'] += 1

    for e_start, e_end, new_lines in sorted(edits, reverse=True):
        lines[e_start:e_end] = new_lines

    result['not_found'] = len(set(updates) - seen)
    if edits:
        with path.open('w', encoding='utf-8', newline='') as fh:
            fh.write(''.join(lines))
    return result


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
@dataclass
class ValidationResult:
    """覆盖表校验结果：数据行、错误、警告、可应用的更新与缺失 msgid。"""

    rows: list[OverrideRow] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    # catalog -> {msgid: msgstr}（只含校验通过、可应用的更新）
    updates: dict[str, dict[str, str]] = field(
        default_factory=lambda: {'frontend': {}, 'backend': {}}
    )
    missing: dict[str, list[str]] = field(
        default_factory=lambda: {'frontend': [], 'backend': []}
    )


def validate(overrides_path: Path, fe_po: Path, be_po: Path) -> ValidationResult:
    """校验覆盖表与前后端 PO：列格式、msgid 存在性、重复覆盖、占位符一致性。"""
    result = ValidationResult()
    rows, load_errors = load_overrides(overrides_path)
    result.errors.extend(load_errors)
    result.rows = rows

    po_paths = {'frontend': fe_po, 'backend': be_po}
    all_entries: dict[str, dict[str, polib.POEntry]] = {}
    for catalog, path in po_paths.items():
        if not path.exists():
            result.errors.append(f'PO 文件不存在（{catalog}）：{path}')
            all_entries[catalog] = {}
            continue
        entries, duplicates, _ = load_po_entries(path)
        all_entries[catalog] = entries
        for dup in duplicates:
            result.warnings.append(f'{catalog} PO 存在重复 msgid：{dup!r}')

    # 每个翻译目录中，同一 msgid 只能被覆盖一次（避免冲突）
    claimed: dict[str, dict[str, int]] = {'frontend': {}, 'backend': {}}

    for row in rows:
        prefix = f'第 {row.line} 行 [{row.catalog}] {row.msgid!r}'
        if row.catalog not in CATALOG_ALIASES:
            result.errors.append(
                f'第 {row.line} 行：catalog 必须是 frontend/backend/both，'
                f'实际为 {row.catalog!r}'
            )
            continue
        if row.msgid == '':
            result.errors.append(f'第 {row.line} 行：msgid 不能为空')
            continue
        if row.msgstr == '':
            result.errors.append(f'{prefix}：msgstr 不能为空（空译文会回退英文）')
            continue

        targets = ['frontend', 'backend'] if row.catalog == 'both' else [row.catalog]
        found_in: list[str] = []
        for catalog in targets:
            entries = all_entries[catalog]
            if row.msgid in entries:
                found_in.append(catalog)
                if row.msgid in claimed[catalog]:
                    other = claimed[catalog][row.msgid]
                    result.errors.append(
                        f'{prefix}：与第 {other} 行重复覆盖 {catalog} 的同一条目'
                    )
                    continue
                claimed[catalog][row.msgid] = row.line
                src = entries[row.msgid].msgid
                src_tokens = placeholder_tokens(src)
                dst_tokens = placeholder_tokens(row.msgstr)
                if src_tokens != dst_tokens:
                    result.errors.append(
                        f'{prefix}（{catalog}）：占位符/标签不一致：'
                        f'msgid={src_tokens} vs msgstr={dst_tokens}'
                    )
                    continue
                if src.count('\n') != row.msgstr.count('\n'):
                    result.warnings.append(
                        f'{prefix}（{catalog}）：换行符数量不一致'
                        f'（msgid {src.count(chr(10))} 个，msgstr {row.msgstr.count(chr(10))} 个）'
                    )
                result.updates[catalog][row.msgid] = row.msgstr
            elif row.catalog != 'both':
                # both 只缺一边属于正常情况（该 msgid 本来就只在一个目录出现），只记 warning
                result.missing[catalog].append(row.msgid)

        if row.catalog == 'both':
            if not found_in:
                candidates = difflib.get_close_matches(
                    row.msgid,
                    list(all_entries['frontend']) + list(all_entries['backend']),
                    n=3,
                    cutoff=0.5,
                )
                hint = f'；最接近的现有 msgid：{candidates}' if candidates else ''
                result.errors.append(
                    f'{prefix}：frontend 与 backend 的 PO 中均不存在该 msgid{hint}'
                )
            elif len(found_in) == 1:
                result.warnings.append(
                    f'{prefix}：catalog=both，但只存在于 {found_in[0]}，将只更新该目录'
                )
        else:
            if row.msgid not in all_entries[row.catalog]:
                candidates = difflib.get_close_matches(
                    row.msgid, list(all_entries[row.catalog]), n=3, cutoff=0.5
                )
                hint = f'；最接近的现有 msgid：{candidates}' if candidates else ''
                result.errors.append(
                    f'{prefix}：{row.catalog} PO 中不存在该 msgid{hint}'
                )

    return result


# --------------------------------------------------------------------------- #
# Commands
# --------------------------------------------------------------------------- #
def cmd_check(args: argparse.Namespace) -> int:
    """执行 check 子命令：只校验并打印统计、警告与错误。"""
    res = validate(args.overrides, args.frontend_po, args.backend_po)
    print(f'覆盖表：{args.overrides}')
    print(f'数据行：{len(res.rows)} 条')
    for catalog in ('frontend', 'backend'):
        print(
            f'  {catalog}: 可应用 {len(res.updates[catalog])} 条，'
            f'缺失 msgid {len(res.missing[catalog])} 条'
        )
    if res.warnings:
        print(f'\n警告（{len(res.warnings)}）：')
        for msg in res.warnings:
            print(f'  - {msg}')
    if res.errors:
        print(f'\n错误（{len(res.errors)}）：')
        for msg in res.errors:
            print(f'  - {msg}')
        return 1
    print('\n校验通过。')
    return 0


def cmd_apply(args: argparse.Namespace) -> int:
    """执行 apply 子命令：把校验通过的覆盖表写入 PO 文件。"""
    res = validate(args.overrides, args.frontend_po, args.backend_po)
    if res.errors:
        print(
            f'校验失败，共 {len(res.errors)} 个错误，未写入任何文件：', file=sys.stderr
        )
        for msg in res.errors:
            print(f'  - {msg}', file=sys.stderr)
        return 1
    if res.warnings and args.verbose:
        for msg in res.warnings:
            print(f'警告：{msg}')

    mode = '（dry-run，不写文件）' if args.dry_run else ''
    print(f'应用覆盖表{mode}：{args.overrides}')
    exit_code = 0
    for catalog, path in (('frontend', args.frontend_po), ('backend', args.backend_po)):
        updates = res.updates[catalog]
        if not path.exists():
            print(f'  {catalog}: PO 不存在，跳过（{path}）', file=sys.stderr)
            exit_code = 1
            continue
        if args.dry_run:
            _, _, msgstrs = load_po_entries(path)
            changed = [m for m, v in updates.items() if msgstrs.get(m) != v]
            print(f'  {catalog}: {len(updates)} 条覆盖，其中将修改 {len(changed)} 条')
            if args.verbose:
                for m in changed:
                    print(f'    ~ {m!r}')
        else:
            stats = patch_po_file(path, updates)
            print(
                f'  {catalog}: 修改 {stats["updated"]} 条，'
                f'已一致 {stats["already"]} 条，未找到 {stats["not_found"]} 条'
            )
            if stats['updated']:
                print(f'    -> {path}')
    return exit_code


def cmd_export(args: argparse.Namespace) -> int:
    """执行 export 子命令：从 PO 导出覆盖表格式 TSV。"""
    catalogs = ['frontend', 'backend'] if args.catalog == 'both' else [args.catalog]
    po_paths = {'frontend': args.frontend_po, 'backend': args.backend_po}
    wanted: set[str] | None = None
    if args.msgids_file:
        wanted = set()
        with open(args.msgids_file, encoding='utf-8') as fh:
            for line in fh:
                item = line.strip()
                if item and not item.startswith('#'):
                    wanted.add(item)

    out_lines = ['\t'.join(HEADER)]
    seen_wanted: set[str] = set()
    for catalog in catalogs:
        path = po_paths[catalog]
        if not path.exists():
            print(f'PO 文件不存在（{catalog}）：{path}', file=sys.stderr)
            return 1
        po = polib.pofile(str(path))
        for entry in po:
            if entry.obsolete or entry.msgid == '':
                continue
            if wanted is not None and entry.msgid not in wanted:
                continue
            if args.untranslated and entry.msgstr != '':
                continue
            if wanted is not None:
                seen_wanted.add(entry.msgid)
            out_lines.append(
                '\t'.join([
                    catalog,
                    tsv_escape(entry.msgid),
                    tsv_escape(entry.msgstr),
                    '',
                ])
            )
    if wanted is not None:
        missing = sorted(wanted - seen_wanted)
        if missing:
            print(f'以下 {len(missing)} 个 msgid 未在两个 PO 中找到：', file=sys.stderr)
            for item in missing:
                print(f'  - {item!r}', file=sys.stderr)

    content = '\n'.join(out_lines) + '\n'
    if args.output == '-':
        sys.stdout.write(content)
    else:
        Path(args.output).write_text(content, encoding='utf-8')
        print(f'已导出 {len(out_lines) - 1} 条到 {args.output}')
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    """执行 stats 子命令：统计前后端 PO 的已译/未译数量。"""
    for catalog, path in (('frontend', args.frontend_po), ('backend', args.backend_po)):
        if not path.exists():
            print(f'{catalog}: PO 不存在：{path}')
            continue
        entries, _, _ = load_po_entries(path)
        total = len(entries)
        untranslated = sum(1 for e in entries.values() if not e.msgstr)
        print(
            f'{catalog}: 共 {total} 条，已译 {total - untranslated}，未译 {untranslated}'
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    """构建命令行解析器及 check/apply/export/stats 子命令。"""
    parser = argparse.ArgumentParser(
        description='本地 zh_Hans 翻译覆盖表 <-> PO 文件工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            '示例：\n'
            '  zh_overrides.py check\n'
            '  zh_overrides.py apply --dry-run --verbose\n'
            '  zh_overrides.py apply\n'
            '  zh_overrides.py export --catalog frontend --untranslated -o /tmp/fe.tsv\n'
            '  zh_overrides.py stats\n'
        ),
    )
    sub = parser.add_subparsers(dest='command', required=True)

    def add_common(p: argparse.ArgumentParser) -> None:
        p.add_argument(
            '--overrides',
            type=Path,
            default=DEFAULT_OVERRIDES,
            help=f'覆盖表 TSV（默认：{DEFAULT_OVERRIDES}）',
        )
        p.add_argument(
            '--frontend-po',
            type=Path,
            default=DEFAULT_FE_PO,
            help='前端 zh_Hans messages.po 路径',
        )
        p.add_argument(
            '--backend-po',
            type=Path,
            default=DEFAULT_BE_PO,
            help='后端 zh_Hans django.po 路径',
        )

    p_check = sub.add_parser('check', help='校验覆盖表（不修改文件）')
    add_common(p_check)
    p_check.set_defaults(func=cmd_check)

    p_apply = sub.add_parser('apply', help='把覆盖表写入 PO 文件')
    add_common(p_apply)
    p_apply.add_argument(
        '--dry-run', action='store_true', help='只报告将修改的条目，不写文件'
    )
    p_apply.add_argument(
        '-v', '--verbose', action='store_true', help='输出每条变更/警告'
    )
    p_apply.set_defaults(func=cmd_apply)

    p_export = sub.add_parser('export', help='从 PO 导出覆盖表格式 TSV')
    add_common(p_export)
    p_export.add_argument(
        '--catalog', choices=('frontend', 'backend', 'both'), default='both'
    )
    p_export.add_argument(
        '--untranslated', action='store_true', help='只导出 msgstr 为空的条目'
    )
    p_export.add_argument(
        '--msgids-file', help='只导出文件里列出的 msgid（每行一个，忽略空行和 # 注释）'
    )
    p_export.add_argument('-o', '--output', default='-', help='输出文件（默认 stdout）')
    p_export.set_defaults(func=cmd_export)

    p_stats = sub.add_parser('stats', help='统计前后端 PO 翻译进度')
    p_stats.add_argument('--frontend-po', type=Path, default=DEFAULT_FE_PO)
    p_stats.add_argument('--backend-po', type=Path, default=DEFAULT_BE_PO)
    p_stats.set_defaults(func=cmd_stats)

    return parser


def main(argv: list[str] | None = None) -> int:
    """命令行入口：解析参数并调用对应子命令。"""
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())
