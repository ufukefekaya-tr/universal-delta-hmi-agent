# Offline release 0.4.1

Use a new installation folder. The installer uses the original DOP-B 0.2.1
archive for Python and its locked dependencies, then builds the current DOP-B
0.2.3 and DIAScreen 0.5.5 distributions from the supplied source. Before
generating runtime pins, it compares all installed Python modules and the
DIAScreen manifest with the reviewed inventory. Existing installations stay
in place. Keep the previous folder for rollback.

DOP-B includes direct gzip source intake without a thumbnail, a source_copy
option on save_as for an unchanged new file and source-qualified numeric
display digit edits. The gateway retains separate workspaces for both families.

## DOP-107BV on DIAScreen 6.6.2.48

The supported native profile has an 800 × 480 panel, a single Delta DVP PLC
connection at slot 0 and direct binding link ID 1. Supply the actual link name,
station and file SHA-256 to intake_source_profile. Review and register the
returned profile on the host before opening the file through the gateway.
Use a workspace-relative path. The serial profile has no inferred IP or port.

* The reader recognizes the alarm-history element's literal FieldFontSize
  only in its observed Type 11, SubType 1 frame. The resource walk checks
  declared lengths and every owner through END. Ambiguous endpoints fail.
* inspect_native_resource_banks returns alarm_table for supported contiguous
  M rows. Each existing caption carries its own frame_sha256. A missing
  message stays absent. No alarm history, PLC logic or runtime state is inferred.
* After inspect, use plan_native_update with a version 1 specification. A
  bv_alarm_caption operation takes row, language, expected_frame_sha256 and
  text. Only an existing enabled caption can change. Creating a catalog,
  toggling enable flags and changing the base are outside this operation.
* Existing qualified page and element donors support scoped cloning and layout
  edits. Bind direct read-only indicators using model DOP-107BV in the
  contract, BOOL with zero words for octal X/Y addresses, or UDINT_OR_DWORD
  with two words for an unsigned C display. Existing signedness or width
  mismatches fail the audit. The file format alone cannot establish physical
  device mapping, precision or word order.
* The plan reports preserved_navigation_name_mismatches for untouched BV
  aliases whose destination is unchanged. Review these before use. Changed
  controls must resolve to the exact destination name and ID.

Always inspect the returned plan, validate the candidate, approve the exact plan
hash, save to a new file and reopen it. Review source differences before using
the vendor editor. No vendor IDE, simulator, live connection or panel test is
part of this release.

## Verification

The synthetic cases in components/dop_100/tests/test_bv.py exercise slot
conflicts, malformed records, direct I/O, changed hashes, approval, inverse
patches and saved-file readback. tests/test_installed_source.py checks
installation drift. tests/test_distribution_contract.py exercises package
membership and version pins. The existing Type2 WORD, separate page image,
REAL bar, BOOL fill and visibility tests remain in the DIAScreen suite.
