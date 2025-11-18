#!/usr/bin/env python3
"""
bib_cleaner.py - Professional BibTeX journal name converter
Supports parameters: -f, -i, -o, -v, -h
Automatically handles HTML entity decoding and common field boundary formats

Usage examples:
    python bib_cleaner.py -f full -i ads.bib -o refs.bib
    python bib_cleaner.py -f abbr -i "raw_*.bib" -o cleaned/
    python bib_cleaner.py -f cmd -i input.bib -o output.bib -v
"""

import re
import sys
import argparse
import html
from pathlib import Path
from typing import Dict, Tuple, Optional, Set, List
import unicodedata

# ===================================================================
# 期刊数据库：命令 -> (LaTeX命令, 标准缩写, 全称)
# journal database: command -> (LaTeX command, standard abbreviation, full name)
# ===================================================================
JOURNAL_DB = {
    # 核心天文期刊
    # Core astronomy journals
    'apj': (r'\apj', 'ApJ', 'The Astrophysical Journal'),
    'apjl': (r'\apjl', 'ApJL', 'The Astrophysical Journal Letters'),
    'apjs': (r'\apjs', 'ApJS', 'The Astrophysical Journal Supplement Series'),
    'aj': (r'\aj', 'AJ', 'The Astronomical Journal'),
    'mnras': (r'\mnras', 'MNRAS', 'Monthly Notices of the Royal Astronomical Society'),
    'mnrasl': (r'\mnrasl', 'MNRAS Lett.', 'Monthly Notices of the Royal Astronomical Society Letters'),
    'aap': (r'\aap', r'A\&A', 'Astronomy and Astrophysics'),
    'aaps': (r'\aaps', r'A\&AS', 'Astronomy and Astrophysics Supplement Series'),
    'pasp': (r'\pasp', 'PASP', 'Publications of the Astronomical Society of the Pacific'),
    'pasj': (r'\pasj', 'PASJ', 'Publications of the Astronomical Society of Japan'),
    'araa': (r'\araa', r'ARA\&A', 'Annual Review of Astronomy and Astrophysics'),
    'psj': (r'\psj', 'PSJ', 'The Planetary Science Journal'),
    
    # 新增：解决你的问题
    # user defined journals
    'galaxies': (r'Galaxies', 'Galax', 'Galaxies'),
    'physrev': (r'\physrev', 'Phys. Rev.', 'Physical Review'),
    'aapr': (r'\aapr', r'A\&A~Rv', 'Astronomy and Astrophysics Reviews'),
    
    # 其他天文期刊
    # other astronomy journals
    'nat': (r'\nat', 'Nature', 'Nature'),
    'nata': (r'\nata', 'NatAs', 'Nature Astronomy'),
    'sci': (r'\sci', 'Science', 'Science'),
    'icarus': (r'\icarus', 'Icarus', 'Icarus'),
    'baas': (r'\baas', 'BAAS', 'Bulletin of the American Astronomical Society'),
    'solphys': (r'\solphys', 'SoPh', 'Solar Physics'),
    'ssr': (r'\ssr', 'SSRv', 'Space Science Reviews'),
    'skytel': (r'\skytel', r'S\&T', 'Sky and Telescope'),
    'procspie': (r'\procspie', 'Proc. SPIE', 'Proceedings of the SPIE'),
    'iaucirc': (r'\iaucirc', 'IAUC', 'IAU Circulars'),
    
    # 物理期刊
    # physics journals
    'prl': (r'\prl', 'PhRvL', 'Physical Review Letters'),
    'prd': (r'\prd', 'PhRvD', 'Physical Review D'),
    'pra': (r'\pra', 'PhRvA', 'Physical Review A'),
    'prb': (r'\prb', 'PhRvB', 'Physical Review B'),
    'prc': (r'\prc', 'PhRvC', 'Physical Review C'),
    'pre': (r'\pre', 'PhRvE', 'Physical Review E'),
    'physrep': (r'\physrep', 'PhR', 'Physics Reports'),

}

# Create reverse lookup map (populated after normalization helper is defined)
_REVERSE_MAP = {}

def extract_journal_line(line: str) -> Optional[Tuple[str, str, str]]:
    """
    Extract a single-line `journal = ...` field.
    Returns (prefix_including_open_delim, content_without_delims, tail_including_close_delim).
    Example: ("journal = {", "\\apj", "},")
    Handles `{...}`, quoted "...", and bare values up to comma or line end.
    """
    journal_match = re.search(r'(?i)\bjournal\b', line)
    if not journal_match:
        return None

    # 找到 '=' 之后的值起始位置
    try:
        eq_idx = line.index('=', journal_match.end())
    except ValueError:
        return None

    # 从 '=' 后跳过空格，定位值的第一个字符
    i = eq_idx + 1
    while i < len(line) and line[i].isspace():
        i += 1
    if i >= len(line):
        return None

    open_ch = line[i]
    # 处理以 { 开头的情况（支持嵌套大括号）
    if open_ch == '{':
        open_idx = i
        brace_count = 0
        j = open_idx
        while j < len(line):
            if line[j] == '{':
                brace_count += 1
            elif line[j] == '}':
                brace_count -= 1
                if brace_count == 0:
                    break
            j += 1
        if j >= len(line) or brace_count != 0:
            return None  # unmatched braces
        prefix = line[: open_idx + 1]          # include opening brace
        content = line[open_idx + 1 : j].strip()
        tail = line[j:]                        # from closing brace to line end
        return prefix, content, tail

    # 处理以 " 开头的情况（支持转义）
    if open_ch == '"':
        open_idx = i
        j = open_idx + 1
        while j < len(line):
            if line[j] == '"' and line[j - 1] != '\\':
                break
            j += 1
        if j >= len(line) or line[j] != '"':
            return None  # unmatched quote
        prefix = line[: open_idx + 1]          # include opening quote
        content = line[open_idx + 1 : j].strip()
        tail = line[j:]                        # from closing quote to line end
        return prefix, content, tail

    # Bare value case: read until comma or end of line
    value_start = i
    # Comma usually terminates the field
    comma_idx = line.find(',', value_start)
    if comma_idx == -1:
        # 到行尾为止
        content = line[value_start:].strip()
        prefix = line[:value_start]
        tail = ''
    else:
        content = line[value_start:comma_idx].strip()
        prefix = line[:value_start]
        tail = line[comma_idx:]  # 包括逗号及后续
    return prefix, content, tail
    return prefix, content, tail

def decode_and_normalize(content: str) -> str:
    """
    Decode HTML entities and normalize a string to a compact comparison key.

    Steps:
    - Unescape HTML entities and strip outer braces/quotes
    - Replace LaTeX `\\&` with `&` and normalize `&` to `and`
    - Lowercase, remove diacritics, and strip all non-alphanumeric characters
    The result is a stable key suitable for exact matching in `_REVERSE_MAP`.
    """

    decoded = html.unescape(content).strip().strip('{}"\'')
    decoded = decoded.replace('\\&', '&')
    s = decoded.lower()
    s = s.replace('&', 'and')
    s = unicodedata.normalize('NFD', s)
    s = ''.join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r'[^0-9a-z]+', '', s)
    return s

# Create reverse lookup helper (uses same normalization rules as identification)
def _make_key(s: str) -> str:
    s = s or ''
    # 去掉 LaTeX 命令前导反斜杠
    s = s.lstrip('\\')
    # 解码 HTML 实体并去除外层包裹符号
    decoded = html.unescape(s).replace('\\&', '&').strip().strip('{}"\'\'')
    decoded = decoded.lower()
    # 将 & 视作 "and"
    decoded = decoded.replace('&', 'and')
    # Unicode 规范化并去掉重音
    decoded = unicodedata.normalize('NFD', decoded)
    decoded = ''.join(ch for ch in decoded if not unicodedata.combining(ch))
    # 去掉所有非字母数字字符
    key = re.sub(r'[^0-9a-z]+', '', decoded)
    return key


def decode_to_words(s: str) -> List[str]:
    """
    Decode a string to a list of normalized word tokens.
    Keeps alphanumeric sequences as words, replaces '&' with 'and',
    lowercases and strips accents. This preserves word boundaries so
    fuzzy matching doesn't wrongly match substrings (e.g. 'science' in 'sciences').
    """
    if not s:
        return []
    # remove surrounding braces/quotes and unescape HTML
    decoded = html.unescape(s).strip().strip('{}"\'')
    decoded = decoded.replace('\\&', '&')
    decoded = decoded.lower()
    decoded = decoded.replace('&', 'and')
    decoded = unicodedata.normalize('NFD', decoded)
    decoded = ''.join(ch for ch in decoded if not unicodedata.combining(ch))
    # split on any non-alphanumeric characters to get words
    words = re.split(r'[^0-9a-z]+', decoded)
    # filter out empty tokens
    return [w for w in words if w]


def _is_contiguous_sublist(big: List[str], small: List[str]) -> bool:
    """Return True if `small` appears as a contiguous subsequence of `big`."""
    if not small or not big or len(small) > len(big):
        return False
    for i in range(len(big) - len(small) + 1):
        if big[i:i+len(small)] == small:
            return True
    return False

_REVERSE_MAP = {}
for cmd, (tex_cmd, abbr, full) in JOURNAL_DB.items():
    _REVERSE_MAP[_make_key(tex_cmd)] = cmd
    _REVERSE_MAP[_make_key(abbr)] = cmd
    _REVERSE_MAP[_make_key(full)] = cmd

def identify_content(content: str) -> Tuple[Optional[str], str]:
    """
    Identify the journal field content and return the canonical command key.
    Returns: (command_name or None, source)
    """
    # Case 1: LaTeX command (\apj)
    if content.startswith('\\'):
        cmd = content[1:].lower()
        if cmd in JOURNAL_DB:
            return cmd, 'cmd'
        return None, f'unknown_cmd:{content}'
    
    # Case 2: plain text (abbreviation or full name)
    # Normalize for matching
    normalized = decode_and_normalize(content)
    
    if normalized in _REVERSE_MAP:
        return _REVERSE_MAP[normalized], 'text'
    
    # Case 3: fuzzy-match full names based on word boundaries
    content_words = decode_to_words(content)
    for cmd, (_, _, full) in JOURNAL_DB.items():
        full_words = decode_to_words(full)
        if not full_words:
            continue
        # 完全相同的词序列（最高优先级）
        if content_words == full_words:
            return cmd, 'fuzzy'

        # If the full name is a single word (e.g. 'Science'), only match when
        # the content is exactly that single token. This avoids matching
        # 'Astrophysics and Space Science' to 'Science'.
        if len(full_words) == 1:
            if len(content_words) == 1 and content_words[0] == full_words[0]:
                return cmd, 'fuzzy'
            # 否则跳过单词子串匹配
            continue

        # 对于多词期刊名，允许作为连续子序列出现在内容中（比如 'Astronomy and Astrophysics'）
        if _is_contiguous_sublist(content_words, full_words) or _is_contiguous_sublist(full_words, content_words):
            return cmd, 'fuzzy'
    
    return None, f'unknown:{content}'

def convert_content(cmd: str, output_format: str) -> str:
    """Return representation for `cmd` based on `output_format` (cmd/abbr/full)."""
    if output_format == 'cmd':
        return JOURNAL_DB[cmd][0]
    elif output_format == 'abbr':
        return JOURNAL_DB[cmd][1]
    else:
        return JOURNAL_DB[cmd][2]

def process_file(input_path: Path, output_path: Path, output_format: str, verbose: bool) -> Tuple[int, Set[str]]:
    """
    Process a single BibTeX file.
    Returns: (converted_count, set_of_unknown_entries)
    """
    print(f"\n📄 Processing: {input_path}")
    
    try:
        content = input_path.read_text(encoding='utf-8', errors='ignore')
        lines = content.splitlines()
    except Exception as e:
        print(f"❌ Error reading file: {e}", file=sys.stderr)
        return 0, set()
    
    converted_count = 0
    unknown_set = set()
    modified = False
    
    for i, line in enumerate(lines, 1):
        # 快速跳过非journal行
        if not re.search(r'journal\s*=', line, re.IGNORECASE):
            continue
        
        result = extract_journal_line(line)
        if not result:
            if verbose:
                print(f"  ⚠️  Line {i}: format mismatch - {line.strip()[:50]}...")
            continue
        
        prefix, content, tail = result
        
        # 识别内容
        cmd, source = identify_content(content)
        
        if cmd is None:
            unknown_set.add(f"Line {i}: {content}")
            if verbose:
                print(f"  ❌ Line {i}: Unrecognized -> {content}")
            continue
        
        # Convert (replace only when needed)
        new_content = convert_content(cmd, output_format)
        # 如果内容已经是目标格式，跳过以避免冗余写入
        if content == new_content:
            if verbose:
                print(f"  ⇆ Line {i}: already target format, skipping -> {content}")
            continue

        lines[i-1] = f"{prefix}{new_content}{tail}"
        converted_count += 1
        modified = True

        if verbose:
            print(f"  ✅ Line {i}: {content} -> {new_content}")
    
    # Save (only write when there are actual modifications)
    if not modified:
        if verbose:
            print(f"✨ No changes needed: {input_path} unchanged, not writing {output_path}")
        else:
            print(f"✨ No changes needed: {input_path} unchanged")
    else:
        try:
            output_path.write_text('\n'.join(lines), encoding='utf-8')
            print(f"✅ Saved to: {output_path}")
        except Exception as e:
            print(f"❌ Error writing file: {e}", file=sys.stderr)
            return 0, set()
    
    return converted_count, unknown_set

def main():
    parser = argparse.ArgumentParser(
        description='BibTeX journal name converter - process ADS output',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=('example usage:\n'
            '  %(prog)s -f full -i ads.bib -o refs.bib\n'
            '  %(prog)s -f abbr -i "raw_*.bib" -o cleaned/\n'
            '  %(prog)s -f cmd -i input.bib -o output.bib -v'
            )
        )
    
    parser.add_argument('-f', '--format', choices=['cmd', 'abbr', 'full'],
                       required=True, help='Output format: cmd=LaTeX command, abbr=abbreviation, full=full name')
    parser.add_argument('-i', '--input', type=str, required=True,
                       help='Input file or glob pattern (e.g. *.bib)')
    parser.add_argument('-o', '--output', type=str, required=True,
                       help='Output file or directory')
    parser.add_argument('-v', '--verbose', action='store_true',
                       help='Show verbose conversion details')
    
    args = parser.parse_args()
    
    # 查找输入文件
    if '*' in args.input or '?' in args.input:
        input_files = list(Path('.').glob(args.input))
    else:
        input_file = Path(args.input)
        if not input_file.exists():
            print(f"❌ Error: input file does not exist: {input_file}", file=sys.stderr)
            sys.exit(1)
        input_files = [input_file]
    
    if not input_files:
        print(f"❌ Error: no matching files for: {args.input}", file=sys.stderr)
        sys.exit(1)
    
    # 确定输出
    output_path = Path(args.output)
    is_output_dir = len(input_files) > 1 or output_path.is_dir() or args.output.endswith('/')
    
    total_converted = 0
    all_unknown = set()
    
    print(f"🔍 Found {len(input_files)} files")
    
    for input_file in input_files:
        if is_output_dir:
            out_file = output_path / input_file.name
        else:
            out_file = output_path
        
        count, unknown = process_file(input_file, out_file, args.format, args.verbose)
        total_converted += count
        all_unknown.update(unknown)
    
    # Final report
    print("\n" + "="*60)
    print("📊 Final report")
    print(f"   Total conversions: {total_converted}")
    
    if all_unknown:
        print(f"\n🚨  Entries requiring manual review ({len(all_unknown)}):")
        for item in sorted(all_unknown):
            print(f"   - {item}")
        
        print("\n💡 How to fix:")
        print("   1. Edit the script's JOURNAL_DB dictionary")
        print("   2. Add missing journal definitions")
        print("   3. Re-run the script")
    else:
        print("✨ All entries processed successfully")

if __name__ == '__main__':
    main()