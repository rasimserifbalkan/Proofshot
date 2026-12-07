"""Proofshot. SURUM is the single version source: pyproject.toml, the About window,
the exe version info and the installer all read it (product standard A.1)."""

SURUM = "1.0.1"

# Product name, set here only. Proofshot since 2026-10-07 (user decision; the earlier working names were never
# released, so no data migration; history in proje.md section 9). The data folder, registry key, single-instance
# names, report creator and WARC software field are derived from it: a rename after release needs migration code.
# The internal package name stays "webproof" (like buluttemizleme for TwinSweep).
URUN_ADI = "Proofshot"
