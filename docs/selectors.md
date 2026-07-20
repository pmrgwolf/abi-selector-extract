# Selector derivation notes

This note records how `abi-selector-extract` turns ABI declarations into selectors and topics. The implementation follows the Keccak-256 padding used by Ethereum, not the SHA3-256 padding standardized later.

## Canonical signatures

A function selector is the first four bytes of:

`keccak256(name(type1,type2,...))`

Event topics use the full 32-byte digest of the same signature form. Argument names and outputs do not participate. Tuple components are expanded recursively, so a `tuple[]` parameter with components `address` and `uint256` becomes `(address,uint256)[]`.

## Permutation

The sponge uses a 1088-bit rate and a 512-bit capacity. Input bytes are absorbed in 136-byte blocks, the Keccak-f[1600] permutation runs after each block, and the first 32 bytes of the state are returned. The domain byte is `0x01`, which distinguishes this digest from SHA3-256.

## Practical checks

Known vectors used in the test suite:

- `transfer(address,uint256)` -> `0xa9059cbb`
- `Transfer(address,address,uint256)` -> `0xddf252ad...b3ef`

Collisions are reported as separate rows. Overloaded names remain distinguishable because the signature includes every argument type.
