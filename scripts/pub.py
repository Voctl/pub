#!/usr/bin/env python3
"""pub -- lightweight UNIX manual page archive."""

import argparse
import bz2
import datetime
import gzip
import hashlib
import html
import json
import lzma
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import urllib.parse

MAX_SOURCE_BYTES = 4 * 1024 * 1024
MANDOC_TIMEOUT = 30

SECTION_ORDER = ['1', '2', '2type', '2const', '3', '3p', '3type', '3const',
                 '3head', '3attr', '4', '5', '6', '7', '8', '9']
SECTION_NAMES = {
    '1': 'General commands',
    '2': 'System calls',
    '2type': 'System call types',
    '2const': 'System call constants',
    '3': 'Library functions',
    '3p': 'POSIX interfaces',
    '3type': 'Data types',
    '3const': 'Constants',
    '3head': 'Headers',
    '3attr': 'Function attributes',
    '4': 'Device drivers',
    '5': 'File formats',
    '6': 'Games',
    '7': 'Miscellaneous',
    '8': 'System administration',
    '9': 'Kernel interfaces',
}
COMPRESSION_SUFFIXES = ('.gz', '.bz2', '.xz')
SECTION_PATTERN = r'(?:2const|2type|3attr|3type|3const|3head|3p|[1-9])'
MANFILE_RE = re.compile(r'^([A-Za-z0-9_][A-Za-z0-9_.+-]*)\.(' + SECTION_PATTERN + r')$')
SAFE_NAME_RE = re.compile(r'^[A-Za-z0-9_][A-Za-z0-9_.+-]*$')
SLUG_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]*$')
MAN_DIR_RE = re.compile(r'^man(' + SECTION_PATTERN + r')$')

# Audited redistribution status for license identifiers found in manual
# sources.  A page is published only when its collection is explicitly marked
# verified AND every license detected for the page is in this verified table.
LICENSE_INFO = {
    'MIT': {
        'name': 'MIT License',
        'verified': True,
        'permission': 'Permission is granted to use, copy, modify, merge, '
                      'publish, distribute, sublicense, and sell copies of '
                      'the work.',
        'conditions': 'Include the copyright notice and permission notice in '
                      'copies or substantial portions; provided without '
                      'warranty.',
    },
    'BSD-2-Clause': {
        'name': 'BSD 2-Clause License',
        'verified': True,
        'permission': 'Redistribution and use in source and binary forms, '
                      'with or without modification, are permitted.',
        'conditions': 'Retain the copyright notice, conditions, and '
                      'disclaimer in source and documentation; provided '
                      'without warranty.',
    },
    'BSD-3-Clause': {
        'name': 'BSD 3-Clause License',
        'verified': True,
        'permission': 'Redistribution and use in source and binary forms, '
                      'with or without modification, are permitted.',
        'conditions': 'Retain the copyright notice, conditions, and '
                      'disclaimer; do not use the copyright holder or '
                      'contributors to endorse derived products; provided '
                      'without warranty.',
    },
    'BSD-4-Clause-UC': {
        'name': 'BSD 4-Clause License (University of California)',
        'verified': True,
        'permission': 'Redistribution and use in source and binary forms, '
                      'with or without modification, are permitted.',
        'conditions': 'Retain the copyright notice, conditions, and '
                      'disclaimer; retain the University of California '
                      'advertising acknowledgement; do not use University '
                      'names to endorse derived products; provided without '
                      'warranty.',
    },
    '0BSD': {
        'name': 'BSD Zero Clause License',
        'verified': True,
        'permission': 'Permission to use, copy, modify, and/or distribute '
                      'the software for any purpose with or without fee is '
                      'granted.',
        'conditions': 'No attribution condition; the software is provided '
                      'without warranty. Linux man-pages 6.21.1 marks one '
                      'page with SPDX identifier 0BSD but omits a separate '
                      'LICENSES/0BSD file; the standard SPDX 0BSD text is '
                      'reproduced here.',
    },
    'GPL-1.0-or-later': {
        'name': 'GNU General Public License version 1 or later',
        'verified': True,
        'permission': 'Copy, modify, and redistribute the work under the '
                      'terms of the GPL, version 1 or any later version.',
        'conditions': 'Preserve copyright and license notices, provide the '
                      'corresponding source, and distribute derivative works '
                      'under the GPL.',
    },
    'GPL-2.0-only': {
        'name': 'GNU General Public License version 2 only',
        'verified': True,
        'permission': 'Copy, modify, and redistribute the work under GPL '
                      'version 2.',
        'conditions': 'Preserve copyright and license notices, provide the '
                      'corresponding source, and distribute derivative works '
                      'under GPL version 2.',
    },
    'GPL-2.0-or-later': {
        'name': 'GNU General Public License version 2 or later',
        'verified': True,
        'permission': 'Copy, modify, and redistribute the work under the '
                      'terms of GPL version 2 or any later version.',
        'conditions': 'Preserve copyright and license notices, provide the '
                      'corresponding source, and distribute derivative works '
                      'under the GPL.',
    },
    'GPL-3.0-or-later': {
        'name': 'GNU General Public License version 3 or later',
        'verified': True,
        'permission': 'Copy, modify, and redistribute the work under the '
                      'terms of GPL version 3 or any later version.',
        'conditions': 'Preserve copyright and license notices, provide the '
                      'corresponding source, and distribute derivative works '
                      'under the GPL.',
    },
    'LGPL-3.0-or-later': {
        'name': 'GNU Lesser General Public License version 3 or later',
        'verified': True,
        'permission': 'Copy, modify, and redistribute the work under the '
                      'terms of LGPL version 3 or any later version.',
        'conditions': 'Preserve copyright and license notices, provide the '
                      'corresponding source, and comply with LGPL linking and '
                      'combined-work terms.',
    },
    'LGPL-3.0-linking-exception': {
        'name': 'LGPL version 3 linking exception',
        'verified': True,
        'permission': 'Additional permission for certain combined works to '
                      'link with the library without extra source or '
                      'installation information.',
        'conditions': 'The remaining LGPL version 3 terms still apply.',
    },
    'Linux-man-pages-copyleft': {
        'name': 'Linux man-pages copyleft permission notice',
        'verified': True,
        'permission': 'Verbatim copies may be made and distributed; modified '
                      'versions may be copied and distributed.',
        'conditions': 'Preserve the copyright and permission notice; '
                      'distribute modified/derived works under an identical '
                      'permission notice; formatted versions not accompanied '
                      'by source must acknowledge the copyright and '
                      'authors.',
    },
    'Linux-man-pages-copyleft-2-para': {
        'name': 'Linux man-pages two-paragraph copyleft notice',
        'verified': True,
        'permission': 'Verbatim copies may be made and distributed; modified '
                      'versions may be copied and distributed.',
        'conditions': 'Preserve the copyright and permission notice; '
                      'distribute modified/derived works under an identical '
                      'permission notice.',
    },
    'Linux-man-pages-copyleft-var': {
        'name': 'Linux man-pages copyleft notice (variant)',
        'verified': True,
        'permission': 'Verbatim copies may be made and distributed; modified '
                      'versions may be copied and distributed.',
        'conditions': 'Preserve the copyright and permission notice; '
                      'distribute modified/derived works under an identical '
                      'permission notice; formatted versions not accompanied '
                      'by source must acknowledge the copyright and authors.',
    },
    'Linux-man-pages-1-para': {
        'name': 'Linux man-pages one-paragraph permission notice',
        'verified': True,
        'permission': 'Permission is granted to distribute possibly modified '
                      'copies of the page.',
        'conditions': 'Include the source header verbatim; add the modifying '
                      'author and date to the header for nontrivial '
                      'modifications. The source and complete header are '
                      'preserved on this site.',
    },
    'Linux-man-pages-free': {
        'name': 'Linux man-pages legacy freely redistributable notice',
        'verified': True,
        'permission': 'Explicit permission in the source header to freely '
                      'modify and distribute the page.',
        'conditions': 'Preserve the copyright notice and the source header '
                      'statement.',
    },
    'Regex-license': {
        'name': 'Henry Spencer regex permission notice',
        'verified': True,
        'permission': 'Permission is granted to use, alter, and redistribute '
                      'the software for any purpose on any computer system.',
        'conditions': 'Do not misrepresent the origin or altered status; keep '
                      'credits in documentation; do not remove or alter the '
                      'notice; author is not responsible for consequences.',
    },
    'Public-domain': {
        'name': 'Public domain dedication',
        'verified': True,
        'permission': 'The source explicitly dedicates the work to the public '
                      'domain.',
        'conditions': 'No copyright conditions; preserve the source and '
                      'notice for provenance.',
    },
    'BSD-ONELINE-CDROM': {
        'name': 'Legacy BSD-on-CD-ROM one-line reference',
        'verified': False,
        'permission': 'Not verified: the header only says the page was taken '
                      'from the 4.4BSD-Lite CDROM (BSD license) without '
                      'stating the full terms or copyright holder.',
        'conditions': 'Excluded from public output pending clarification.',
    },
}

# Standard SPDX text for 0BSD.  Linux man-pages 6.21.1 uses the identifier
# but does not ship LICENSES/0BSD.txt, so this is displayed with an explicit
# note rather than pretending it came from the upstream tarball.
EXTRA_LICENSE_TEXTS = {
    '0BSD': """\
BSD Zero Clause License

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH
REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY
AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT,
INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM
LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR
OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR
PERFORMANCE OF THIS SOFTWARE.
""",
}

LEGACY_INLINE_LICENSES = {
    'Public-domain',
    'Linux-man-pages-free',
    'Regex-license',
}


class PubError(Exception):
    pass


class InvalidManual(Exception):
    pass


# ---------------------------------------------------------------------------
# Paths and configuration
# ---------------------------------------------------------------------------

def _home_default(*parts):
    return os.path.join(os.path.expanduser('~'), '.local', 'share', *parts)


def data_dir():
    return os.path.abspath(os.environ.get('PUB_DATA') or _home_default('pub-data'))


def site_dir():
    return os.path.abspath(os.environ.get('PUB_SITE') or _home_default('pub-site'))


def config_path():
    return os.path.abspath(os.environ.get('PUB_CONFIG') or
                            os.path.join(data_dir(), 'config.json'))


def collections_dir():
    return os.path.join(data_dir(), 'collections')


def pages_dir():
    return os.path.join(data_dir(), 'pages')


def metadata_dir():
    return os.path.join(data_dir(), 'metadata')


def staging_dir():
    return os.path.join(data_dir(), 'staging')


def mandoc_bin():
    return os.environ.get('MANDOC') or 'mandoc'


def load_config():
    path = config_path()
    if not os.path.isfile(path):
        return {'collections': []}
    try:
        with open(path, encoding='utf-8') as fh:
            cfg = json.load(fh)
    except (OSError, ValueError) as exc:
        raise PubError(f'cannot read config {path}: {exc}')
    if not isinstance(cfg, dict):
        raise PubError(f'invalid config {path}: expected JSON object')
    cols = cfg.get('collections')
    if cols is None:
        cfg['collections'] = []
    elif not isinstance(cols, list):
        raise PubError(f'invalid config {path}: collections must be a list')
    return cfg


def atomic_write(path, data, binary=False):
    parent = os.path.dirname(path) or '.'
    os.makedirs(parent, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.' + os.path.basename(path) + '.tmp.',
                               dir=parent)
    try:
        mode = 'wb' if binary else 'w'
        kwargs = {} if binary else {'encoding': 'utf-8'}
        with os.fdopen(fd, mode, **kwargs) as fh:
            fh.write(data)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def save_config(cfg):
    atomic_write(config_path(), json.dumps(cfg, indent=2) + '\n')


def ensure_layout():
    for d in (data_dir(), collections_dir(), pages_dir(),
              metadata_dir(), staging_dir()):
        os.makedirs(d, exist_ok=True)


def is_within(root, path):
    root_real = os.path.realpath(root)
    try:
        path_real = os.path.realpath(path)
        return os.path.commonpath([root_real, path_real]) == root_real
    except (OSError, ValueError):
        return False


def safe_slug(slug):
    if not slug or not SLUG_RE.match(slug):
        raise PubError(f'invalid collection name: {slug!r}')
    return slug


def derive_slug(directory):
    base = os.path.basename(os.path.normpath(directory))
    slug = re.sub(r'[^A-Za-z0-9_-]+', '-', base).strip('-').lower()
    if not slug or not SLUG_RE.match(slug):
        slug = 'collection'
    return slug


# ---------------------------------------------------------------------------
# Mandoc
# ---------------------------------------------------------------------------

def _run_mandoc(args, text=None, timeout=MANDOC_TIMEOUT):
    cmd = [mandoc_bin()] + args
    try:
        res = subprocess.run(
            cmd,
            input=text.encode('utf-8') if text is not None else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
        )
    except FileNotFoundError:
        raise PubError(f'mandoc not found: {mandoc_bin()} (install mandoc)')
    except subprocess.TimeoutExpired:
        raise PubError('mandoc timed out')
    except OSError as exc:
        raise PubError(f'cannot run mandoc: {exc}')
    return res


def mandoc_lint(text=None, path=None):
    args = ['-Tlint']
    if path is not None:
        args.append(path)
        res = _run_mandoc(args)
    else:
        res = _run_mandoc(args, text=text or '')
    out = (res.stderr + res.stdout).decode('utf-8', errors='replace')
    lines = [line for line in out.splitlines() if line.strip()]
    errors = [line for line in lines if 'ERROR:' in line]
    # mandoc's lint exit status encodes the highest message category, so
    # warnings and style notes produce nonzero exits; only ERROR lines are fatal.
    bad_rc = bool(errors) or res.returncode < 0
    return errors, lines, bad_rc


def mandoc_html(path=None, text=None):
    args = ['-Thtml', '-O', 'fragment']
    if path is not None:
        args.append(path)
        res = _run_mandoc(args)
    else:
        res = _run_mandoc(args, text=text or '')
    out = res.stdout.decode('utf-8', errors='replace')
    err = res.stderr.decode('utf-8', errors='replace')
    if res.returncode != 0 or '<div class="manual-text">' not in out:
        detail = err.strip().splitlines()
        msg = detail[0] if detail else f'mandoc failed with status {res.returncode}'
        raise PubError(f'mandoc conversion failed: {msg}')
    return out


def validate_manual_text(text, label):
    errors, lines, bad_rc = mandoc_lint(text=text)
    if bad_rc or errors:
        detail = '; '.join(errors or lines[:2]) or 'mandoc lint failed'
        raise InvalidManual(detail)
    mandoc_html(text=text)
    return lines


# ---------------------------------------------------------------------------
# Source reading and filename handling
# ---------------------------------------------------------------------------

def split_compression(filename):
    for suffix in COMPRESSION_SUFFIXES:
        if filename.endswith(suffix):
            return filename[:-len(suffix)], suffix
    return filename, None


def parse_man_filename(filename):
    base, comp = split_compression(filename)
    m = MANFILE_RE.match(base)
    if not m:
        return None
    return m.group(1), m.group(2), comp


def read_bytes(path, compression):
    try:
        if compression == '.gz':
            with open(path, 'rb') as raw:
                with gzip.GzipFile(fileobj=raw) as fh:
                    data = fh.read(MAX_SOURCE_BYTES + 1)
        elif compression == '.bz2':
            with bz2.BZ2File(path, 'rb') as fh:
                data = fh.read(MAX_SOURCE_BYTES + 1)
        elif compression == '.xz':
            with lzma.open(path, 'rb') as fh:
                data = fh.read(MAX_SOURCE_BYTES + 1)
        else:
            with open(path, 'rb') as fh:
                data = fh.read(MAX_SOURCE_BYTES + 1)
    except (OSError, EOFError, ValueError, lzma.LZMAError) as exc:
        raise PubError(f'cannot read: {exc}')
    if len(data) > MAX_SOURCE_BYTES:
        raise PubError('file too large')
    return data


def decode_manual_bytes(data):
    if not data:
        raise PubError('empty file')
    if b'\x00' in data:
        raise PubError('binary data')
    try:
        return data.decode('utf-8'), 'utf-8'
    except UnicodeDecodeError:
        try:
            return data.decode('latin-1'), 'latin-1'
        except UnicodeDecodeError:
            raise PubError('cannot decode text')


def directive(line):
    s = line.strip()
    if not s.startswith('.'):
        return None, None
    if s.startswith('.\\"'):
        return None, None
    parts = s.split(None, 1)
    macro = parts[0][1:]
    args = parts[1] if len(parts) > 1 else ''
    return macro, args


def first_directive(text):
    for line in text.splitlines():
        macro, args = directive(line)
        if macro is not None:
            return macro, args
    return None, None


def split_args(args):
    try:
        return shlex.split(args, posix=True)
    except ValueError:
        return args.split()


def clean_arg_string(args):
    s = args.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
        s = s[1:-1]
    return s


def detect_format(text):
    for line in text.splitlines():
        s = line.lstrip()
        if re.match(r'^\.(?:Dd|Dt)(?:\s|$)', s):
            return 'mdoc'
        if re.match(r'^\.TH(?:\s|$)', s):
            return 'man'
    return None


def clean_name_tokens(args):
    out = []
    for tok in re.findall(r'[A-Za-z0-9_.+-]+', args):
        tok = tok.strip('.,')
        if tok and SAFE_NAME_RE.match(tok):
            out.append(tok)
    return out


def normalize_section(section):
    value = str(section).strip().lower()
    return value if value in SECTION_ORDER else str(section).strip()


COMMENT_LINE_RE = re.compile(r'^(?:\.\\"|\'\\")\s?(.*)$')
LEGAL_KEYWORDS = (
    'copyright', 'spdx', 'license', 'public domain', 'permission is granted',
    'permission is hereby', 'permission to copy', 'redistribute',
    'redistribution', 'may be freely', 'freely modified',
)
LEGACY_LICENSES = {
    'PUBLIC_DOMAIN': 'Public-domain',
    'FREELY_REDISTRIBUTABLE': 'Linux-man-pages-free',
    'BSD_ONELINE_CDROM': 'BSD-ONELINE-CDROM',
}


def extract_legacy_license_blocks(header_region):
    """Return (tag, license comment text) pairs from %%%LICENSE blocks."""
    blocks = []
    tag = None
    contents = []
    for line in header_region.splitlines():
        m = COMMENT_LINE_RE.match(line.strip())
        if not m:
            continue
        content = m.group(1).rstrip()
        start = re.search(r'%%%LICENSE_START\(([^)]*)\)', content)
        if start:
            tag = start.group(1).strip()
            contents = []
            continue
        if tag is None:
            continue
        if '%%%LICENSE_END' in content:
            blocks.append((tag, '\n'.join(contents)))
            tag = None
            contents = []
        else:
            contents.append(content)
    if tag is not None:
        blocks.append((tag, '\n'.join(contents)))
    return blocks


def classify_legacy_permissive(block):
    lower = block.lower()
    if 'permission is hereby granted, free of charge' in lower:
        return 'MIT'
    if 'advertising materials' in lower:
        return 'BSD-4-Clause-UC'
    if ('redistributions of source code' in lower and
            'redistributions in binary form' in lower):
        return 'BSD-3-Clause'
    return 'Unverified-PERMISSIVE_MISC'


def extract_source_notice(text):
    """Preserve the complete leading copyright and license comment block."""
    lines = text.splitlines()[:400]
    comments = []
    for index, line in enumerate(lines):
        m = COMMENT_LINE_RE.match(line.strip())
        if m:
            content = m.group(1).rstrip()
            if content in ('t', 'et', 'e'):
                continue
            comments.append((index, content))

    selected = {}
    in_block = False
    block_ended = False
    for pos, (line_index, content) in enumerate(comments):
        lower = content.lower()
        if '%%%LICENSE_START' in content:
            in_block = True
            block_ended = False
            selected[pos] = content
            continue
        if in_block:
            selected[pos] = content
            if '%%%LICENSE_END' in content:
                in_block = False
                block_ended = True
            continue
        if any(keyword in lower for keyword in LEGAL_KEYWORDS):
            selected[pos] = content
            # Include an immediately following comment continuation, such as
            # the date line after "This file is in the public domain".
            nxt = pos + 1
            if nxt < len(comments):
                next_index, next_content = comments[nxt]
                if (next_index == line_index + 1 and next_content.strip() and
                        nxt not in selected and
                        not any(keyword in next_content.lower()
                                for keyword in ('spdx', 'copyright', 'license'))):
                    selected[nxt] = next_content
            continue
        if block_ended and not content.strip():
            continue
    if not selected:
        return ''
    return '\n'.join(selected[pos] for pos in sorted(selected)
                     if selected[pos].strip())


def detect_license_ids(text, source_notice=''):
    """Identify license identifiers from SPDX comments or legacy headers."""
    ids = []
    header_region = '\n'.join(text.splitlines()[:400])
    spdx_ids = []
    for m in re.finditer(r'SPDX-License-Identifier:\s*([^\s*]+)',
                         header_region):
        expression = re.sub(r'\s+', ' ', m.group(1).strip())
        for token in re.split(r'\s+(?:AND|OR|WITH)\s+', expression):
            token = token.strip()
            if token and token not in spdx_ids:
                spdx_ids.append(token)
    if spdx_ids:
        return spdx_ids

    for tag, block in extract_legacy_license_blocks(header_region):
        if tag == 'PERMISSIVE_MISC':
            mapped = classify_legacy_permissive(block)
        elif tag == 'MISC':
            lower = block.lower()
            if ('permission is granted to anyone to use this software' in lower
                    and 'this notice may not be removed' in lower):
                mapped = 'Regex-license'
            else:
                mapped = 'Unverified-MISC'
        else:
            mapped = LEGACY_LICENSES.get(tag, f'Unverified-{tag or "unknown"}')
        if mapped not in ids:
            ids.append(mapped)
    if ids:
        return ids

    lower_notice = source_notice.lower()
    if 'public domain' in lower_notice:
        return ['Public-domain']
    if 'permission is hereby granted, free of charge' in lower_notice:
        return ['MIT']
    if ('permission is granted to anyone to use this software' in lower_notice
            and 'this notice may not be removed' in lower_notice):
        return ['Regex-license']
    return []


def license_is_verified(license_ids):
    return bool(license_ids) and all(
        LICENSE_INFO.get(lid, {}).get('verified') is True
        for lid in license_ids)


def license_anchor(license_id):
    slug = re.sub(r'[^A-Za-z0-9_.-]+', '-', str(license_id)).strip('-')
    return 'license-' + (slug or 'unknown')


def parse_section_xr(args):
    toks = split_args(args)
    if not toks:
        return []
    out = []
    i = 0
    while i < len(toks):
        name = toks[i].strip(',')
        if not SAFE_NAME_RE.match(name or ''):
            i += 1
            continue
        section = None
        if i + 1 < len(toks):
            cand = normalize_section(toks[i + 1].strip(','))
            if cand in SECTION_ORDER:
                section = cand
                i += 1
        if section is None:
            section = '1'
        out.append({'name': name, 'section': section})
        i += 1
    return out


def add_unique(seq, value):
    if value and value not in seq:
        seq.append(value)


# ---------------------------------------------------------------------------
# Manual source metadata parsing
# ---------------------------------------------------------------------------

def parse_manual_text(text, filename_name, filename_section):
    fmt = detect_format(text)
    if fmt is None:
        raise InvalidManual('not a man(7) or mdoc(7) manual source')
    if fmt == 'mdoc':
        return parse_mdoc(text, filename_name, filename_section)
    return parse_man(text, filename_name, filename_section)


def parse_mdoc(text, filename_name, filename_section):
    aliases = []
    headers = []
    types = []
    constants = []
    functions = []
    references = []
    description = ''
    date = ''
    os_name = ''
    manual = ''
    dt_name = filename_name
    dt_section = filename_section

    in_name = False
    lines = text.splitlines()
    for line in lines:
        macro, args = directive(line)
        if macro is None:
            continue
        if macro == 'Dd':
            date = clean_arg_string(args)
        elif macro == 'Dt':
            toks = split_args(args)
            if toks:
                dt_name = toks[0]
            if len(toks) > 1 and normalize_section(toks[1]) in SECTION_ORDER:
                dt_section = normalize_section(toks[1])
            if len(toks) > 2:
                manual = ' '.join(toks[2:])
        elif macro == 'Os':
            os_name = args.strip()
        elif macro == 'Sh':
            heading = clean_arg_string(args).strip().upper()
            in_name = (heading == 'NAME')
        elif macro == 'Nm' and in_name:
            if args.strip():
                for tok in clean_name_tokens(args):
                    add_unique(aliases, tok)
            else:
                add_unique(aliases, filename_name)
        elif macro == 'Nd' and in_name:
            description = clean_arg_string(args)
        elif macro == 'In':
            h = clean_arg_string(args).strip()
            h = h.strip('<>').strip()
            if h:
                add_unique(headers, h)
        elif macro == 'Vt':
            v = args.strip()
            if v:
                add_unique(types, v)
        elif macro == 'Dv':
            v = clean_arg_string(args).strip()
            if v:
                add_unique(constants, v)
        elif macro in ('Fn', 'Fo'):
            toks = split_args(args)
            if toks and SAFE_NAME_RE.match(toks[0]):
                add_unique(functions, toks[0])
        elif macro == 'Xr':
            for xr in parse_section_xr(args):
                if xr not in references:
                    references.append(xr)
        elif macro == 'Fd':
            m = re.search(r'#include\s*[<"]([^>"]+)[>"]', args)
            if m:
                add_unique(headers, m.group(1))

    if not aliases:
        aliases = [filename_name]
    if filename_name not in aliases:
        aliases.insert(0, filename_name)
    title = f'{dt_name.upper()}({dt_section})'
    return {
        'format': 'mdoc',
        'title': title,
        'description': description,
        'aliases': aliases,
        'date': date,
        'os': os_name,
        'manual': manual,
        'headers': headers,
        'types': types,
        'constants': constants,
        'functions': functions,
        'references': references,
    }


def parse_man_name_section(text):
    collecting = False
    pieces = []
    for line in text.splitlines():
        macro, args = directive(line)
        if macro == 'SH':
            heading = clean_arg_string(args).strip().upper()
            if heading == 'NAME':
                collecting = True
                continue
            if collecting:
                break
        if macro == 'SS' and collecting:
            break
        if not collecting:
            continue
        if macro is None:
            s = line.strip()
            if s and not s.startswith('.\\"'):
                pieces.append(s)
        elif macro in ('B', 'I', 'SM', 'SB'):
            s = ' '.join(split_args(args))
            if s:
                pieces.append(s)
        elif macro in ('BR', 'BI', 'RB', 'RI', 'IR', 'IB'):
            toks = split_args(args)
            if toks:
                pieces.append(''.join(toks))
    return ' '.join(pieces)


def parse_man(text, filename_name, filename_section):
    th_args = []
    for line in text.splitlines():
        macro, args = directive(line)
        if macro == 'TH':
            th_args = split_args(args)
            break

    title_name = filename_name
    title_section = filename_section
    date = ''
    os_name = ''
    manual = ''
    if th_args:
        if len(th_args) > 0 and th_args[0]:
            title_name = th_args[0]
        if len(th_args) > 1 and th_args[1]:
            title_section = normalize_section(th_args[1])
        if len(th_args) > 2:
            date = th_args[2]
        if len(th_args) > 3:
            os_name = th_args[3]
        if len(th_args) > 4:
            manual = th_args[4]

    name_line = parse_man_name_section(text)
    aliases = []
    description = ''
    if name_line:
        parts = re.split(r'\s*(?:\\-|\\\(em|\\\[em\])\s*', name_line, maxsplit=1)
        if len(parts) != 2:
            parts = re.split(r'\s+-\s+', name_line, maxsplit=1)
        if len(parts) != 2:
            parts = re.split(r'\s+(?:\u2014|\u2013)\s+', name_line, maxsplit=1)
        if len(parts) == 2:
            names_part, description = parts[0], parts[1].strip()
        else:
            names_part = name_line
        for tok in re.findall(r'[A-Za-z0-9_.+-]+', names_part):
            tok = tok.strip('.,')
            if tok and SAFE_NAME_RE.match(tok):
                add_unique(aliases, tok)
    if not aliases:
        aliases = [filename_name]
    if filename_name not in aliases:
        aliases.insert(0, filename_name)

    headers = []
    for m in re.finditer(r'#include\s*[<"]([^>"]+)[>"]', text):
        add_unique(headers, m.group(1))

    references = []
    for line in text.splitlines():
        macro, args = directive(line)
        if macro == 'Xr':
            for xr in parse_section_xr(args):
                if xr not in references:
                    references.append(xr)
    for m in re.finditer(
            r'(?<![A-Za-z0-9_])([A-Za-z_][A-Za-z0-9_.+-]*)\s*\((' +
            SECTION_PATTERN + r')\)', text):
        xr = {'name': m.group(1), 'section': m.group(2)}
        if not (xr['name'].lower() == filename_name.lower() and
                xr['section'] == filename_section):
            if xr not in references:
                references.append(xr)

    title = f'{title_name.upper()}({title_section})'
    return {
        'format': 'man',
        'title': title,
        'description': description,
        'aliases': aliases,
        'date': date,
        'os': os_name,
        'manual': manual,
        'headers': headers,
        'types': [],
        'constants': [],
        'functions': [],
        'references': references,
    }


# ---------------------------------------------------------------------------
# Collection import
# ---------------------------------------------------------------------------

def candidate_files(root, warnings):
    files = []

    def consider(path, relbase):
        name = os.path.basename(path)
        if name.startswith('.'):
            return
        if parse_man_filename(name) is None:
            return
        files.append((path, os.path.join(relbase, name)))

    try:
        entries = sorted(os.scandir(root), key=lambda e: e.name)
    except OSError as exc:
        raise PubError(f'cannot read directory {root}: {exc}')
    for entry in entries:
        if entry.name.startswith('.'):
            continue
        path = entry.path
        if entry.is_symlink() and entry.is_dir():
            warnings.append(f'symlinked directory skipped: {entry.name}')
            continue
        if entry.is_dir(follow_symlinks=False):
            if not MAN_DIR_RE.match(entry.name):
                continue
            try:
                subentries = sorted(os.scandir(path), key=lambda e: e.name)
            except OSError as exc:
                warnings.append(f'cannot read {entry.name}: {exc}')
                continue
            for sub in subentries:
                if sub.name.startswith('.'):
                    continue
                consider(sub.path, entry.name)
        else:
            consider(path, '')
    return files


def resolve_so_chain(root, origin_path, text, depth=0, seen=None):
    if seen is None:
        seen = set()
    if depth > 6:
        raise PubError('redirect chain too deep')
    macro, args = first_directive(text)
    if macro != 'so':
        return text, origin_path, text
    target = clean_arg_string(args).strip()
    if not target:
        raise PubError('empty .so redirect')
    candidates = []
    if os.path.isabs(target):
        candidates.append(target)
    else:
        candidates.append(os.path.join(root, target))
        candidates.append(os.path.join(os.path.dirname(origin_path), target))
    found = None
    for candidate in candidates:
        variations = [candidate]
        base, comp = split_compression(candidate)
        if comp is None:
            variations += [candidate + sfx for sfx in COMPRESSION_SUFFIXES]
        for cand in variations:
            if not os.path.lexists(cand):
                continue
            if parse_man_filename(os.path.basename(cand)) is None:
                continue
            real = os.path.realpath(cand)
            if not is_within(root, real):
                raise PubError('redirect escapes source directory')
            if not os.path.isfile(real):
                continue
            found = cand
            break
        if found:
            break
    if found is None:
        raise PubError(f'redirect target not found or unsafe: {target}')
    real = os.path.realpath(found)
    if real in seen:
        raise PubError('redirect cycle')
    seen.add(real)
    _, comp = split_compression(found)
    if comp is None:
        _, comp = split_compression(os.path.basename(real))
    data = read_bytes(real, comp)
    subtext, encoding = decode_manual_bytes(data)
    final_text, final_path, final_raw = resolve_so_chain(
        root, real, subtext, depth + 1, seen)
    return final_text, final_path, final_raw


def scan_collection(root, warnings):
    ensure_layout()
    files = candidate_files(root, warnings)
    records = []
    for path, relpath in files:
        rec, errs = inspect_file(root, path, relpath)
        if rec is not None:
            records.append(rec)
        for msg in errs:
            warnings.append(msg)

    # Deterministic de-duplication within a collection.
    grouped = {}
    order = []
    for rec in records:
        key = (rec['name'].lower(), rec['section'])
        if key not in grouped:
            grouped[key] = []
            order.append(key)
        grouped[key].append(rec)

    kept = []
    collisions = []
    for key in order:
        group = grouped[key]
        group.sort(key=lambda r: (0 if not r.get('compressed') else 1,
                                  r['relpath']))
        winner = group[0]
        kept.append(winner)
        for loser in group[1:]:
            collisions.append({
                'name': winner['name'],
                'section': winner['section'],
                'kept': winner['relpath'],
                'skipped': loser['relpath'],
                'collection': winner.get('collection', ''),
            })
    kept.sort(key=lambda r: (SECTION_ORDER.index(r['section'])
                             if r['section'] in SECTION_ORDER else 99,
                             r['name'].lower(), r['relpath']))
    return kept, collisions


def inspect_file(root, path, relpath):
    errors = []
    filename = os.path.basename(path)
    parsed = parse_man_filename(filename)
    if parsed is None:
        return None, errors
    fname, fsection, comp = parsed

    symlink = os.path.islink(path)
    real = os.path.realpath(path)
    if symlink:
        if not is_within(root, real):
            errors.append(f'unsafe symlink skipped: {relpath}')
            return None, errors
        if not os.path.exists(real):
            errors.append(f'broken symlink skipped: {relpath}')
            return None, errors
        if not os.path.isfile(real):
            errors.append(f'non-file symlink skipped: {relpath}')
            return None, errors
    else:
        if not is_within(root, path):
            errors.append(f'outside source directory skipped: {relpath}')
            return None, errors
        if not os.path.isfile(path):
            return None, errors

    read_comp = comp
    if symlink:
        _, read_comp = split_compression(os.path.basename(real))
    try:
        data = read_bytes(real, read_comp)
        raw_text, encoding = decode_manual_bytes(data)
    except PubError as exc:
        errors.append(f'invalid manual source skipped: {relpath}: {exc}')
        return None, errors

    text = raw_text
    resolved_raw = raw_text
    redirect_to = None
    try:
        macro, args = first_directive(text)
        if macro == 'so':
            redirect_to = clean_arg_string(args).strip()
            text, final_path, resolved_raw = resolve_so_chain(root, path, text)
            # Re-decode in case the target had a different encoding.
            text, encoding = decode_manual_bytes(text.encode('utf-8'))
    except PubError as exc:
        errors.append(f'unsafe redirect skipped: {relpath}: {exc}')
        return None, errors

    try:
        meta = parse_manual_text(text, fname, fsection)
        if redirect_to:
            meta['title'] = f'{fname.upper()}({fsection})'
        lint_lines = validate_manual_text(text, relpath)
    except InvalidManual as exc:
        errors.append(f'invalid manual source skipped: {relpath}: {exc}')
        return None, errors
    except PubError:
        raise
    source_notice = extract_source_notice(text)
    license_ids = detect_license_ids(text, source_notice)
    license_verified = license_is_verified(license_ids)

    try:
        st = os.stat(path)
        updated = datetime.datetime.fromtimestamp(
            st.st_mtime, tz=datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    except OSError:
        updated = ''

    stored = f'{fname}.{fsection}'
    rec = {
        'name': fname,
        'section': fsection,
        'title': meta['title'],
        'description': meta['description'],
        'aliases': meta['aliases'],
        'format': meta['format'],
        'date': meta['date'],
        'os': meta['os'],
        'manual': meta['manual'],
        'headers': meta['headers'],
        'types': meta['types'],
        'constants': meta['constants'],
        'functions': meta['functions'],
        'references': meta['references'],
        'relpath': relpath.replace(os.sep, '/'),
        'source_file': filename,
        'stored': stored,
        'compressed': read_comp[1:] if read_comp else None,
        'symlink': symlink,
        'redirect_to': redirect_to,
        'source_notice': source_notice,
        'license_ids': license_ids,
        'license_verified': license_verified,
        'encoding': encoding,
        'updated': updated,
        'sha256': hashlib.sha256(text.encode('utf-8')).hexdigest(),
        'text': text,
        'raw_text': raw_text,
        'resolved_raw_text': resolved_raw,
    }
    if lint_lines:
        limited = [line for line in lint_lines if 'WARNING:' in line or 'STYLE:' in line]
        if limited:
            rec['lint'] = limited[:20]
    return rec, errors


def read_text_options(paths, label):
    out = []
    for path in paths or []:
        real = os.path.realpath(path)
        if not os.path.isfile(real):
            raise PubError(f'{label} file not found: {path}')
        data = read_bytes(real, None)
        try:
            text, _ = decode_manual_bytes(data)
        except PubError as exc:
            raise PubError(f'{label} file invalid: {path}: {exc}')
        out.append({'filename': os.path.basename(path), 'text': text})
    return out


def cmd_import(args):
    directory = args.directory
    if not os.path.exists(directory):
        raise PubError(f'directory not found: {directory}')
    root = os.path.realpath(directory)
    if not os.path.isdir(root):
        raise PubError(f'not a directory: {directory}')

    slug = safe_slug(args.name or derive_slug(root))
    priority = args.priority
    licenses = read_text_options(getattr(args, 'license_file', []), 'license')
    notices = read_text_options(getattr(args, 'notice_file', []), 'notice')
    redistribution_status = getattr(args, 'redistribution', 'unverified')
    redistribution_summary = (getattr(args, 'redistribution_summary', '') or '').strip()
    source_url = (getattr(args, 'source_url', '') or '').strip()
    if redistribution_status not in ('verified', 'unverified'):
        raise PubError(f'invalid redistribution status: {redistribution_status!r}')
    if redistribution_status == 'verified' and not redistribution_summary:
        raise PubError('verified redistribution requires --redistribution-summary')
    redistribution = {
        'status': redistribution_status,
        'summary': redistribution_summary,
        'source_url': source_url,
    }
    ensure_layout()

    warnings = []
    pages, collisions = scan_collection(root, warnings)
    if not pages:
        for msg in warnings:
            print(f'pub: warning: {msg}', file=sys.stderr)
        raise PubError(f'no valid manual pages found in {directory}')

    for rec in pages:
        rec['collection'] = slug
    for col in collisions:
        col['collection'] = slug

    # Stage imported source copies before touching the existing collection.
    stage_parent = staging_dir()
    stage = tempfile.mkdtemp(prefix=f'import-{slug}-', dir=stage_parent)
    try:
        page_stage = os.path.join(stage, 'pages')
        original_stage = os.path.join(page_stage, 'original')
        resolved_stage = os.path.join(page_stage, 'resolved')
        os.makedirs(original_stage)
        os.makedirs(resolved_stage)
        manifest_pages = []
        for rec in pages:
            text = rec.pop('text')
            raw_text = rec.pop('raw_text')
            resolved_raw = rec.pop('resolved_raw_text')
            stored_name = rec['stored']
            out_path = os.path.join(page_stage, stored_name)
            if not is_within(page_stage, out_path):
                raise PubError('unsafe stored path')
            with open(out_path, 'w', encoding='utf-8') as fh:
                fh.write(text)
            original_path = os.path.join(original_stage, stored_name)
            if not is_within(original_stage, original_path):
                raise PubError('unsafe original source path')
            with open(original_path, 'w', encoding='utf-8') as fh:
                fh.write(raw_text)
            rec['original_stored'] = f'original/{stored_name}'
            if resolved_raw != raw_text:
                resolved_path = os.path.join(resolved_stage, stored_name)
                if not is_within(resolved_stage, resolved_path):
                    raise PubError('unsafe resolved source path')
                with open(resolved_path, 'w', encoding='utf-8') as fh:
                    fh.write(resolved_raw)
                rec['source_stored'] = f'resolved/{stored_name}'
            else:
                rec['source_stored'] = f'original/{stored_name}'
            manifest_pages.append(rec)

        now = datetime.datetime.now(datetime.timezone.utc).strftime(
            '%Y-%m-%d %H:%M UTC')
        manifest = {
            'slug': slug,
            'name': args.title or slug,
            'source': root,
            'description': args.description or '',
            'priority': priority,
            'redistribution': redistribution,
            'imported_at': now,
            'pages': manifest_pages,
            'collisions': collisions,
            'warnings': warnings,
            'notices': notices,
            'licenses': licenses,
        }

        col_dir = os.path.join(collections_dir(), slug)
        pages_target = os.path.join(pages_dir(), slug)
        if not is_within(collections_dir(), col_dir):
            raise PubError(f'unsafe collection path: {slug}')
        if not is_within(pages_dir(), pages_target):
            raise PubError(f'unsafe pages path: {slug}')
        os.makedirs(col_dir, exist_ok=True)
        manifest_tmp = os.path.join(stage, 'manifest.json')
        with open(manifest_tmp, 'w', encoding='utf-8') as fh:
            json.dump(manifest, fh, indent=2)
            fh.write('\n')

        # Swap the staged pages directory into place.
        old_pages = None
        if os.path.isdir(pages_target):
            old_pages = pages_target + '.old.' + str(os.getpid())
            os.rename(pages_target, old_pages)
        try:
            os.rename(page_stage, pages_target)
        except Exception:
            if old_pages and os.path.isdir(old_pages):
                os.rename(old_pages, pages_target)
            raise
        if old_pages:
            shutil.rmtree(old_pages, ignore_errors=True)

        os.replace(manifest_tmp, os.path.join(col_dir, 'manifest.json'))
    finally:
        shutil.rmtree(stage, ignore_errors=True)

    cfg = load_config()
    cols = [c for c in cfg.get('collections', []) if c.get('slug') != slug]
    cols.append({
        'slug': slug,
        'name': args.title or slug,
        'source': root,
        'description': args.description or '',
        'priority': priority,
        'redistribution': redistribution,
        'imported_at': datetime.datetime.now(
            datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),
    })
    cfg['collections'] = cols
    save_config(cfg)

    for msg in warnings:
        print(f'pub: warning: {msg}', file=sys.stderr)
    for col in collisions:
        print(f"pub: collision {col['name']}({col['section']}): "
              f"kept {col['kept']}, skipped {col['skipped']}",
              file=sys.stderr)
    print(f'pub: imported {len(manifest_pages)} page(s) into collection {slug}')
    if redistribution_status != 'verified':
        print(f'pub: collection {slug} is unverified; its pages will be '
              'excluded from the public site')
    else:
        unverified_pages = [p for p in manifest_pages
                            if not page_license_verified(p)]
        if unverified_pages:
            print(f'pub: warning: {len(unverified_pages)} page(s) in {slug} '
                  'lack a verified source license and will be excluded from '
                  'the public site', file=sys.stderr)

    # Report any cross-collection collisions now that the collection is saved.
    try:
        catalog = compute_catalog(report=False)
        for col in catalog['collisions']:
            kept_col = col['kept'].get('collection')
            skipped_col = col['skipped'].get('collection')
            if kept_col != skipped_col and (kept_col == slug or skipped_col == slug):
                print(f"pub: collision {col['name']}({col['section']}): "
                      f"kept {kept_col}/{col['kept']['relpath']}, "
                      f"skipped {skipped_col}/{col['skipped']['relpath']}",
                      file=sys.stderr)
    except PubError:
        pass
    return 0


def cmd_remove(args):
    slug = safe_slug(args.collection)
    cfg = load_config()
    cols = cfg.get('collections', [])
    if not any(c.get('slug') == slug for c in cols):
        raise PubError(f'collection not found: {slug}')
    ensure_layout()
    pages_target = os.path.join(pages_dir(), slug)
    col_target = os.path.join(collections_dir(), slug)
    if (os.path.isdir(pages_target) and not os.path.islink(pages_target)
            and is_within(pages_dir(), pages_target)):
        shutil.rmtree(pages_target)
    if (os.path.isdir(col_target) and not os.path.islink(col_target)
            and is_within(collections_dir(), col_target)):
        shutil.rmtree(col_target)
    cfg['collections'] = [c for c in cols if c.get('slug') != slug]
    save_config(cfg)
    print(f'pub: removed collection {slug}')
    return 0


# ---------------------------------------------------------------------------
# Catalog and metadata
# ---------------------------------------------------------------------------

def man_url(name, section):
    seg = urllib.parse.quote(f'{name}.{section}', safe='')
    return f'/man/{seg}/'


def source_url(slug, name, section):
    seg = urllib.parse.quote(f'{name}.{section}', safe='')
    return f'/source/{slug}/{seg}.txt'


def section_url(section):
    return f'/section/{urllib.parse.quote(section, safe="")}/'


def load_manifest(slug):
    path = os.path.join(collections_dir(), slug, 'manifest.json')
    if not is_within(collections_dir(), path):
        raise PubError(f'unsafe manifest path for collection {slug}')
    if not os.path.isfile(path):
        raise PubError(f'manifest missing for collection {slug}: {path}')
    try:
        with open(path, encoding='utf-8') as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        raise PubError(f'cannot read manifest for {slug}: {exc}')
    if not isinstance(data, dict) or not isinstance(data.get('pages'), list):
        raise PubError(f'invalid manifest for collection {slug}')
    for field in ('warnings', 'collisions', 'notices', 'licenses'):
        if field in data and not isinstance(data[field], list):
            raise PubError(f'invalid manifest for collection {slug}: '
                           f'{field} must be a list')
    return data


def collection_redistribution(col, manifest):
    raw = manifest.get('redistribution')
    if not isinstance(raw, dict):
        raw = col.get('redistribution')
    if not isinstance(raw, dict):
        raw = {}
    status = str(raw.get('status', 'unverified')).strip().lower()
    if status not in ('verified', 'unverified'):
        status = 'unverified'
    summary = str(raw.get('summary', '') or '').strip()
    source_url = str(raw.get('source_url', '') or '').strip()
    return {
        'status': status,
        'summary': summary,
        'source_url': source_url,
        'verified': status == 'verified' and bool(summary),
    }


def page_license_verified(page):
    ids = page.get('license_ids')
    if not isinstance(ids, list) or not ids:
        return False
    if page.get('license_verified') is not True:
        return False
    return all(isinstance(lid, str) and
               LICENSE_INFO.get(lid, {}).get('verified') is True
               for lid in ids)


def compute_catalog(report=True):
    cfg = load_config()
    collections = cfg.get('collections', [])
    warnings = []
    manifests = []
    for col in collections:
        if not isinstance(col, dict):
            warnings.append(f'invalid collection entry skipped: {col!r}')
            continue
        slug = col.get('slug', '')
        if not isinstance(slug, str) or not slug or not SLUG_RE.match(slug):
            warnings.append(f'invalid collection entry skipped: {slug!r}')
            continue
        manifest = load_manifest(slug)
        manifests.append((col, manifest, collection_redistribution(col, manifest)))

    def col_sort_key(item):
        col, _, _ = item
        priority = col.get('priority', 100)
        try:
            priority = int(priority)
        except (TypeError, ValueError):
            priority = 100
        return (priority, col.get('slug', ''))

    manifests.sort(key=col_sort_key)

    chosen = {}
    collisions = []
    collection_entries = []
    excluded_collections = []
    excluded_pages = []
    collection_license_files = {}
    for col, manifest, redist in manifests:
        slug = col['slug']
        col_name = col.get('name', slug)
        notices = [item for item in manifest.get('notices', [])
                   if isinstance(item, dict) and
                   isinstance(item.get('text'), str)]
        license_files = []
        for item in manifest.get('licenses', []):
            if not isinstance(item, dict) or not isinstance(item.get('text'), str):
                continue
            license_files.append({
                'collection': slug,
                'collection_name': col_name,
                'filename': item.get('filename', 'LICENSE'),
                'text': item.get('text', ''),
            })
        collection_license_files[slug] = license_files
        raw_pages = manifest.get('pages', [])
        if not isinstance(raw_pages, list):
            raise PubError(f'invalid pages list in manifest for {slug}')
        pages = []
        for page in raw_pages:
            if not isinstance(page, dict):
                raise PubError(f'invalid page entry in manifest for {slug}')
            name = page.get('name')
            section = page.get('section')
            stored = page.get('stored')
            if (not isinstance(name, str) or not SAFE_NAME_RE.match(name) or
                    not isinstance(section, str) or
                    section not in SECTION_ORDER or
                    not isinstance(stored, str) or
                    stored != f'{name}.{section}'):
                raise PubError(
                    f'invalid page entry in manifest for {slug}: '
                    f'{name!r}({section!r})')
            pages.append(page)
        pages.sort(
            key=lambda p: (p['name'].lower(), p['section'],
                           p.get('relpath', '')))
        col_entry = {
            'slug': slug,
            'name': col_name,
            'source': col.get('source', manifest.get('source', '')),
            'priority': col.get('priority', manifest.get('priority', 100)),
            'imported_at': col.get('imported_at', manifest.get('imported_at', '')),
            'redistribution': redist,
            'license_usage': {},
            'imported_page_count': len(pages),
            'page_count': 0,
            'published': False,
        }
        if not redist['verified']:
            reason = ('collection redistribution not verified'
                      if redist['status'] != 'verified'
                      else 'verified collection requires a redistribution summary')
            col_entry['excluded_reason'] = reason
            collection_entries.append(col_entry)
            excluded_collections.append({
                'slug': slug,
                'name': col_name,
                'pages': len(pages),
                'reason': reason,
                'redistribution': redist,
            })
            for warn in manifest.get('warnings', []):
                warnings.append(f'{slug}: {warn}')
            continue
        for page in pages:
            name = page['name']
            section = page['section']
            stored = page['stored']
            key = (name.lower(), section)
            if not page_license_verified(page):
                excluded_pages.append({
                    'name': name,
                    'section': section,
                    'collection': slug,
                    'collection_name': col_name,
                    'relpath': page.get('relpath', ''),
                    'license_ids': page.get('license_ids', []),
                    'reason': 'source lacks a verified redistribution license',
                })
                continue
            entry = dict(page)
            entry['collection'] = slug
            entry['collection_name'] = col_name
            entry['collection_source'] = manifest.get('source', '')
            entry['collection_notices'] = notices
            entry['collection_redistribution'] = redist
            page_root = os.path.join(pages_dir(), slug)
            page_path = os.path.join(page_root, stored)
            if not is_within(page_root, page_path):
                raise PubError(f'unsafe page path for {name}({section})')
            if not os.path.isfile(page_path):
                raise PubError(
                    f'missing imported source for {name}({section}): {page_path}')
            original_rel = page.get('original_stored') or f'original/{stored}'
            source_rel = page.get('source_stored') or original_rel
            if not isinstance(original_rel, str) or not isinstance(source_rel, str):
                raise PubError(
                    f'invalid original source path for {name}({section})')
            original_path = os.path.join(page_root, original_rel)
            source_raw_path = os.path.join(page_root, source_rel)
            if (not is_within(page_root, original_path) or
                    not is_within(page_root, source_raw_path)):
                raise PubError(
                    f'unsafe original source path for {name}({section})')
            if not os.path.isfile(original_path):
                raise PubError(
                    f'missing original source for {name}({section}): '
                    f'{original_path}')
            if not os.path.isfile(source_raw_path):
                raise PubError(
                    f'missing publishable source for {name}({section}): '
                    f'{source_raw_path}')
            entry['source_path'] = page_path
            entry['original_path'] = original_path
            entry['source_raw_path'] = source_raw_path
            entry['source_original_relpath'] = original_rel
            entry['source_stored_relpath'] = source_rel
            entry['source_url'] = source_url(slug, name, section)
            if key in chosen:
                collisions.append({
                    'name': entry['name'],
                    'section': entry['section'],
                    'kept': chosen[key],
                    'skipped': entry,
                })
                continue
            chosen[key] = entry
        collection_entries.append(col_entry)
        for warn in manifest.get('warnings', []):
            warnings.append(f'{slug}: {warn}')
        for duplicate in manifest.get('collisions', []):
            if not isinstance(duplicate, dict):
                continue
            collisions.append({
                'name': duplicate.get('name', ''),
                'section': str(duplicate.get('section', '')),
                'collection': slug,
                'kept': {'collection': slug,
                         'relpath': duplicate.get('kept', '')},
                'skipped': {'collection': slug,
                            'relpath': duplicate.get('skipped', '')},
            })

    published_slugs = {page['collection'] for page in chosen.values()}
    license_entries = []
    published_collections = []
    for entry in collection_entries:
        slug = entry['slug']
        if slug not in published_slugs:
            if not entry.get('excluded_reason'):
                entry['excluded_reason'] = 'no pages with verified licenses'
            if entry['redistribution']['verified'] and entry['slug'] not in {
                    c['slug'] for c in excluded_collections}:
                excluded_collections.append({
                    'slug': slug,
                    'name': entry['name'],
                    'pages': entry.get('imported_page_count', 0),
                    'reason': entry['excluded_reason'],
                    'redistribution': entry['redistribution'],
                })
            continue
        entry['published'] = True
        for page in chosen.values():
            if page['collection'] != slug:
                continue
            entry['page_count'] += 1
            for lid in page.get('license_ids', []):
                usage = entry['license_usage']
                usage[lid] = usage.get(lid, 0) + 1
        published_collections.append(entry)
        license_entries.extend(collection_license_files.get(slug, []))

    # Build alias lookup and canonical lookup.
    by_key = {}
    by_alias = {}
    alias_collisions = []
    for key, page in chosen.items():
        by_key[key] = page
    for page in sorted(chosen.values(),
                       key=lambda p: (p['collection'], p['name'].lower(),
                                      p['section'])):
        for alias in page.get('aliases', []):
            if not alias or not SAFE_NAME_RE.match(alias):
                continue
            akey = (alias.lower(), page['section'])
            if akey == (page['name'].lower(), page['section']):
                continue
            if akey in by_key:
                continue
            if akey in by_alias and by_alias[akey] is not page:
                alias_collisions.append((alias, page['section']))
                continue
            by_alias[akey] = page

    def resolve(name, section):
        return by_key.get((name.lower(), str(section).lower())) or \
               by_alias.get((name.lower(), str(section).lower()))

    # Assign URLs, prev/next and related pages.
    pages = sorted(
        chosen.values(),
        key=lambda p: (SECTION_ORDER.index(p['section'])
                       if p['section'] in SECTION_ORDER else 99,
                       p['name'].lower(), p['name'], p['section']))
    sections = {}
    for page in pages:
        page['url'] = man_url(page['name'], page['section'])
        page['section_url'] = section_url(page['section'])
        sections.setdefault(page['section'], []).append(page)

    for sec, group in sections.items():
        for i, page in enumerate(group):
            page['prev'] = None
            page['next'] = None
            if i > 0:
                pr = group[i - 1]
                page['prev'] = {'name': pr['name'], 'section': pr['section'],
                                'url': pr['url']}
            if i + 1 < len(group):
                nx = group[i + 1]
                page['next'] = {'name': nx['name'], 'section': nx['section'],
                                'url': nx['url']}
            related = []
            seen_rel = set()
            for xr in page.get('references', []):
                target = resolve(xr.get('name', ''), xr.get('section', ''))
                if not target:
                    continue
                if target is page:
                    continue
                tk = (target['name'].lower(), target['section'])
                if tk in seen_rel:
                    continue
                seen_rel.add(tk)
                related.append({'name': target['name'],
                                'section': target['section'],
                                'url': target['url']})
            page['related'] = related

    if report:
        for col in collisions:
            print(f"pub: collision {col['name']}({col['section']}): "
                  f"kept {col['kept']['collection']}/{col['kept']['relpath']}, "
                  f"skipped {col['skipped']['collection']}/{col['skipped']['relpath']}",
                  file=sys.stderr)
        for alias, sec in sorted(set(alias_collisions)):
            print(f'pub: warning: alias collision: {alias}({sec})',
                  file=sys.stderr)
        for entry in excluded_collections:
            print(f"pub: collection excluded from public output: "
                  f"{entry['slug']}: {entry['reason']}", file=sys.stderr)
        for page in excluded_pages:
            print(f"pub: page excluded from public output: "
                  f"{page['name']}({page['section']}) in {page['collection']}: "
                  f"{page['reason']}", file=sys.stderr)
    return {
        'collections': collection_entries,
        'published_collections': published_collections,
        'excluded_collections': excluded_collections,
        'excluded_pages': excluded_pages,
        'pages': pages,
        'sections': sections,
        'by_key': by_key,
        'by_alias': by_alias,
        'collisions': collisions,
        'alias_collisions': sorted(set(alias_collisions)),
        'warnings': warnings,
        'resolve': resolve,
        'licenses': license_entries,
        'generated_at': datetime.datetime.now(
            datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),
    }


def public_page_record(page):
    return {
        'name': page['name'],
        'section': page['section'],
        'title': page.get('title', ''),
        'description': page.get('description', ''),
        'aliases': page.get('aliases', []),
        'format': page.get('format', ''),
        'date': page.get('date', ''),
        'os': page.get('os', ''),
        'manual': page.get('manual', ''),
        'collection': page.get('collection', ''),
        'collection_name': page.get('collection_name', ''),
        'source_file': page.get('source_file', ''),
        'source_relpath': page.get('relpath', ''),
        'source_url': page.get('source_url', ''),
        'original_relpath': page.get('source_original_relpath', ''),
        'compressed': page.get('compressed'),
        'symlink': bool(page.get('symlink')),
        'redirect_to': page.get('redirect_to'),
        'source_notice': page.get('source_notice', ''),
        'license_ids': page.get('license_ids', []),
        'license_verified': bool(page.get('license_verified')),
        'headers': page.get('headers', []),
        'types': page.get('types', []),
        'constants': page.get('constants', []),
        'functions': page.get('functions', []),
        'references': page.get('references', []),
        'updated': page.get('updated', ''),
        'sha256': page.get('sha256', ''),
        'lint': page.get('lint', []),
        'url': page['url'],
        'prev': page.get('prev'),
        'next': page.get('next'),
        'related': page.get('related', []),
    }


# ---------------------------------------------------------------------------
# HTML generation
# ---------------------------------------------------------------------------

SITE_CSS = """\
* { box-sizing: border-box; }
html { background: #fff; color: #111; }
body {
  max-width: 58rem;
  margin: 1rem auto;
  padding: 0 1rem 2rem;
  font-family: ui-monospace, monospace;
  font-size: 16px;
  line-height: 1.45;
}
a { color: #111; }
header, footer { margin: 0.8rem 0; }
header a, footer a { margin-right: 0.9rem; }
main { margin: 1.5rem 0; }
h1, h2, h3 { font-size: 1.1rem; margin: 1.2rem 0 0.4rem; }
ul { padding-left: 1.4rem; }
li { margin: 0.15rem 0; }
.meta, .page-meta, .crumb, .nav, .related, .desc, .description {
  margin: 0.4rem 0;
  font-size: 0.9rem;
}
.page-meta span { margin-right: 0.9rem; }
.manpage { margin-top: 1.2rem; }
.manpage h1.Sh { font-size: 1rem; margin-top: 1.2rem; }
.manpage h1.Sh a { text-decoration: none; }
.manpage p.Pp { margin: 0.6rem 0; }
.manpage pre { overflow-x: auto; white-space: pre-wrap; }
.manpage table { border-collapse: collapse; max-width: 100%; }
.manpage td, .manpage th {
  padding: 0.1rem 0.6rem 0.1rem 0;
  text-align: left;
  vertical-align: top;
}
.notice {
  margin: 1.5rem 0 0;
  padding-top: 0.5rem;
  border-top: 1px solid #111;
  white-space: pre-wrap;
  font-size: 0.85rem;
}
.search-form input, .search-form select, .search-form button {
  font: inherit;
  max-width: 100%;
}
.site-header { border-bottom: 1px solid #111; padding-bottom: 0.5rem; }
.site-footer { border-top: 1px solid #111; padding-top: 0.5rem; }
@media (max-width: 40rem) {
  body { margin: 0.5rem auto; padding: 0 0.7rem 1.5rem; }
  .page-meta span { display: block; margin: 0; }
}
"""

SEARCH_JS = """\
(function () {
  var form = document.getElementById('search-form');
  var input = document.getElementById('q');
  var select = document.getElementById('section');
  var results = document.getElementById('results');
  var data = null;

  function esc(s) { return String(s == null ? '' : s); }

  function load() {
    if (data) return Promise.resolve(data);
    return fetch('/search/index.json').then(function (r) {
      if (!r.ok) throw new Error('search index unavailable');
      return r.json();
    }).then(function (d) { data = d; return d; });
  }

  function renderEntries(entries, query) {
    results.textContent = '';
    if (!query) return;
    if (!entries.length) {
      var none = document.createElement('div');
      none.textContent = 'No matching manual pages.';
      results.appendChild(none);
      return;
    }
    var count = document.createElement('div');
    count.className = 'meta';
    count.textContent = entries.length + ' result(s)';
    results.appendChild(count);
    entries.slice(0, 500).forEach(function (e) {
      var box = document.createElement('div');
      box.className = 'search-result';
      var link = document.createElement('a');
      link.href = e.url;
      link.textContent = e.name + '(' + e.section + ')';
      box.appendChild(link);
      if (e.description) {
        box.appendChild(document.createTextNode(' - ' + e.description));
      }
      var meta = document.createElement('div');
      meta.className = 'meta';
      var bits = [];
      if (e.format) bits.push(e.format);
      if (e.collection_name) bits.push(e.collection_name);
      if (e.headers && e.headers.length) bits.push('include ' + e.headers.join(' '));
      if (e.aliases && e.aliases.length > 1) bits.push('aliases: ' + e.aliases.join(', '));
      meta.textContent = bits.join(' | ');
      box.appendChild(meta);
      results.appendChild(box);
    });
  }

  function filter(entries, query, section) {
    var tokens = query.toLowerCase().split(/\\s+/).filter(Boolean);
    return entries.filter(function (e) {
      if (section && String(e.section) !== section) return false;
      var hay = [
        e.name, e.section, e.title, e.description, e.manual,
        (e.aliases || []).join(' '),
        (e.headers || []).join(' '),
        (e.types || []).join(' '),
        (e.constants || []).join(' '),
        (e.functions || []).join(' ')
      ].join(' ').toLowerCase();
      return tokens.every(function (t) { return hay.indexOf(t) !== -1; });
    });
  }

  function run() {
    var q = (input.value || '').trim();
    var sec = select.value || '';
    if (q) {
      var url = '?q=' + encodeURIComponent(q);
      if (sec) url += '&section=' + encodeURIComponent(sec);
      window.history.replaceState(null, '', url);
    }
    load().then(function (entries) {
      renderEntries(filter(entries, q, sec), q);
    }).catch(function () {
      results.textContent = 'Search index unavailable. Run pub build.';
    });
  }

  var params = new URLSearchParams(window.location.search);
  input.value = params.get('q') || '';
  var secParam = params.get('section') || '';
  if (secParam) select.value = secParam;
  form.addEventListener('submit', function (ev) {
    ev.preventDefault();
    run();
  });
  if (input.value) run();
})();
"""


def e(value):
    return html.escape('' if value is None else str(value), quote=True)


def href_attr(url):
    return html.escape(url, quote=True)


def base_page(title, body, breadcrumb='', head_extra=''):
    return (
        '<!doctype html>\n'
        '<html lang="en">\n'
        '<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'<title>{e(title)}</title>\n'
        '<link rel="stylesheet" href="/static/pub.css">\n'
        + head_extra +
        '</head>\n'
        '<body>\n'
        '<header class="site-header">'
        '<a href="/">pub</a> '
        '<a href="/sections/">sections</a> '
        '<a href="/search/">search</a> '
        '<a href="/licenses/">licenses</a>'
        '</header>\n'
        '<main>\n'
        + (f'<div class="crumb">{breadcrumb}</div>\n' if breadcrumb else '')
        + body +
        '\n</main>\n'
        '<footer class="site-footer">'
        '<a href="/">pub</a> UNIX manual page archive'
        '</footer>\n'
        '</body>\n'
        '</html>\n'
    )


def page_title(page):
    return f"{page['name']}({page['section']})"


def linkify_xr(html_fragment, catalog):
    xr_re = re.compile(r'<a class="Xr"(?:\s[^>]*)?>(.*?)</a>', re.S)

    def repl(match):
        inner = match.group(1)
        text = re.sub(r'<[^>]+>', '', inner)
        text = html.unescape(text).strip()
        parsed = re.match(r'^(.+?)\s*\(([^()]+)\)$', text)
        if not parsed:
            return f'<span class="Xr">{inner}</span>'
        name, sec = parsed.group(1).strip(), parsed.group(2).strip()
        target = catalog['resolve'](name, sec)
        if target:
            return (f'<a class="Xr" href="{href_attr(target["url"])}">'
                    f'{inner}</a>')
        return f'<span class="Xr">{inner}</span>'

    rewritten = xr_re.sub(repl, html_fragment)

    # Traditional man(7) pages commonly write references as .BR name (sec),
    # which mandoc renders as <b>name</b>(sec).  Link those too when the
    # target is local; otherwise preserve the text without a fake link.
    man_xr_re = re.compile(r'<b>([^<]+)</b>\(([^()<]+)\)')

    def man_repl(match):
        name = html.unescape(match.group(1)).strip()
        sec = html.unescape(match.group(2)).strip()
        inner = f'<b>{match.group(1)}</b>({match.group(2)})'
        target = catalog['resolve'](name, sec)
        if target:
            return (f'<a class="Xr" href="{href_attr(target["url"])}">'
                    f'{inner}</a>')
        return f'<span class="Xr">{inner}</span>'

    return man_xr_re.sub(man_repl, rewritten)


def nav_breadcrumb(items):
    parts = []
    for label, href in items:
        if href:
            parts.append(f'<a href="{href_attr(href)}">{e(label)}</a>')
        else:
            parts.append(e(label))
    return ' / '.join(parts)


def section_title(section):
    name = SECTION_NAMES.get(section, 'Manual pages')
    return f'Section {section} - {name}'


def write_site_file(site_root, relpath, content):
    path = os.path.join(site_root, relpath)
    if not is_within(site_root, path):
        raise PubError(f'unsafe output path: {relpath}')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(content)


def gen_homepage(catalog):
    sections = [s for s in SECTION_ORDER if s in catalog['sections']]
    body = ['<h1>pub</h1>\n']
    body.append('<div class="desc">UNIX manual pages</div>\n')
    body.append(
        '<form class="search-form" action="/search/" method="get">'
        '<input type="search" name="q" placeholder="search manual pages"> '
        '<button type="submit">search</button></form>\n')
    body.append('<h2>Sections</h2>\n')
    if sections:
        body.append('<ul class="section-list">\n')
        for sec in sections:
            count = len(catalog['sections'][sec])
            body.append(
                f'<li><a href="{href_attr(section_url(sec))}">'
                f'{e(section_title(sec))}</a> ({count})</li>\n')
        body.append('</ul>\n')
    else:
        body.append('<div>No manual pages imported.</div>\n')
    return base_page('pub - UNIX manual pages', ''.join(body))


def gen_sections_page(catalog):
    sections = [s for s in SECTION_ORDER if s in catalog['sections']]
    body = ['<h1>Sections</h1>\n']
    if sections:
        body.append('<ul class="section-list">\n')
        for sec in sections:
            count = len(catalog['sections'][sec])
            body.append(
                f'<li><a href="{href_attr(section_url(sec))}">'
                f'{e(section_title(sec))}</a> ({count})</li>\n')
        body.append('</ul>\n')
    else:
        body.append('<div>No manual pages imported.</div>\n')
    return base_page('Sections - pub', ''.join(body))


def gen_section_page(catalog, sec):
    pages = catalog['sections'][sec]
    body = [f'<h1>{e(section_title(sec))}</h1>\n']
    body.append(f'<div class="desc">{len(pages)} page(s)</div>\n')
    body.append('<ul class="man-list">\n')
    for page in pages:
        desc = page.get('description', '')
        body.append(
            f'<li><a href="{href_attr(page["url"])}">{e(page_title(page))}</a>'
            + (f' - {e(desc)}' if desc else '') + '</li>\n')
    body.append('</ul>\n')
    body.append('<div class="nav"><a href="/sections/">all sections</a></div>\n')
    crumb = nav_breadcrumb([('pub', '/'), ('sections', '/sections/'),
                            (section_title(sec), None)])
    return base_page(f'{section_title(sec)} - pub', ''.join(body), crumb)


def gen_man_page(catalog, page, mandoc_fragment):
    fragment = linkify_xr(mandoc_fragment, catalog)
    # The mandoc page header/footer repeat information shown below in plain
    # text; keep the page body without those two layout tables.
    fragment = re.sub(r'<table class="(?:head|foot)">.*?</table>\s*', '',
                      fragment, flags=re.S)
    desc = page.get('description', '')
    collection_name = page.get('collection_name', page.get('collection', ''))
    source_file = page.get('source_file', '')
    date = page.get('date', '')
    os_name = page.get('os', '')
    head_extra = [
        f'<meta name="description" content="{e(desc)}">\n',
        f'<meta name="pub:name" content="{e(page["name"])}">\n',
        f'<meta name="pub:title" content="{e(page.get("title", ""))}">\n',
        f'<meta name="pub:section" content="{e(page["section"])}">\n',
        f'<meta name="pub:description" content="{e(desc)}">\n',
        f'<meta name="pub:collection" content="{e(collection_name)}">\n',
        f'<meta name="pub:original-filename" content="{e(source_file)}">\n',
        f'<meta name="pub:date" content="{e(date)}">\n',
        f'<meta name="pub:os" content="{e(os_name)}">\n',
        f'<link rel="canonical" href="{href_attr(page["url"])}">\n',
    ]
    body = []
    body.append(f'<h1>{e(page_title(page))}</h1>\n')
    if desc:
        body.append(f'<div class="description">{e(desc)}</div>\n')
    meta_bits = []
    meta_bits.append(f'<span>name: {e(page["name"])}</span>')
    meta_bits.append(f'<span>title: {e(page.get("title", ""))}</span>')
    meta_bits.append(f'<span>section: {e(page["section"])}</span>')
    meta_bits.append(f'<span>collection: {e(collection_name)}</span>')
    meta_bits.append(f'<span>source: {e(page.get("relpath", ""))}</span>')
    if page.get('source_url'):
        meta_bits.append(
            f'<span>original source: <a href="{href_attr(page["source_url"])}">'
            f'nroff file</a></span>')
    if page.get('license_ids'):
        license_links = []
        for lid in page['license_ids']:
            label = LICENSE_INFO.get(lid, {}).get('name', lid)
            license_links.append(
                f'<a href="/licenses/#{license_anchor(lid)}">{e(label)}</a>')
        meta_bits.append('<span>license: ' + ', '.join(license_links) + '</span>')
    meta_bits.append(f'<span>file: {e(source_file)}</span>')
    if date:
        meta_bits.append(f'<span>date: {e(date)}</span>')
    if os_name:
        meta_bits.append(f'<span>os: {e(os_name)}</span>')
    if page.get('updated'):
        meta_bits.append(f'<span>updated: {e(page["updated"])}</span>')
    body.append('<div class="page-meta">' + ''.join(meta_bits) + '</div>\n')
    aliases = [a for a in page.get('aliases', [])
               if a.lower() != page['name'].lower()]
    if aliases:
        body.append(f'<div class="page-meta"><span>aliases: {e(", ".join(aliases))}</span></div>\n')
    body.append(f'<article class="manpage">{fragment}</article>\n')
    if page.get('source_notice'):
        body.append('<pre class="notice">' + e(page['source_notice']) + '</pre>\n')
    for notice in page.get('collection_notices', []):
        body.append('<pre class="notice">' + e(notice.get('text', '')) + '</pre>\n')

    nav = []
    prev = page.get('prev')
    nxt = page.get('next')
    if prev:
        nav.append(f'<a href="{href_attr(prev["url"])}">&larr; '
                   f'{e(prev["name"])}({e(prev["section"])})</a>')
    else:
        nav.append('<span>no previous page</span>')
    nav.append(f'<a href="{href_attr(page["section_url"])}">'
               f'{e(section_title(page["section"]))}</a>')
    if nxt:
        nav.append(f'<a href="{href_attr(nxt["url"])}">'
                   f'{e(nxt["name"])}({e(nxt["section"])}) &rarr;</a>')
    else:
        nav.append('<span>no next page</span>')
    body.append('<nav class="page-nav">' + ' '.join(nav) + '</nav>\n')

    if page.get('related'):
        rel = []
        for item in page['related']:
            rel.append(f'<li><a href="{href_attr(item["url"])}">'
                       f'{e(item["name"])}({e(item["section"])})</a></li>')
        body.append('<div class="related">Related pages<ul>' +
                    ''.join(rel) + '</ul></div>\n')

    crumb = nav_breadcrumb([
        ('pub', '/'), ('sections', '/sections/'),
        (f'Section {page["section"]}', page['section_url']),
        (page_title(page), None),
    ])
    return base_page(f'{page_title(page)} - pub', ''.join(body), crumb,
                     ''.join(head_extra))


def gen_alias_page(catalog, alias, section, target):
    target_url = target['url']
    body = [
        f'<h1>{e(alias)}({e(section)})</h1>\n',
        f'<div class="description">Alias for '
        f'<a href="{href_attr(target_url)}">'
        f'{e(target["name"])}({e(target["section"])})</a>.</div>\n',
        f'<div class="page-meta"><a href="{href_attr(target_url)}">'
        f'Go to {e(target["name"])}({e(target["section"])})</a></div>\n',
    ]
    crumb = nav_breadcrumb([
        ('pub', '/'), ('sections', '/sections/'),
        (f'Section {section}', section_url(section)),
        (f'{alias}({section})', None),
    ])
    head_extra = (f'<meta http-equiv="refresh" content="0; url={href_attr(target_url)}">\n'
                  f'<link rel="canonical" href="{href_attr(target_url)}">\n')
    return base_page(f'{alias}({section}) - pub', ''.join(body), crumb,
                     head_extra), ''


def gen_licenses_page(catalog):
    entries = catalog.get('licenses', [])
    published = catalog.get('published_collections', [])
    excluded_collections = catalog.get('excluded_collections', [])
    excluded_pages = catalog.get('excluded_pages', [])
    body = [
        '<h1>Licenses</h1>\n',
        '<div class="desc">Redistribution status, license terms, and full '
        'license texts for published manual pages.</div>\n',
    ]

    if published:
        body.append('<h2>Published collections</h2>\n')
        for col in published:
            redist = col.get('redistribution', {})
            body.append(
                f'<h3>{e(col.get("name", ""))} '
                f'({e(col.get("slug", ""))})</h3>\n')
            body.append(
                '<div class="page-meta">'
                f'<span>redistribution: {e(redist.get("status", "unverified"))}</span>'
                f'<span>published pages: {e(col.get("page_count", 0))}</span>'
                + (f'<span>imported pages: {e(col.get("imported_page_count", 0))}</span>'
                   if col.get('imported_page_count') is not None else '')
                + '</div>\n')
            if redist.get('summary'):
                body.append(f'<div>{e(redist["summary"])}</div>\n')
            if redist.get('source_url'):
                body.append(
                    f'<div>Source archive: <code>{e(redist["source_url"])}</code></div>\n')
            skipped = sum(
                1 for page in excluded_pages
                if page.get('collection') == col.get('slug'))
            if skipped:
                body.append(
                    f'<div>{skipped} imported page(s) from this collection '
                    'are excluded because their individual source license '
                    'is not verified.</div>\n')

    usage = {}
    for col in published:
        for lid, count in col.get('license_usage', {}).items():
            usage.setdefault(lid, []).append((col, count))
    if usage:
        body.append('<h2>License terms</h2>\n')
        for lid in sorted(usage):
            info = LICENSE_INFO.get(lid, {})
            body.append(
                f'<h3 id="{e(license_anchor(lid))}">{e(lid)}</h3>\n')
            name = info.get('name')
            if name:
                body.append(f'<div class="desc">{e(name)}</div>\n')
            status = 'verified for redistribution' if info.get('verified') else 'not verified'
            body.append(f'<div>Status: {e(status)}</div>\n')
            if info.get('permission'):
                body.append(f'<div>Permission: {e(info["permission"])}</div>\n')
            if info.get('conditions'):
                body.append(f'<div>Conditions: {e(info["conditions"])}</div>\n')
            used_by = ', '.join(
                f'{col.get("name", "")} ({count} page(s))'
                for col, count in usage[lid])
            body.append(f'<div>Used by: {e(used_by)}</div>\n')
            if lid in EXTRA_LICENSE_TEXTS:
                body.append(
                    '<div>License text (standard SPDX text; the upstream '
                    'tarball omits a separate license file for this '
                    'identifier):</div>\n')
                body.append('<pre class="notice">' +
                            e(EXTRA_LICENSE_TEXTS[lid]) + '</pre>\n')
            elif lid in LEGACY_INLINE_LICENSES:
                body.append(
                    '<div>Full notice: preserved verbatim in each page\'s '
                    'source header and original nroff source file; no '
                    'separate license file is distributed upstream.</div>\n')

    if entries:
        body.append('<h2>Full license texts</h2>\n')
        current = None
        for item in entries:
            key = (item.get('collection', ''), item.get('collection_name', ''))
            if key != current:
                current = key
                body.append(f'<h2>{e(item.get("collection_name", ""))}</h2>\n')
            filename = item.get('filename', 'License')
            anchor = license_anchor(
                f'{item.get("collection", "")}-{key[0]}-{filename}')
            body.append(
                f'<h3 id="{e(anchor)}">{e(filename)}</h3>\n')
            body.append('<pre class="notice">' +
                        e(item.get('text', '')) + '</pre>\n')

    if excluded_collections:
        body.append('<h2>Excluded collections</h2>\n')
        body.append(
            '<div class="desc">These imported collections are retained '
            'locally in PUB_DATA but are not published because the '
            'collection redistribution permission has not been verified. '
            'No pages from them appear on this site.</div>\n')
        body.append('<ul>\n')
        for col in excluded_collections:
            redist = col.get('redistribution', {})
            reason = col.get('reason') or 'redistribution not verified'
            summary = (redist.get('summary') or
                       'No verified redistribution permission.')
            text = (f'<strong>{e(col.get("name", ""))}</strong> '
                    f'({e(col.get("slug", ""))}) - '
                    f'{e(col.get("pages", 0))} imported page(s) excluded. '
                    f'Reason: {e(reason)}. {e(summary)}')
            if redist.get('source_url'):
                text += f' Source archive: <code>{e(redist["source_url"])}</code>.'
            body.append(f'<li>{text}</li>\n')
        body.append('</ul>\n')

    if not entries and not usage and not excluded_collections:
        body.append('<div>No license texts recorded.</div>\n')
    crumb = nav_breadcrumb([('pub', '/'), ('licenses', None)])
    return base_page('Licenses - pub', ''.join(body), crumb)


def gen_search_page(catalog):
    sections = [s for s in SECTION_ORDER if s in catalog['sections']]
    opts = ['<option value="">all sections</option>']
    for sec in sections:
        opts.append(f'<option value="{e(sec)}">{e(section_title(sec))}</option>')
    body = [
        '<h1>Search</h1>\n',
        '<form class="search-form" id="search-form" action="/search/" method="get">\n',
        '<input type="search" id="q" name="q" placeholder="name, description, header..." autocomplete="off" autofocus>\n',
        '<select id="section" name="section">\n' + ''.join(opts) + '</select>\n',
        '<button type="submit">search</button>\n',
        '</form>\n',
        '<div id="results"><noscript>Search needs JavaScript. '
        'Use the CLI: pub search &lt;query&gt; or pub whatis &lt;name&gt;.</noscript></div>\n',
    ]
    crumb = nav_breadcrumb([('pub', '/'), ('search', None)])
    head_extra = '<script src="/search/search.js" defer></script>\n'
    page = base_page('Search - pub', ''.join(body), crumb, head_extra)
    return page, ''


def public_search_index(catalog):
    entries = []
    for page in catalog['pages']:
        entries.append({
            'name': page['name'],
            'section': page['section'],
            'title': page.get('title', ''),
            'description': page.get('description', ''),
            'manual': page.get('manual', ''),
            'aliases': page.get('aliases', []),
            'format': page.get('format', ''),
            'collection': page.get('collection', ''),
            'collection_name': page.get('collection_name', ''),
            'headers': page.get('headers', []),
            'types': page.get('types', []),
            'constants': page.get('constants', []),
            'functions': page.get('functions', []),
            'url': page['url'],
        })
    return entries


def internal_metadata(catalog):
    return {
        'generated_at': catalog['generated_at'],
        'collections': [
            {
                'slug': c.get('slug', ''),
                'name': c.get('name', c.get('slug', '')),
                'source': c.get('source', ''),
                'priority': c.get('priority', 100),
                'imported_at': c.get('imported_at', ''),
                'redistribution': c.get('redistribution', {}),
                'published': bool(c.get('published')),
                'page_count': c.get('page_count', 0),
                'imported_page_count': c.get('imported_page_count', 0),
                'excluded_reason': c.get('excluded_reason', ''),
                'license_usage': c.get('license_usage', {}),
            }
            for c in catalog['collections']
        ],
        'excluded_collections': catalog.get('excluded_collections', []),
        'excluded_pages': catalog.get('excluded_pages', []),
        'pages': [public_page_record(p) for p in catalog['pages']],
        'collisions': [
            {
                'name': c['name'],
                'section': c['section'],
                'kept': f"{c['kept']['collection']}/{c['kept']['relpath']}",
                'skipped': f"{c['skipped']['collection']}/{c['skipped']['relpath']}",
            }
            for c in catalog['collisions']
        ],
        'alias_collisions': [
            {'name': n, 'section': s} for n, s in catalog['alias_collisions']
        ],
        'warnings': catalog['warnings'],
    }


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def swap_site(staging, final):
    parent = os.path.dirname(final) or '.'
    os.makedirs(parent, exist_ok=True)
    old = None
    if os.path.lexists(final):
        old = final + '.old.' + str(os.getpid())
        if os.path.lexists(old):
            if os.path.isdir(old) and not os.path.islink(old):
                shutil.rmtree(old)
            else:
                os.unlink(old)
        os.rename(final, old)
    try:
        os.rename(staging, final)
    except Exception:
        if old and os.path.lexists(old):
            os.rename(old, final)
        raise
    if old:
        if os.path.isdir(old) and not os.path.islink(old):
            shutil.rmtree(old, ignore_errors=True)
        else:
            try:
                os.unlink(old)
            except OSError:
                pass


def cmd_build(args=None):
    if shutil.which(mandoc_bin()) is None and not os.path.isfile(mandoc_bin()):
        raise PubError(f'mandoc not found: {mandoc_bin()} (install mandoc)')
    ensure_layout()
    catalog = compute_catalog(report=True)

    final_site = site_dir()
    parent = os.path.dirname(final_site) or '.'
    os.makedirs(parent, exist_ok=True)
    staging = tempfile.mkdtemp(prefix='.' + os.path.basename(final_site) + '.build.',
                               dir=parent)
    try:
        os.makedirs(os.path.join(staging, 'static'), exist_ok=True)
        write_site_file(staging, 'static/pub.css', SITE_CSS)
        write_site_file(staging, 'index.html', gen_homepage(catalog))
        write_site_file(staging, 'sections/index.html', gen_sections_page(catalog))

        for sec in catalog['sections']:
            write_site_file(
                staging, f'section/{urllib.parse.quote(sec, safe="")}/index.html',
                gen_section_page(catalog, sec))

        # Render canonical manual pages.  Revalidate each managed source so a
        # corrupted data file fails the build instead of publishing garbage.
        for page in catalog['pages']:
            try:
                data = read_bytes(page['source_path'], None)
                text, _ = decode_manual_bytes(data)
                parse_manual_text(text, page['name'], page['section'])
                errors, lint_lines, bad_rc = mandoc_lint(
                    path=page['source_path'])
                if bad_rc or errors:
                    detail = '; '.join(errors or lint_lines[:2]) or 'lint failed'
                    raise InvalidManual(detail)
                fragment = mandoc_html(path=page['source_path'])
                raw_source, _ = decode_manual_bytes(
                    read_bytes(page['source_raw_path'], None))
                notice = page.get('source_notice', '')
                for notice_line in notice.splitlines():
                    if notice_line.strip() and notice_line not in raw_source:
                        raise InvalidManual(
                            'original source is missing a preserved license notice')
                raw_license = detect_license_ids(
                    raw_source, extract_source_notice(raw_source))
                if not license_is_verified(raw_license):
                    raise InvalidManual(
                        'original source no longer carries a verified license header')
            except (PubError, InvalidManual) as exc:
                raise PubError(f"{page_title(page)}: {exc}")
            out = gen_man_page(catalog, page, fragment)
            # URL segment is percent-encoded; the on-disk name stays plain and
            # characters allowed in manual names are safe as path components.
            write_site_file(staging, f'man/{page["name"]}.{page["section"]}/index.html', out)
            source_rel = (f'source/{page["collection"]}/'
                          f'{page["name"]}.{page["section"]}.txt')
            write_site_file(staging, source_rel, raw_source)

        # Alias routes (only where the alias does not shadow a canonical page).
        for (alias, sec), target in sorted(catalog['by_alias'].items()):
            if (alias, sec) in catalog['by_key']:
                continue
            if not SAFE_NAME_RE.match(alias):
                continue
            html_page, _ = gen_alias_page(catalog, alias, sec, target)
            write_site_file(staging, f'man/{alias}.{sec}/index.html', html_page)

        search_page, _ = gen_search_page(catalog)
        write_site_file(staging, 'search/index.html', search_page)
        write_site_file(staging, 'search/search.js', SEARCH_JS)
        write_site_file(staging, 'search/index.json',
                        json.dumps(public_search_index(catalog),
                                   ensure_ascii=False, separators=(',', ':')) + '\n')
        write_site_file(staging, 'licenses/index.html',
                        gen_licenses_page(catalog))

        # Static error pages from www/, or small built-in fallbacks.
        scripts_dir = os.path.dirname(os.path.realpath(__file__))
        www_dir = os.path.join(os.path.dirname(scripts_dir), 'www')
        for name in ('404.html', '50x.html'):
            src = os.path.join(www_dir, name)
            if os.path.isfile(src):
                with open(src, encoding='utf-8') as fh:
                    write_site_file(staging, name, fh.read())
            else:
                write_site_file(staging, name, base_page(
                    'pub - error', '<h1>Error</h1>\n<div>The requested page was not found.</div>\n'))

        metadata = internal_metadata(catalog)
        metadata_path = os.path.join(metadata_dir(), 'index.json')
        # Write internal metadata atomically once the full staged site is
        # ready; if this fails, the previous live site is still untouched.
        atomic_write(metadata_path, json.dumps(metadata, indent=2) + '\n')
        swap_site(staging, final_site)
        staging = None
    except Exception:
        if staging and os.path.isdir(staging):
            shutil.rmtree(staging, ignore_errors=True)
        raise

    print(f'pub: built {len(catalog["pages"])} page(s) -> {final_site}')
    return 0


# ---------------------------------------------------------------------------
# Search, whatis, check, status, list, new
# ---------------------------------------------------------------------------

def catalog_from_metadata_or_live():
    meta_path = os.path.join(metadata_dir(), 'index.json')
    # Build a light live catalog so search works after import too.
    return compute_catalog(report=False)


def search_pages(catalog, query, section=None):
    tokens = [t for t in query.lower().split() if t]
    if not tokens:
        return []
    sec = str(section).lower() if section else None
    out = []
    for page in catalog['pages']:
        if sec and page['section'] != sec:
            continue
        hay = ' '.join([
            page.get('name', ''), page.get('section', ''),
            page.get('title', ''), page.get('description', ''),
            page.get('manual', ''),
            ' '.join(page.get('aliases', [])),
            ' '.join(page.get('headers', [])),
            ' '.join(page.get('types', [])),
            ' '.join(page.get('constants', [])),
            ' '.join(page.get('functions', [])),
        ]).lower()
        if all(tok in hay for tok in tokens):
            out.append(page)
    out.sort(key=lambda p: (p['name'].lower(), p['section']))
    return out


def whatis_pages(catalog, name, section=None):
    query = name.strip()
    qsec = section
    m = re.match(r'^(.+)\(([^()]+)\)$', query)
    if m:
        query = m.group(1)
        if qsec is None:
            qsec = m.group(2)
    qsec = str(qsec).lower() if qsec is not None else None
    matches = []
    seen = set()
    qlow = query.lower()
    for page in catalog['pages']:
        if qsec and page['section'] != qsec:
            continue
        names = [page['name']] + list(page.get('aliases', []))
        display = None
        for n in names:
            if n.lower() == qlow:
                display = n
                break
        if display is None:
            continue
        key = (page['name'].lower(), page['section'])
        if key in seen:
            continue
        seen.add(key)
        matches.append((display, page))
    matches.sort(key=lambda item: (item[1]['name'].lower(), item[1]['section']))
    return matches


def cmd_search(args):
    query = ' '.join(args.query).strip()
    if not query:
        raise PubError('search requires a query')
    catalog = catalog_from_metadata_or_live()
    matches = search_pages(catalog, query, args.section)
    if not matches:
        print('pub: no matches', file=sys.stderr)
        return 1
    for page in matches:
        desc = page.get('description', '')
        line = f"{page['name']}({page['section']})"
        if desc:
            line += f' - {desc}'
        print(line)
    return 0


def cmd_whatis(args):
    catalog = catalog_from_metadata_or_live()
    matches = whatis_pages(catalog, args.name, args.section)
    if not matches:
        print(f'pub: {args.name}: no manual page found', file=sys.stderr)
        return 1
    for display, page in matches:
        desc = page.get('description', '')
        line = f'{display}({page["section"]})'
        if desc:
            line += f' - {desc}'
        print(line)
    return 0


def check_source_file(path):
    if not os.path.exists(path):
        raise PubError(f'file not found: {path}')
    real = os.path.realpath(path)
    if not os.path.isfile(real):
        raise PubError(f'not a file: {path}')
    filename = os.path.basename(real)
    parsed = parse_man_filename(filename)
    if parsed is None:
        raise PubError(f'not a recognized manual filename: {filename}')
    fname, fsection, comp = parsed
    data = read_bytes(real, comp)
    text, _ = decode_manual_bytes(data)
    meta = parse_manual_text(text, fname, fsection)
    errors, lint_lines, bad_rc = mandoc_lint(text=text)
    mandoc_html(text=text)
    if bad_rc or errors:
        detail = '; '.join(errors or lint_lines[:3]) or 'mandoc lint failed'
        raise InvalidManual(detail)
    return meta, lint_lines


def cmd_check(args):
    if args.files:
        ok = True
        for f in args.files:
            try:
                meta, lint_lines = check_source_file(f)
                print(f'{f}: ok ({meta["format"]})')
                for line in lint_lines:
                    if 'WARNING:' in line or 'STYLE:' in line:
                        print(f'  {line}')
            except (PubError, InvalidManual) as exc:
                print(f'{f}: error: {exc}', file=sys.stderr)
                ok = False
        return 0 if ok else 1

    catalog = compute_catalog(report=True)
    errors = 0
    warnings = 0
    for page in catalog['pages']:
        try:
            check_source_file(page['source_path'])
        except (PubError, InvalidManual) as exc:
            print(f"{page_title(page)}: error: {exc}", file=sys.stderr)
            errors += 1
    for warn in catalog['warnings']:
        print(f'warning: {warn}')
        warnings += 1
    collisions = len(catalog['collisions'])
    alias_collisions = len(catalog['alias_collisions'])
    if collisions:
        print(f"{collisions} collision(s) reported")
    for alias, sec in catalog['alias_collisions']:
        print(f'warning: alias collision: {alias}({sec})')
    print(f'checked {len(catalog["pages"])} page(s): '
          f'{errors} error(s), {warnings} warning(s), '
          f'{collisions} collision(s), {alias_collisions} alias collision(s)')
    return 0 if (errors == 0 and warnings == 0 and
                 collisions == 0 and alias_collisions == 0) else 1


def cmd_status(args):
    cfg = load_config()
    cols = cfg.get('collections', [])
    catalog = compute_catalog(report=False)
    site = site_dir()
    meta_path = os.path.join(metadata_dir(), 'index.json')
    print(f'data:        {data_dir()}')
    print(f'site:        {site}')
    print(f'config:      {config_path()}')
    print(f'collections: {len(cols)}')
    print(f'pages:       {len(catalog["pages"])}')
    print(f'excluded collections: {len(catalog.get("excluded_collections", []))}')
    print(f'excluded pages: {len(catalog.get("excluded_pages", []))}')
    print(f'collisions:  {len(catalog["collisions"])}')
    print(f'warnings:    {len(catalog["warnings"])}')
    print(f'built site:  {"yes" if os.path.isfile(os.path.join(site, "index.html")) else "no"}')
    print(f'metadata:    {"yes" if os.path.isfile(meta_path) else "no"}')
    print(f'mandoc:      {shutil.which(mandoc_bin()) or mandoc_bin()}')
    return 0


def cmd_list(args):
    cfg = load_config()
    cols = cfg.get('collections', [])
    if not cols:
        print('pub: no collections')
        return 0
    for col in cols:
        slug = col.get('slug', '')
        try:
            manifest = load_manifest(slug)
            count = len(manifest.get('pages', []))
            redist = collection_redistribution(col, manifest)
        except PubError:
            count = 0
            redist = {'status': 'unverified', 'verified': False}
        name = col.get('name', slug)
        source = col.get('source', '')
        print(f'{slug:20s} {count:5d} pages  {name:24s} {source}  '
              f'[{redist["status"]}]')
    return 0


def man_template(name, section, date_str):
    upper = name.upper()
    if section == '2':
        return f"""\
.Dd {date_str}
.Dt {upper} 2
.Os
.Sh NAME
.Nm {name}
.Nd short description
.Sh SYNOPSIS
.In unistd.h
.Ft int
.Fn {name} "void"
.Sh DESCRIPTION
The
.Fn {name}
system call performs an operation.
.Sh RETURN VALUES
On success,
.Fn {name}
returns a non-negative value.
On error, -1 is returned and
.Va errno
is set.
.Sh ERRORS
.Bl -tag -width Er
.It Bq Er EINVAL
An argument is invalid.
.El
.Sh EXAMPLES
.Bd -literal -offset indent
#include <unistd.h>
int rc = {name}();
.Ed
.Sh SEE ALSO
.Xr intro 2
"""
    if section == '3':
        return f"""\
.Dd {date_str}
.Dt {upper} 3
.Os
.Sh NAME
.Nm {name}
.Nd short description
.Sh SYNOPSIS
.In stdlib.h
.Ft int
.Fn {name} "void"
.Sh DESCRIPTION
The
.Fn {name}
function performs a library operation.
.Sh RETURN VALUES
On success,
.Fn {name}
returns a non-negative value.
On error, -1 is returned.
.Sh ERRORS
.Bl -tag -width Er
.It Bq Er EINVAL
An argument is invalid.
.El
.Sh EXAMPLES
.Bd -literal -offset indent
#include <stdlib.h>
int rc = {name}();
.Ed
.Sh SEE ALSO
.Xr intro 3
"""
    return f"""\
.Dd {date_str}
.Dt {upper} {section}
.Os
.Sh NAME
.Nm {name}
.Nd short description
.Sh SYNOPSIS
.Sh DESCRIPTION
Describe the manual page here.
.Sh EXAMPLES
.Bd -literal -offset indent
example
.Ed
.Sh SEE ALSO
.Xr intro {section}
"""


def cmd_new(args):
    name = args.name
    section = args.section
    if not SAFE_NAME_RE.match(name):
        raise PubError(f'invalid manual page name: {name!r}')
    if section not in SECTION_ORDER:
        raise PubError(f'invalid section: {section!r}')
    out_dir = os.path.abspath(args.dir or '.')
    os.makedirs(out_dir, exist_ok=True)
    filename = f'{name}.{section}'
    path = os.path.join(out_dir, filename)
    if not is_within(out_dir, path):
        raise PubError('unsafe output path')
    if os.path.exists(path):
        raise PubError(f'file already exists: {path}')
    today = datetime.date.today()
    date_str = f'{today.strftime("%B")} {today.day}, {today.year}'
    template = (
        '.\" Replace the copyright holder and choose an appropriate license.\n'
        f'.\" Copyright {today.year}, <copyright holder>\n'
        '.\" SPDX-License-Identifier: MIT\n'
        + man_template(name, section, date_str))
    # Validate the template before writing it.
    meta = parse_manual_text(template, name, section)
    errors, lint_lines, bad_rc = mandoc_lint(text=template)
    if bad_rc or errors:
        raise PubError('internal template validation failed: ' + '; '.join(errors))
    mandoc_html(text=template)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fh:
            fh.write(template)
    except Exception:
        try:
            os.unlink(path)
        except OSError:
            pass
        raise
    print(path)
    return 0


def cmd_deploy(args):
    rc = cmd_build(None)
    if rc == 0:
        print(f'pub: site is live at {site_dir()} (served by nginx)')
    return rc


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser():
    parser = argparse.ArgumentParser(prog='pub', description='UNIX manual page archive')
    sub = parser.add_subparsers(dest='command', metavar='command')

    p_import = sub.add_parser('import', help='import a directory of manual pages')
    p_import.add_argument('directory')
    p_import.add_argument('--name', default=None, help='collection name/slug')
    p_import.add_argument('--title', default=None, help='collection title')
    p_import.add_argument('--description', default='', help='collection description')
    p_import.add_argument('--priority', type=int, default=100,
                          help='precedence (lower wins; default 100)')
    p_import.add_argument('--license-file', action='append', default=[],
                          metavar='FILE',
                          help='license text to publish on /licenses/ (repeatable)')
    p_import.add_argument('--notice-file', action='append', default=[],
                          metavar='FILE',
                          help='notice text to show on pages (repeatable)')
    p_import.add_argument('--redistribution',
                          choices=('unverified', 'verified'),
                          default='unverified',
                          help='collection-level redistribution permission '
                               '(default: unverified; unverified collections '
                               'are never published)')
    p_import.add_argument('--redistribution-summary', default='',
                          help='audit summary required when --redistribution '
                               'is verified')
    p_import.add_argument('--source-url', default='',
                          help='upstream source archive URL shown on /licenses/')

    p_remove = sub.add_parser('remove', help='remove a collection')
    p_remove.add_argument('collection')

    sub.add_parser('list', help='list collections')
    b = sub.add_parser('build', help='build the static website')
    sub.add_parser('deploy', help='build the static website for nginx')

    p_search = sub.add_parser('search', help='apropos-style search')
    p_search.add_argument('query', nargs='+')
    p_search.add_argument('--section', default=None)

    p_whatis = sub.add_parser('whatis', help='exact manual page lookup')
    p_whatis.add_argument('name')
    p_whatis.add_argument('--section', default=None)

    sub.add_parser('status', help='show archive status')

    p_check = sub.add_parser('check', help='validate archive or manual source files')
    p_check.add_argument('files', nargs='*')

    p_new = sub.add_parser('new', help='create a new mdoc manual page')
    p_new.add_argument('name')
    p_new.add_argument('section')
    p_new.add_argument('--dir', default='.', help='output directory (default: .)')

    sub.add_parser('help', help='show help')
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_usage(sys.stderr)
        return 1
    try:
        if args.command == 'import':
            return cmd_import(args)
        if args.command == 'remove':
            return cmd_remove(args)
        if args.command == 'list':
            return cmd_list(args)
        if args.command == 'build':
            return cmd_build(args)
        if args.command == 'deploy':
            return cmd_deploy(args)
        if args.command == 'search':
            return cmd_search(args)
        if args.command == 'whatis':
            return cmd_whatis(args)
        if args.command == 'status':
            return cmd_status(args)
        if args.command == 'check':
            return cmd_check(args)
        if args.command == 'new':
            return cmd_new(args)
        if args.command == 'help':
            parser.print_help()
            return 0
    except InvalidManual as exc:
        print(f'pub: invalid manual: {exc}', file=sys.stderr)
        return 1
    except PubError as exc:
        print(f'pub: {exc}', file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f'pub: {exc}', file=sys.stderr)
        return 1
    return 1


if __name__ == '__main__':
    sys.exit(main())
