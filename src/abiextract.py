'''Ethereum ABI selector and event topic extraction.'''

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

MASK = (1 << 64) - 1
RATE = 136
ROTATION = (
    (0, 36, 3, 41, 18),
    (1, 44, 10, 45, 2),
    (62, 6, 43, 15, 61),
    (28, 55, 25, 21, 56),
    (27, 20, 39, 8, 14),
)
ROUND_CONSTANTS = (
    0x0000000000000001,
    0x0000000000008082,
    0x800000000000808A,
    0x8000000080008000,
    0x000000000000808B,
    0x0000000080000001,
    0x8000000080008081,
    0x8000000000008009,
    0x000000000000008A,
    0x0000000000000088,
    0x0000000080008009,
    0x000000008000000A,
    0x000000008000808B,
    0x800000000000008B,
    0x8000000000008089,
    0x8000000000008003,
    0x8000000000008002,
    0x8000000000000080,
    0x000000000000800A,
    0x800000008000000A,
    0x8000000080008081,
    0x8000000000008080,
    0x0000000080000001,
    0x8000000080008008,
)


class AbiError(ValueError):
    '''Raised when an ABI document cannot be interpreted.'''


def _rotl(value: int, shift: int) -> int:
    if shift == 0:
        return value & MASK
    return ((value << shift) | (value >> (64 - shift))) & MASK


def _keccak_f(state: list[list[int]]) -> None:
    for constant in ROUND_CONSTANTS:
        c = [
            state[x][0] ^ state[x][1] ^ state[x][2] ^ state[x][3] ^ state[x][4]
            for x in range(5)
        ]
        d = [c[(x - 1) % 5] ^ _rotl(c[(x + 1) % 5], 1) for x in range(5)]
        for x in range(5):
            for y in range(5):
                state[x][y] ^= d[x]
        b = [[0] * 5 for _ in range(5)]
        for x in range(5):
            for y in range(5):
                b[y][(2 * x + 3 * y) % 5] = _rotl(state[x][y], ROTATION[x][y])
        for x in range(5):
            for y in range(5):
                state[x][y] = b[x][y] ^ ((~b[(x + 1) % 5][y]) & b[(x + 2) % 5][y])
                state[x][y] &= MASK
        state[0][0] ^= constant
        state[0][0] &= MASK


def keccak256(data: bytes) -> bytes:
    '''Return the Keccak-256 digest of data.'''
    state = [[0] * 5 for _ in range(5)]
    padded = bytearray(data)
    padded.append(0x01)
    while len(padded) % RATE != 0:
        padded.append(0)
    padded[-1] ^= 0x80
    for offset in range(0, len(padded), RATE):
        block = padded[offset:offset + RATE]
        for lane_index in range(RATE // 8):
            x = lane_index % 5
            y = lane_index // 5
            lane = int.from_bytes(block[lane_index * 8:(lane_index + 1) * 8], 'little')
            state[x][y] ^= lane
        _keccak_f(state)
    out = bytearray()
    for lane_index in range(4):
        x = lane_index % 5
        y = lane_index // 5
        out.extend(state[x][y].to_bytes(8, 'little'))
    return bytes(out)


def canonical_type(parameter: Any) -> str:
    '''Return the canonical ABI type for a parameter object.'''
    if not isinstance(parameter, dict):
        raise AbiError('parameter must be an object')
    raw = parameter.get('type')
    if not isinstance(raw, str) or not raw:
        raise AbiError('parameter is missing a type')
    if raw.startswith('tuple'):
        components = parameter.get('components')
        if not isinstance(components, list):
            raise AbiError('tuple parameter is missing components')
        inner = ','.join(canonical_type(component) for component in components)
        return '(' + inner + ')' + raw[5:]
    return raw


def _signature(entry: dict[str, Any]) -> str:
    name = entry.get('name')
    inputs = entry.get('inputs', [])
    if not isinstance(name, str) or not name:
        raise AbiError('entry is missing a name')
    if not isinstance(inputs, list):
        raise AbiError('entry inputs must be an array')
    return name + '(' + ','.join(canonical_type(item) for item in inputs) + ')'


def _entries(document: Any) -> list[dict[str, Any]]:
    if isinstance(document, dict) and isinstance(document.get('abi'), list):
        document = document['abi']
    if not isinstance(document, list):
        raise AbiError('ABI must be a JSON array or an object with an abi array')
    entries = []
    for entry in document:
        if not isinstance(entry, dict):
            raise AbiError('ABI entries must be objects')
        entries.append(entry)
    return entries


def extract(
    document: Any,
    include_selectors: bool = True,
    include_events: bool = True,
    name_contains: str | None = None,
) -> list[dict[str, str]]:
    '''Return selector and topic rows for the requested ABI entries.'''
    needle = name_contains.lower() if name_contains else None
    rows: list[dict[str, str]] = []
    for entry in _entries(document):
        kind = entry.get('type')
        if kind not in ('function', 'event'):
            continue
        if kind == 'function' and not include_selectors:
            continue
        if kind == 'event' and not include_events:
            continue
        signature = _signature(entry)
        if needle and needle not in entry['name'].lower():
            continue
        digest = keccak256(signature.encode('utf-8'))
        row = {'kind': kind, 'name': entry['name'], 'signature': signature}
        if kind == 'function':
            row['selector'] = '0x' + digest[:4].hex()
        else:
            row['topic'] = '0x' + digest.hex()
        rows.append(row)
    return rows


def format_text(rows: list[dict[str, str]]) -> str:
    '''Render rows as one line per ABI entry.'''
    lines = []
    for row in rows:
        if row['kind'] == 'function':
            lines.append('function ' + row['signature'] + ' ' + row['selector'])
        else:
            lines.append('event ' + row['signature'] + ' ' + row['topic'])
    return '\n'.join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='abiextract',
        description='Extract function selectors and event topics from an ABI JSON file.',
    )
    parser.add_argument('abi_file', type=Path, help='Path to an ABI JSON document')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--selectors', action='store_true', help='Only emit function selectors')
    group.add_argument('--events', action='store_true', help='Only emit event topics')
    parser.add_argument('--name', help='Only include entries whose name contains this text')
    parser.add_argument('--json', action='store_true', help='Emit structured JSON instead of text')
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        document = json.loads(args.abi_file.read_text(encoding='utf-8'))
        rows = extract(
            document,
            include_selectors=not args.events,
            include_events=not args.selectors,
            name_contains=args.name,
        )
    except (OSError, json.JSONDecodeError, AbiError) as exc:
        print('abiextract: ' + str(exc), file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(rows, indent=2, sort_keys=True))
    else:
        text = format_text(rows)
        if text:
            print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
