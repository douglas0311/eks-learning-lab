# Evaluation corpus (fictional product "Ledgerly")

| Folder | Documents | Used by |
| --- | --- | --- |
| `v1/` | 01 install, 02 uninstall, 03 error codes, 04 API and integrations FAQ, 05 plan limits, 06 refund policy | questions with `corpus: "v1"` |
| `v2/` | 07 errors behind a customer proxy or gateway | questions with `corpus: "v2"` |

Upload v1 first and run `run_eval.py` (it defaults to `--corpus v1`). Only then add the v2 document and run again with `--corpus v2`. Document 07 competes with the 502 and 504 chunks of document 03, so it changes the results of Q16 and Q17; uploading it later keeps the v1 baseline clean.

Upload with the uploader and its `--source` option, pointing at `v1/` first and `v2/` later (see [the runbook](../../../../docs/rag/runbook.md)). Nothing needs to be copied to the Desktop folder.
