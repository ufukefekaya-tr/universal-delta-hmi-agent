# Atomic foreground fill fields

`plan_native_update`, `op="state_fill"`, batches the same seven existing native
fields already allowed by legacy `set_property`. It adds no native enum, control
type, script or rendering semantics. Tool count remains83.

Required keys: `op`, `page_id`, `element_id`, `expected_element_sha256`,
`color_space` (`RGB` or `COLORREF`) and `states`. The target must be an existing
readonly, macro-free Type2/SubType1 BOOL lamp, MemLen0/MemFmt2, with exactly the
existing State.Value0 and1 frames. All seven fields must already be bounded
scalar COLORREF values; missing fields are never synthesized.

Each of the one or two state rows contains exactly `value`,
`expected_state_sha256` and `colors`. Inspect native states to obtain
`state_sha256` and `foreground_fill_colorref` first. `colors` must provide all of:

```
FgFillColor, FgFillEndColor,
FgFillStopColor0, FgFillStopColor1, FgFillStopColor2,
FgFillStopColor3, FgFillStopColor4
```

RGB values are literal `#RRGGBB` strings, converted to native BGR COLORREF.
COLORREF values are actual JSON integers0..16777215, never booleans. Duplicate
state values, stale owner/state hashes, extra fields, missing fields, macros,
other families and WORD variants fail closed. One operation owns one complete
source object, including both states if requested. Multiple owners can be
batched in one exact transaction, avoiding full-project reparses per scalar.

Only those seven fields in explicitly selected states change. Reopen verification
restores their original tokens and compares the complete object byte-for-byte.
Type, geometry, register, text/font, gradient type/position, background, picture,
security and all other fields stay exact. Global/resource/unowned preservation,
write flag, inspect-first, immutable approval, new-only save and fresh reopen
remain mandatory.

Actual host-private source output was byte-identical to the existing compiler's
seven scalar edits. Neutral tests exercise the same invariants without customer
assets. This qualifies file-field batching, not vendor pixels. Synthetic previews
are not evidence for actual gradient/fill appearance. Type7 text refusal remains
in effect.
