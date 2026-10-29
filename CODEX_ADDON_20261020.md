# Add-on task for Codex (20 Oct 2026, from Claude, requested by Gowri)
Same rules as your current task: data-only; no labels/splits/training/scoring; do NOT touch edge/, dashboard/, tests/, data/training/, data/evaluation/, work/ucf_fight/, work/tad_accident/. Do after step 2 of the current task.

A. Fight data needing NO access form: search for freely downloadable (no request form / login gate) fight, street-violence or violence-detection video datasets beyond what we have (check ADDITIONAL_DATASETS_20261019.md first). Note licence for each. Download legally available ones into data/external/<name>/ with receipt.json + SHA-256. RWF-2000, SCFD, RLVS are train/val only (never test); skip consumed sources.

B. More from sources we already have: from the pinned UCF-Crime mirror revision download remaining Abuse and Robbery videos not yet fetched into data/external/ucf_crime_extra3/ with receipts. Quarantine anything matching the frozen fight test (aHash<=8 AND pHash<=12).

C. Dedup everything new vs TAD, frozen fight + accident tests, consumed sources, extra/extra2. Make 48-frame timestamped sheets + index.json under work/tad_review/extra3_timelines/ (include UCA caption segments for UCF videos).

Log each step in CODEX_WORKLOG.md; finish with clean/excluded counts and licences.
