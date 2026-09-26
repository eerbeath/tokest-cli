# tokest-cli

Estimate token counts per file with a heuristic you can swap out.

```
$ python -m tokest.cli docs/ --model heuristic-v1
docs/intro.md                        412
docs/ops/nginx.md                    980
docs/ops/tuning.md                   655
docs/ops/upstreams.md                318

4 files, 2365 tokens (heuristic-v1)
```

No network calls, no vendored tokenizer. The number is a stable approximation
you can diff between commits, not a promise to match any vendor's counter.

## Install

Python 3.10 or newer, nothing else:

```
git clone https://github.com/eerbeath/tokest-cli
cd tokest-cli
python -m tokest.cli --help
```

## Models

Each model in `tokest/heuristics.py` is three costs: one per word chunk, one
per leftover character, one per newline.

| model | word | char | newline |
| --- | --- | --- | --- |
| heuristic-v1 | 1.0 | 0.25 | 0.5 |
| heuristic-v2 | 1.15 | 0.22 | 0.4 |
| code-v1 | 1.4 | 0.3 | 0.6 |

`code-v1` is the pessimistic one. It over-counts punctuation-heavy source and
under-counts prose, which is usually what you want when sizing a context
window for a codebase.

## Options

| flag | default | meaning |
| --- | --- | --- |
| `--model` | heuristic-v1 | which cost table to use |
| `--json` | off | emit rows plus a summary as JSON |
| `--top` | 0 | keep only the N largest files |
| `--max-bytes` | 2000000 | skip files larger than this |
| `--cache` | .tokest-cache.sqlite3 | sqlite file for size/mtime reuse |
| `--no-cache` | off | bypass the cache entirely |

Directories are walked recursively. `.git`, `__pycache__`, `node_modules` and
`.venv` are skipped, along with a short list of binary suffixes.

## JSON output

```
$ python -m tokest.cli docs/ --json --top 2
{
  "files": [
    {"path": "docs/ops/nginx.md", "tokens": 980, "lines": 122},
    {"path": "docs/ops/tuning.md", "tokens": 655, "lines": 84}
  ],
  "model": "heuristic-v1",
  "summary": {"files": 2, "largest": "docs/ops/nginx.md", "model": "heuristic-v1", "tokens": 1635}
}
```

## Cache

Estimates are keyed on path, size and mtime. Touch a file and only that file
is recomputed. Delete the sqlite file whenever you want a clean run.

## Tests

```
python -m unittest discover -s tests -v
```

## Limits

Heuristics do not know about your tokenizer's merge table. Treat the output as
a ranking tool: comparing two files or two commits is reliable, comparing a
number here to a vendor invoice is not.
