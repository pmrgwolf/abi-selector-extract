import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from abiextract import AbiError, canonical_type, extract, format_text, keccak256

ABI = [
    {
        'type': 'function',
        'name': 'transfer',
        'inputs': [
            {'name': 'to', 'type': 'address'},
            {'name': 'amount', 'type': 'uint256'},
        ],
        'outputs': [{'name': '', 'type': 'bool'}],
    },
    {
        'type': 'event',
        'name': 'Transfer',
        'inputs': [
            {'name': 'from', 'type': 'address', 'indexed': True},
            {'name': 'to', 'type': 'address', 'indexed': True},
            {'name': 'amount', 'type': 'uint256', 'indexed': False},
        ],
    },
    {'type': 'constructor', 'inputs': []},
]


class KeccakTests(unittest.TestCase):
    def test_empty_digest(self):
        self.assertEqual(
            keccak256(b'').hex(),
            'c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470',
        )

    def test_transfer_selector(self):
        self.assertEqual(keccak256(b'transfer(address,uint256)').hex()[:8], 'a9059cbb')

    def test_transfer_topic(self):
        self.assertEqual(
            keccak256(b'Transfer(address,address,uint256)').hex(),
            'ddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef',
        )


class CanonicalTypeTests(unittest.TestCase):
    def test_tuple(self):
        parameter = {
            'type': 'tuple',
            'components': [{'type': 'address'}, {'type': 'uint256'}],
        }
        self.assertEqual(canonical_type(parameter), '(address,uint256)')

    def test_tuple_array(self):
        parameter = {
            'type': 'tuple[]',
            'components': [{'type': 'address'}, {'type': 'uint256'}],
        }
        self.assertEqual(canonical_type(parameter), '(address,uint256)[]')

    def test_missing_type(self):
        with self.assertRaises(AbiError):
            canonical_type({'name': 'value'})


class ExtractTests(unittest.TestCase):
    def test_selectors_only(self):
        rows = extract(ABI, include_events=False)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['selector'], '0xa9059cbb')

    def test_events_only(self):
        rows = extract(ABI, include_selectors=False)
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]['topic'].startswith('0xddf252ad'))

    def test_name_filter(self):
        rows = extract(ABI, name_contains='TRANS')
        self.assertEqual([row['kind'] for row in rows], ['function', 'event'])

    def test_wrapped_document(self):
        rows = extract({'abi': ABI}, include_events=False)
        self.assertEqual(rows[0]['signature'], 'transfer(address,uint256)')

    def test_format_text(self):
        text = format_text(extract(ABI, include_events=False))
        self.assertEqual(text, 'function transfer(address,uint256) 0xa9059cbb')


if __name__ == '__main__':
    unittest.main()
