# Bangladesh Food Composition Database — FCT 2013 update kit

## Scope
381 food codes, 15 groups; 28 main-table fields (including edible coefficient and two energy units), and extracted selected-food annex composition (amino acids, fatty acids, cholesterol, sugar, phytate, oxalate, antioxidant assays). Source: Shaheen et al., Food Composition Table for Bangladesh, INFS/CARS, University of Dhaka, June 2013, ISBN 978984337522-3. Uploaded PDF filename `FCT_10_2_14_final_version.pdf`. PDF page numbers are 1-based physical pages; printed page numbers differ by 25 for the main tables. All composition values are per 100 g edible portion, not per serving or per 100 mL. The publication includes 87 components overall, but this kit does not claim full 87-component field coverage or clinical validation. Annexes 6 (recipe ingredients) and 7 (bibliography and scientific names), and retention/yield tables are not normalized in this release. Existing scientific names and Bengali labels beyond the explicitly corrected codes are retained on merge and require review.

## Windows / VS Code — no paid tools required
1. Download your current GitHub repository (Code > Download ZIP) or open its existing local clone in VS Code. Save a backup or create a branch.
2. Extract this update ZIP to a separate directory. Open a terminal in this update directory (not the GitHub clone).
3. Stage the updated JavaScript without changing the original repository:
   ```powershell
   py scripts/apply_update.py --repo "C:\path\to\bangladesh-food-composition-blogger"
   ```
   If no clone is available, use `py scripts/apply_update.py --download` to stage the source from public GitHub.
4. Inspect `generated/cell-diff.csv`, `generated/merge-summary.json`, and `reports/coverage.csv`. Confirm unusual nutrient values against the PDF. If Node.js is installed the script runs `node --check` on the staged output automatically.
5. When approved, copy `generated/bangladesh-food-composition-blogger.js` to the repository root, replacing the existing file. Copy `data/fct-2013.json` to repository `data/fct-2013.json`. Or rerun the same command with `--write` to copy both and retain a local backup. Do not upload the kit's README over the existing repo README unless intended.
6. Commit and push the two files to a test branch first. Open the GitHub Pages app and verify food search, detail, serving, comparison, plate and exports. After verification merge. Do not publish unreviewed extraction data for clinical decisions. Check Blogger cache/version if using an external script.

## Files
- `data/fct-2013.json`: complete extracted food-code keyed records (array), nested `nutrients` and `annex`. Ready for data import as-is; each value has raw token, status, and source page. The source is provisional until manual verification.
- `data/fct-2013-long.csv`: long-format database import and manual cross-check.
- `data/field-definitions.json`: units and semantic mapping for main fields and annex.
- `reports/coverage.csv`: verified v6 field counts vs extracted PDF numeric coverage; not a row-by-row diff. The apply script produces the exact cell diff against the actual local repo.
- `reports/extraction-issues.json`: parser-detected duplicate/unextracted issues (empty does NOT prove error-free data).
- `reports/validation.json`: automated checks, sample matches and source-review flags.
- `scripts/apply_update.py`: v6 patch generator. Preserves old UI source and food codes, legacy names and unrelated clinical evidence. Adds source detail in nutrition tab, distinguishes primary and alternate nutrient definitions and suppresses incomplete plate summaries. It checks expected v6 shape before writing. No Git push is performed.
- `scripts/extract.py`: reproducible coordinate-based PDF extraction; `pip install pymupdf` required only for re-extraction. Run `py scripts/extract.py path/to/FCT_10_2_14_final_version.pdf`, then `py scripts/export.py`.

## Data semantics / clinical integration
`reported` includes explicit zero; `missing` is source blank, `trace` is unquantified, `bracketed` means alternate analytical method or lower quality. For bracketed fibre, beta-carotene equivalents, vitamin E and niacin equivalents, legacy primary fields are null and alternate values go to crude_fibre_g, beta_carotene_only_mcg, alpha_tocopherol_mg and niacin_only_mg in the patched JS. Raw values are always kept in nutrient_metadata. Other bracketed values remain numeric with a quality flag. Do not silently sum missing/trace values as zero. `carb_g` means available carbohydrate, not total carbohydrate; vitamin A is RAE. Annex TAGNAME values refer to the specific printed component, and data are not available for every food. Do not infer absent B12, vitamin K, iodine, selenium, GI, FODMAP, histamine or purine from this table. Some source values may be internally inconsistent; preserve them pending review. For purchased weight multiply by edible coefficient only if coefficient is known. For cooked items use their own code, never apply yield twice.

## Verification limitations
Read-only GitHub connector returned the full JS and confirmed the v6 schema and 381 unique codes; direct git network access from the execution sandbox was unavailable. Therefore the original app could not be copied into the local ZIP or browser-tested. This is a staged migration kit (not an already merged full repository). The patch was syntax-checked with a synthetic matching v6 structure; a real merge must be run locally. The PDF extraction was checked for code/group counts, key sample values, row/column parsing and null states. It was not independently manually verified cell-by-cell. All data should be reviewed before clinical use; no source licensing permission for redistribution was established. Confirm rights before publishing the extracted dataset publicly.
