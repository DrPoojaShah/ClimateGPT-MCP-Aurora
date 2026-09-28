# Data dictionary

The data dictionary lives in the folder `docs/data_dictionary/` (task 01A-79): start with `docs/data_dictionary/README.md` (layout and reading rules) and `docs/data_dictionary/gsa_pvout_processed.md` (every field of the ADR 0002 output record as used for the Global Solar Atlas, task 01A-76).

The provisional field names listed in earlier versions of this file (`outcome`, `expected_count`, `valid_count`, `coverage_share`, `period`, `scope`) were placeholders written before the schema decision. They are replaced by the ADR 0002 fields `status`, `reason`, `n_expected`, `n_valid`, `n_missing`, `coverage`, `temporal_interpretation` and `period_description`; the remaining provisional items are D1 to D6 in `docs/data_dictionary/gsa_pvout_processed.md`.

## Known limitations

The processed records inherit the provider's limitations. Before using any value, read [limitations/gsa_pvout_limitations.md](limitations/gsa_pvout_limitations.md) (`docs/limitations/gsa_pvout_limitations.md`, task 01A-70). The README of the folder repeats the short form; the temporal (L4), incomplete-data (L13), never-estimated (L1) and solar-only (L14) constraints from that record are carried by the reading rules there.
