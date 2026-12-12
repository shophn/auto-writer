# LAB PSEO Master Matrix

`LAB-PSEO-MASTER-13420.xlsx` is the input for LAB Auto Writer. It combines the 34 workbooks in `LAB-PSEO-13420-34-MATRIX.zip`. The `INDEX` sheet identifies the source filename, SHA-256, original sheet name, corresponding consolidated sheet and row count. The province tabs keep original columns, coordinates, IDs and status values. Reference tabs and formulas travel with the source data. References to tabs renamed during consolidation were updated. The source archive remains the reference for original Excel formatting.

The 34 Master tabs contain 13,420 rows. The additional `HANOI_DIA_DANH_CU` tab is reference data. The pipeline reads only the tabs marked `MASTER` in `INDEX`.

There are 756 repeated IDs across Đà Nẵng/Đồng Nai (380), Quảng Ninh/Quảng Ngãi (220) and Lai Châu/Lào Cai (156). Every occurrence is flagged in the preflight report. A row with a repeated ID cannot enter the writing queue. Rows marked `HOLD` and `PUBLISHED` also stay out of the queue. Both diagnostics and workflow state live outside the workbook.

## GitHub Actions

V2 public builds run validation and the offline Qwen benchmark only. The WordPress modes below remain available in the local CLI or a private deployment. Do not put private inventory or drafts in public artifacts.

| Mode | Result |
| --- | --- |
| `validate` | Validates the workbook, statuses and repeated IDs. A push affecting the pipeline also runs this check. |
| `audit-public` | Compares the matrix with the current public posts and categories on LAB. |
| `preflight` | Authenticates to read posts across publication, draft, pending review, scheduled, private and trash statuses. Checks post ID, URL, slug and normalized title, and resolves the exact category path. |
| `generate` | Runs authenticated preflight first. Local Qwen drafts one eligible row per run. The automated gate checks structure, title, word count, meta, FAQ, repeated text and three verified internal links from the matched category and related rental pillars in the same province. |

For `preflight` and `generate`, set the Actions secrets `WP_LAB_USER` and `WP_LAB_APP_PASSWORD` to a WordPress LAB user and its Application Password. The account must be able to read other authors' drafts and private posts. A failed read blocks generation.

Generation uses the existing CPU smoke test's pinned llama.cpp build and Apache-2.0 Qwen3-1.7B model on localhost. The workflow calls WordPress with GET requests and exports review drafts as JSON. An editor checks source accuracy, distinct local intent and suitability before publication. The checkpoint branch `auto-writer-checkpoint` retains review drafts and each attempted ID. An explicit `matrix_id` can retry a row that failed the automated gate if it is still eligible. Only the benchmark exports aggregate measurements. In a persistent private workspace, section files under the checkpoint directory allow interrupted work to resume. Hosted jobs do not retain those files.

To rebuild the workbook locally using the original ZIP:

```sh
python -m pip install -r requirements.txt
python scripts/build_matrix.py /path/to/LAB-PSEO-13420-34-MATRIX.zip matrix/LAB-PSEO-MASTER-13420.xlsx
python scripts/auto_writer.py validate
```
