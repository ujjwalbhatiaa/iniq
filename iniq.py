#!/usr/bin/env python3
"""iniq - query and validate INI config files from the command line.

Stdlib only (configparser). List sections/keys, fetch one value,
dump the whole file as JSON, check required keys are present, and
diff two INI files key by key. Handy in scripts and CI where you
want one setting out of a config without writing a parser each time.
"""
import argparse
import configparser
import json
import sys
from pathlib import Path


def load_ini(text):
    """Parse INI text into {section: {key: value}}.

    Keys are lowercased (configparser default); values are raw strings
    (no interpolation). Keys before any section header land in
    'DEFAULT'. Raises configparser.Error on malformed input.
    """
    parser = configparser.ConfigParser(interpolation=None)
    parser.read_string(text)
    result = {}
    if parser.defaults():
        result["DEFAULT"] = dict(parser.defaults())
    for section in parser.sections():
        result[section] = {k: v for k, v in parser.items(section)
                           if k not in parser.defaults()}
    return result


def get_value(data, section, key, default=None):
    return data.get(section, {}).get(key.lower(), default)


def find_key(data, key):
    """Return [(section, value), ...] for key in any section."""
    key = key.lower()
    return [(s, vals[key]) for s, vals in data.items() if key in vals]


def missing_keys(data, required):
    """required: iterable of 'section.key'. Return those not present."""
    missing = []
    for item in required:
        section, _, key = item.partition(".")
        if not key or get_value(data, section, key) is None:
            missing.append(item)
    return missing


def diff_ini(a, b):
    """Key-level diff: {section: {key: (old, new)}}; None means absent."""
    diff = {}
    for section in sorted(set(a) | set(b)):
        keys = set(a.get(section, {})) | set(b.get(section, {}))
        changes = {k: (a.get(section, {}).get(k), b.get(section, {}).get(k))
                   for k in sorted(keys)
                   if a.get(section, {}).get(k) != b.get(section, {}).get(k)}
        if changes:
            diff[section] = changes
    return diff


def _read(path):
    return sys.stdin.read() if path == "-" else \
        Path(path).read_text(encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="iniq", description="Query and validate INI config files.")
    parser.add_argument("file", help="INI file to read ('-' for stdin)")
    parser.add_argument("--sections", action="store_true", help="list sections")
    parser.add_argument("--keys", metavar="SECTION", help="list keys in a section")
    parser.add_argument("--get", metavar="SECTION.KEY", help="print one value")
    parser.add_argument("--find", metavar="KEY",
                        help="show every section that defines KEY")
    parser.add_argument("--require", metavar="SECTION.KEY", action="append",
                        default=[], help="fail if this key is missing (repeatable)")
    parser.add_argument("--diff", metavar="OTHER",
                        help="diff against another INI file; exit 1 if different")
    parser.add_argument("--json", action="store_true", help="JSON output")
    args = parser.parse_args(argv)

    try:
        data = load_ini(_read(args.file))
    except (OSError, configparser.Error) as exc:
        print(f"iniq: {exc}", file=sys.stderr)
        return 2

    if args.diff:
        try:
            other = load_ini(_read(args.diff))
        except (OSError, configparser.Error) as exc:
            print(f"iniq: {exc}", file=sys.stderr)
            return 2
        diff = diff_ini(data, other)
        if args.json:
            print(json.dumps({s: {k: list(v) for k, v in c.items()}
                              for s, c in diff.items()}, indent=2))
        else:
            for section, changes in diff.items():
                for key, (old, new) in changes.items():
                    print(f"[{section}] {key}: {old!r} -> {new!r}")
        return 1 if diff else 0

    if args.require:
        missing = missing_keys(data, args.require)
        for item in missing:
            print(f"missing: {item}", file=sys.stderr)
        return 1 if missing else 0

    if args.get:
        section, _, key = args.get.partition(".")
        value = get_value(data, section, key) if key else None
        if value is None:
            print(f"iniq: no such key: {args.get}", file=sys.stderr)
            return 1
        print(json.dumps({args.get: value}) if args.json else value)
        return 0

    if args.find:
        hits = find_key(data, args.find)
        if args.json:
            print(json.dumps(dict(hits), indent=2))
        else:
            for section, value in hits:
                print(f"[{section}] {args.find.lower()} = {value}")
        return 0 if hits else 1

    if args.sections:
        names = list(data)
        print(json.dumps(names) if args.json else "\n".join(names))
        return 0

    if args.keys:
        if args.keys not in data:
            print(f"iniq: no such section: {args.keys}", file=sys.stderr)
            return 1
        keys = list(data[args.keys])
        print(json.dumps(keys) if args.json else "\n".join(keys))
        return 0

    if args.json:
        print(json.dumps(data, indent=2))
    else:
        for section, values in data.items():
            print(f"[{section}]")
            for key, value in values.items():
                print(f"{key} = {value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
