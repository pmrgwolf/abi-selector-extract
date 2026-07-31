# abi-selector-extract

`abi-selector-extract` reads an Ethereum ABI JSON document and derives function
selectors and event topics. It is a single-file Python utility with no runtime
dependencies outside the standard library.

## Quick start

```sh
python src/abiextract.py token.abi.json --selectors
```

The command prints one record per matching ABI entry. Without `--selectors` or
`--events`, both kinds are emitted.

## Command reference

| Flag | Argument | Effect |
| --- | --- | --- |
| `--selectors` | none | Emit function entries only. |
| `--events` | none | Emit event entries only. |
| `--name` | text | Keep entries whose name contains text, case-insensitive. |
| `--json` | none | Emit a JSON array instead of text lines. |

`--selectors` and `--events` are mutually exclusive.

### Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Extraction completed. |
| 1 | The ABI file could not be read, parsed, or interpreted. |
| 2 | Command-line usage error reported by argparse. |

## Example input

```json
[
  {
    "type": "function",
    "name": "transfer",
    "inputs": [
      {"name": "to", "type": "address"},
      {"name": "amount", "type": "uint256"}
    ],
    "outputs": [{"name": "", "type": "bool"}]
  }
]
```

## Example output

```text
function transfer(address,uint256) 0xa9059cbb
```

Event entries use the full 32-byte Keccak-256 topic. The implementation also
accepts a wrapper object with an `abi` array, which is common in build output.

## Output details

Canonical signatures use ABI type strings. Tuple components are expanded
recursively; for example, `tuple[]` with `(address,uint256)` becomes
`(address,uint256)[]`. Argument names and outputs do not affect the digest.

## Development and tests

```sh
python -m unittest discover -s tests -v
python -m py_compile src/abiextract.py
```

The suite covers the Keccak-256 permutation, canonical type expansion,
selector and topic extraction, name filtering, wrapped ABI documents, and
CLI error handling.

## Limitations

The tool does not fetch ABI documents from a node or verify deployed bytecode; it reports selector collisions as separate rows because overloaded signatures remain distinct.
