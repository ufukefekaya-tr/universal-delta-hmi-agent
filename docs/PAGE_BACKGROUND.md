# Independent background for an existing page

DIAScreen0.5.3 adds a guarded `edit_page` PNG append. Existing clone/background replacement routes remain separate. It never adds a page or modifies a shared source frame.

The operation contains exactly `op`, `page_id`, `expected_page_sha256`, `png_base64`, `expected_dib_sha256`, `expected_png_sha256`, `shared_page_ids`. The surrounding exact plan binds source and profile hashes. Supply the full sorted list of original pages sharing the selected offset. Run this operation alone in its stage.

The source has exactly one reviewed Background bank and an existing uncompressed positive-height800x480 RGB24 DIB. The new PNG must be one opaque static RGB800x480 frame, with no APNG or tRNS metadata. PNG and source-DIB hashes refer to exact raw bytes.

Only the target PictureOffset changes. The bank Size and one appended DIB are owned; all old bank bytes, every other page and other opaque resources remain exact. The service requires write-enabled proposal, exact approval, new-only save and fresh reopen. Wrong hashes, unknown fields, combined operations, shared-owner mismatch and ambiguous banks refuse.

This is source-bound file qualification. Actual editor pixels, vendor compilation and runtime are separate evidence. No native/customer image is included.

PNG operations require the optional pinned visual dependency: install this component with its `visuals` extra (Pillow12.2.0). A host without it returns DEPENDENCY_UNAVAILABLE and receives no visual-operation qualification.
