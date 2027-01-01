#!/usr/bin/env python3
"""
Deterministic performance benchmark for pub's cross-reference engine.

Generates synthetic multi-file C repositories of configurable size/depth
(no network, no huge external repos), then measures:

  1. fixture creation
  2. initial indexing        (pub-index: ctags + GNU GLOBAL + lexical pass)
  3. definition lookup       (in-memory index query; must open 0 source files)
  4. reference lookup        (in-memory xref query; must open 0 source files)
  5. search                  (queries over precomputed JSON indexes)
  6. HTML generation         (pub-render subprocess)

Every subprocess stage runs under an explicit timeout and every lookup loop is
bounded, so this can never silently run for several minutes.

Usage:
  python3 tests/bench_xref.py                 # tiny + medium + large
  python3 tests/bench_xref.py --sizes tiny
  python3 tests/bench_xref.py --json out.json

Environment (same as pub):
  PUB_CTAGS, PUB_GLOBAL, PUB_GTAGS
"""

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from importlib.machinery import SourceFileLoader

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB_INDEX = os.path.join(ROOT, 'scripts', 'pub-index')
PUB_RENDER = os.path.join(ROOT, 'scripts', 'pub-render')

# Per-stage hard timeouts (seconds). Indexing/render of the synthetic fixtures
# should finish in a few seconds; these are generous upper bounds.
INDEX_TIMEOUT = 300
RENDER_TIMEOUT = 300

SIZES = {
    'tiny':   {'modules': 6,  'funcs': 4,  'depth': 1},
    'medium': {'modules': 24, 'funcs': 10, 'depth': 2},
    'large':  {'modules': 60, 'funcs': 24, 'depth': 3},
}


# ---------------------------------------------------------------------------
# Deterministic fixture generation
# ---------------------------------------------------------------------------

def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as fh:
        fh.write(text)


def make_fixture(root, modules, funcs, depth):
    inc = os.path.join(root, 'include')
    src = os.path.join(root, 'src')
    os.makedirs(inc, exist_ok=True)
    os.makedirs(src, exist_ok=True)

    write(os.path.join(inc, 'common.h'), """\
#ifndef COMMON_H
#define COMMON_H
#define COMMON_LIMIT 64
int common_clamp(int v, int lo, int hi);
#endif
""")
    write(os.path.join(src, 'common.c'), """\
#include "common.h"
int common_clamp(int v, int lo, int hi)
{
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}
""")

    main_includes = ['#include "common.h"']
    main_decls = []
    main_calls = []

    for i in range(modules):
        n = f'{i:02d}'
        guard = f'MOD{n}_H'
        scale = f'MOD{n}_SCALE'
        state = f'Mod{n}State'
        vmem = f'mod{n}_value'
        cmem = f'mod{n}_counter'
        init = f'mod{n}_init'

        decls = [f'int {init}({state} *st);']
        for k in range(funcs):
            decls.append(f'int mod{n}_op{k}({state} *st, int x);')

        write(os.path.join(inc, f'mod{n}.h'), '\n'.join([
            f'#ifndef {guard}', f'#define {guard}', '',
            f'#define {scale} {i + 1}', '',
            f'typedef struct {state} {{',
            f'    int {vmem};',
            f'    int {cmem};',
            f'}} {state};', '',
        ] + decls + ['', '#endif', '']))

        # Distribute sources across nested directories to exercise depth.
        d = i % (depth + 1)
        mod_dir = os.path.join(src, *[f'g{j}' for j in range(d)]) if d else src
        body = [
            f'#include "mod{n}.h"',
            '#include "common.h"', '',
            f'int {init}({state} *st)', '{',
            f'    st->{vmem} = 0;',
            f'    st->{cmem} = COMMON_LIMIT;',
            f'    return common_clamp(st->{cmem}, 0, {scale});',
            '}', '',
        ]
        for k in range(funcs):
            body += [
                f'int mod{n}_op{k}({state} *st, int x)', '{',
                f'    st->{vmem} = common_clamp(x, 0, COMMON_LIMIT);',
                f'    st->{cmem} += {scale};',
                f'    return st->{vmem} + {init}(st);',
                '}', '',
            ]
        write(os.path.join(mod_dir, f'mod{n}.c'), '\n'.join(body))

        main_includes.append(f'#include "mod{n}.h"')
        main_decls.append(f'    {state} s{n};')
        main_calls.append(f'    {init}(&s{n});')
        for k in range(funcs):
            main_calls.append(f'    (void)mod{n}_op{k}(&s{n}, {k});')

    write(os.path.join(src, 'main.c'), '\n'.join(
        main_includes + ['', 'int main(void)', '{']
        + main_decls + main_calls
        + ['    return common_clamp(0, 0, 1);', '}', '']
    ))

    subprocess.run(['git', 'init', '-q'], cwd=root, check=True)
    subprocess.run(['git', 'config', 'user.email', 'bench@pub'], cwd=root, check=True)
    subprocess.run(['git', 'config', 'user.name', 'bench'], cwd=root, check=True)
    subprocess.run(['git', 'add', '.'], cwd=root, check=True)
    subprocess.run(['git', 'commit', '-q', '-m', 'bench'], cwd=root, check=True)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_render_module():
    loader = SourceFileLoader('pub_render_bench', PUB_RENDER)
    spec = importlib.util.spec_from_loader('pub_render_bench', loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def timed_subprocess(cmd, timeout, env=None):
    t0 = time.monotonic()
    proc = subprocess.run(
        cmd, capture_output=True, text=True, timeout=timeout, env=env,
    )
    dt = time.monotonic() - t0
    return dt, proc


def count_source_opens_under(repo_real):
    """Return (counter, installer) -- installer patches builtins.open."""
    import builtins
    real_open = builtins.open
    state = {'opens': 0, 'source_opens': 0}

    def counting_open(file, *a, **k):
        state['opens'] += 1
        try:
            p = os.path.realpath(str(file))
            if p == repo_real or p.startswith(repo_real + os.sep):
                # Index files live outside repo; anything under the repo that
                # is opened during a lookup is a source/tree read.
                if not (p.endswith('.tsv') or p.endswith('.json')):
                    state['source_opens'] += 1
        except Exception:
            pass
        return real_open(file, *a, **k)

    def install():
        builtins.open = counting_open

    def restore():
        builtins.open = real_open

    return state, install, restore


def run_size(name, cfg, args):
    work = tempfile.mkdtemp(prefix=f'pub-bench-{name}-')
    try:
        repo = os.path.join(work, 'repo')
        idx = os.path.join(work, 'index')
        data = os.path.join(work, 'data')
        site = os.path.join(work, 'site')
        os.makedirs(repo)
        os.makedirs(idx)
        os.makedirs(os.path.join(data, 'repos'))
        os.makedirs(os.path.join(data, 'index'))

        result = {'size': name, 'config': cfg}

        # 1. fixture creation ------------------------------------------------
        t0 = time.monotonic()
        make_fixture(repo, cfg['modules'], cfg['funcs'], cfg['depth'])
        result['fixture_sec'] = round(time.monotonic() - t0, 4)

        env = dict(os.environ)
        ctags = env.get('PUB_CTAGS', 'ctags')
        env.setdefault('PUB_GLOBAL', 'global')
        env.setdefault('PUB_GTAGS', 'gtags')

        # 2. indexing --------------------------------------------------------
        dt, proc = timed_subprocess(
            [sys.executable, PUB_INDEX, repo, idx, ctags],
            INDEX_TIMEOUT, env=env)
        if proc.returncode != 0:
            raise RuntimeError(f'pub-index failed: {proc.stderr[-800:]}')
        result['index_sec'] = round(dt, 4)

        with open(os.path.join(idx, 'meta.json')) as fh:
            meta = json.load(fh)
        result['files'] = meta.get('file_count', 0)
        result['symbols'] = meta.get('symbol_count', 0)
        result['references'] = meta.get('reference_count', 0)
        result['engine'] = meta.get('xref_engine', '?')

        # Lay out the data dir the way pub-render expects.
        shutil.copytree(repo, os.path.join(data, 'repos', 'bench'))
        shutil.copytree(idx, os.path.join(data, 'index', 'bench'))
        with open(os.path.join(data, 'config.json'), 'w') as fh:
            json.dump({'projects': [{
                'slug': 'bench', 'name': 'Bench',
                'url': 'https://example.com/bench.git', 'branch': 'main',
            }]}, fh)

        mod = load_render_module()
        tags = mod.load_tags(os.path.join(idx, 'tags.tsv'))
        xref = mod.load_reference_index(idx, tags)
        syms = sorted(tags.keys())

        # 3/4. lookups (bounded, repeated) ----------------------------------
        iterations = args.iterations
        repo_real = os.path.realpath(repo)
        state, install, restore = count_source_opens_under(repo_real)

        install()
        t0 = time.monotonic()
        for i in range(iterations):
            sym = syms[i % len(syms)]
            _ = tags.get(sym)
        result['def_lookup_sec'] = round(time.monotonic() - t0, 4)

        t0 = time.monotonic()
        total_refs = 0
        for i in range(iterations):
            sym = syms[i % len(syms)]
            total_refs += len(mod.find_references(sym, xref))
        result['ref_lookup_sec'] = round(time.monotonic() - t0, 4)
        restore()
        result['lookup_source_opens'] = state['source_opens']
        result['lookup_iterations'] = iterations
        result['lookup_refs_seen'] = total_refs

        # 6. HTML generation -------------------------------------------------
        dt, proc = timed_subprocess(
            [sys.executable, PUB_RENDER,
             os.path.join(data, 'config.json'), data, site],
            RENDER_TIMEOUT, env=env)
        if proc.returncode != 0:
            raise RuntimeError(f'pub-render failed: {proc.stderr[-800:]}')
        result['html_sec'] = round(dt, 4)

        # 5. search queries over precomputed JSON ----------------------------
        sdir = os.path.join(site, 'project', 'bench', 'search')
        with open(os.path.join(sdir, 'symbols.json')) as fh:
            sym_json = json.load(fh)
        with open(os.path.join(sdir, 'files.json')) as fh:
            file_json = json.load(fh)
        with open(os.path.join(sdir, 'refs.json')) as fh:
            refs_json = json.load(fh)
        with open(os.path.join(sdir, 'content.json')) as fh:
            content_json = json.load(fh)

        queries = ['mod00', 'common', 'init', 'state', 'value']
        t0 = time.monotonic()
        qcount = 0
        for q in queries:
            lq = q.lower()
            for e in sym_json:
                if lq in e['s'].lower():
                    qcount += 1
            for e in refs_json:
                if lq in e['s'].lower():
                    qcount += 1
            for e in file_json:
                if lq in e['f'].lower():
                    qcount += 1
            # Content scan is the expensive client-side operation; run it on
            # the smaller query set but still measure it.
            for e in content_json:
                if lq in e['t'].lower():
                    qcount += 1
        result['search_sec'] = round(time.monotonic() - t0, 4)
        result['search_matches'] = qcount
        result['search_index_bytes'] = sum(
            os.path.getsize(os.path.join(sdir, f))
            for f in ('symbols.json', 'files.json', 'refs.json', 'content.json')
        )

        return result
    finally:
        if args.keep:
            print(f'(kept {work})', file=sys.stderr)
        else:
            shutil.rmtree(work, ignore_errors=True)


def print_table(r):
    print(f"\n=== {r['size']} ===")
    print(f"fixture: {r['config']['modules']} modules x "
          f"{r['config']['funcs']} funcs, depth {r['config']['depth']}")
    print(f"indexed: {r['files']} files, {r['symbols']} symbols, "
          f"{r['references']} references, engine={r['engine']}")
    print(f"{'Operation':<22}{'Files':>8}  {'Duration':>12}  Notes")
    print('-' * 78)
    rows = [
        ('Fixture creation', r['files'], r['fixture_sec'], ''),
        ('Indexing', r['files'], r['index_sec'], 'ctags+gtags+lex'),
        ('Definition lookup', r['files'], r['def_lookup_sec'],
         f"{r['lookup_iterations']} lookups"),
        ('Reference lookup', r['files'], r['ref_lookup_sec'],
         f"{r['lookup_iterations']} lookups, "
         f"{r['lookup_source_opens']} source opens"),
        ('Search', r['files'], r['search_sec'],
         f"5 queries x 4 indexes, {r['search_matches']} hits"),
        ('HTML generation', r['files'], r['html_sec'], 'full static site'),
    ]
    for name, files, sec, note in rows:
        print(f"{name:<22}{files:>8}  {sec:>10.4f}s  {note}")
    if r['lookup_source_opens'] != 0:
        print("WARNING: lookup opened source files; index is not being reused!")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sizes', default='tiny,medium,large',
                    help='comma-separated subset of tiny,medium,large')
    ap.add_argument('--iterations', type=int, default=20000)
    ap.add_argument('--json', default='', help='write raw results as JSON')
    ap.add_argument('--keep', action='store_true', help='keep temp fixtures')
    args = ap.parse_args()

    names = [s.strip() for s in args.sizes.split(',') if s.strip()]
    all_results = []
    for name in names:
        if name not in SIZES:
            print(f'unknown size: {name} (choose from {list(SIZES)})',
                  file=sys.stderr)
            sys.exit(2)
        print(f'[bench] running {name} ...', file=sys.stderr)
        r = run_size(name, SIZES[name], args)
        all_results.append(r)
        print_table(r)

    if args.json:
        with open(args.json, 'w') as fh:
            json.dump(all_results, fh, indent=2)
        print(f'\nwrote {args.json}')

    # Hard failure if the core architectural property regresses: repeated
    # lookups must never open source files.
    for r in all_results:
        if r['lookup_source_opens'] != 0:
            sys.exit(1)


if __name__ == '__main__':
    main()
