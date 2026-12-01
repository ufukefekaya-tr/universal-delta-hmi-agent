# Source-qualified WORD text indicator

DIAScreen0.5.4 adds `word_lamp` through `plan_native_update`. It uses an actual saved Type2/Sub1 WORD witness, and existing same-family multilingual BOOL state frames from the current source. Type7 State Graphic text remains withdrawn.

Native format is unsigned WORD1 (`MemLen=1`, `MemFmt=2`). The accepted contract is a readonly INT1 **nonnegative enum view**, with explicit unique values0..127. This does not claim a signed native field. Exact native App communication name/station, direct addressing, Level0, Style3, macro-free owners and absence of incoming/outgoing dependencies are required. Only the witnessed mono/three-language native key/kind schemas are accepted.

The operation has exactly: `op`, `page_id`, `element_id`, `expected_element_sha256`, `witness`, `binding`, `template_state_value`, `expected_template_state_sha256`, `state_count_mode`, `states`. The immutable witness descriptor contains path, source_sha256, page_id, element_id and element_sha256. Its model/native version and four states0..3 are checked from held, hash-verified bytes. The caller supplies source provenance; a matching shape/hash alone is not manufacturer provenance or vendor qualification.

The target is an existing readonly unbound-visibility Type2 BOOL0/2 owner with all three native language/font and seven fill fields. Bindings contain address, type INT, access READ_ONLY, link and station. The canonical contract and its digest declare words1 and the complete enum. The template selector is exact integer0 or1.

Each ordered state row contains exactly value, texts (three strings), sizes (three integers8..56), alignment (33/34/36), bold (0/1), and colors (font/background/foreground RGB hex). Dense frames cover0..max(enum); undeclared holes must be blank. The source template is repeated with explicit counted texts and existing scalar fields, never a new macro/opcode. `observed_4` accepts exactly four frames; `source_frame_expansion` identifies the separate bounded1..128-frame construction. Header inverse permits only MemLen and ReadVar changes; each state inverse restores the complete source frame. All unrelated owners, Application/auth and resources stay exact.

Style3 remains transparent. FontColor and actual fill fields are read back, with no claim that fill appears under this style. The separate BOOL `state_fill` operation refuses WORD owners. A white background and visible contrast remain separate editor/runtime checks.

Delta's manufacturer-authored [DIAScreen V1.6.1 manual](https://www.scribd.com/document/991214816/Delta-Ia-Osw-Diascreen-V1-6-1-Um-Eng-20250929), mirrored by a third party, documents the Multistate Indicator WORD count1–256 on printed pages312–313. Native family identity comes from the independently saved witness, not the manual title. This implementation deliberately limits its file constructor to128. Generated71-frame roundtrips do not establish vendor rendering or simulation acceptance.

Inspect first; write-enabled proposal, exact immutable approval, new-only save and fresh reopen are required. Witness/path/profile/owner/template/domain drift refuses reconstruction. Raw contract audit reports guarded native shape and enum-view evidence, with no witness-provenance or runtime credit.

Synthetic previews select the exact integer state (including24/62/70), report the chosen frame and clear to an explicitly blank0. Unknown/noninteger values receive no fallback text. Optional pinned Pillow and a trusted font catalog are required for metrics/previews. These are host measurements, not vendor pixels. Real caption approval, PLC package pairing and physical behavior are separate.

Fail-closed page preview: an unsupported WORD owner (for example Style0 or a dependency variant) refuses the entire synthetic page with its structured WORD_LAMP error. A partial page is not returned as a qualified view. Build and raw-audit guards remain strict.
