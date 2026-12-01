# Source-witnessed REAL bar and unbound visibility

DIAScreen 0.5.1 adds two operations inside the existing `plan_native_update`
service. There are still 83 tools; CLI and MCP use the same implementation.
These are source-bound file operations. Vendor compilation, pixel fidelity,
word-order runtime and panel behavior remain unqualified.

## `bar_real`

Required operation fields are `op`, `page_id`, `element_id`,
`expected_element_sha256`, `witness` and `binding`.

The immutable witness descriptor contains a normalized workspace-relative `path`,
`source_sha256`, `page_id`, `element_id` and `element_sha256`. The service holds
the file read, verifies both hashes, and reconstructs the plan from the actual
witness again before application. A caller-authored receipt is insufficient.

The witness must contain an actual native Type3/SubType1 DoubleWord/Floating
bar (`MemLen=2`, `MemFmt=5`) on DOP-107EV, native 6.6.2.48. Its addresses,
limits, geometry, pictures, macros and opaque bytes are never copied.

The target must be an existing direct, macro-free, readonly Type3/SubType1 bar,
with observed WORD1 or REAL2 encoding, constant minimum0/maximum100 and no
variable-limit, target, threshold, group, indirect or unobserved scale/order
variant. The exact hash-bound contract and binding must declare a REAL,
two-word, READ_ONLY D register using the profiled link/station.

Only `MemLen`, `MemFmt`, `ReadVar` and `ReadLink` are owned. Reopen verification
restores those four fields and compares the entire owner to its source bytes.
Geometry, style, security, states and all other fields must be exact. General
contract auditing applies the same bar owner restrictions before awarding type
credit; unsupported bar writers/macros/indirection/model variants cannot pass.

## `visibility_none`

Required fields are `op`, `page_id`, `element_id`,
`expected_element_sha256` and `witness`. Here `witness` is a same-source selector
with `page_id`, `element_id` and `element_sha256`.

The target and witness must be the same family: readonly numeric5/1 or unbound
static10/6, macro-free and without indirect/unknown visibility variants. The
witness must already contain exactly `VisibleVar=None`, `VisibleLink=1`,
`VisibleCondition=1`. Only these three existing fields may change. A whole-owner
inverse comparison preserves type, register, scale, security and every other
byte. No constant PLC tag or global macro is created.

Both operations require `--allow-write` for proposal creation, inspect-first,
exact immutable approval and new-only saving. Reopen with the returned candidate
profile in a fresh process. Neutral tests exercise the guards; proprietary
native witnesses and machine-specific plans are host-private and never bundled.
