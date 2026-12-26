# Runbook: one lab session

Follow the steps in order. Replace `NOMBRE_REAL` in every command with your real AWS profile name from `aws configure list-profiles` (without any `< >`; zsh reads those as redirection and fails with `parse error`). If you use the default credentials, drop the `--profile NOMBRE_REAL` part. Every session ends with a destroy (step 9). Paths are relative to the repo root (`~/Documents/GitHub/eks-learning-lab`) unless stated.

## Where the files live

| What | Where |
| --- | --- |
| Corpus v1 (documents 01 to 06) | `scripts/rag/eval/corpus/v1/` |
| Corpus v2 (document 07) | `scripts/rag/eval/corpus/v2/` |
| Uploader | `~/Desktop/Elias/rag-uploader/upload_to_s3.py` (use its `--source` option) |
| Evaluation script and question set | `scripts/rag/eval/` |
| Results of each run | `scripts/rag/eval/results/` |

Do not copy documents into `~/Desktop/Elias/PDFs` any more. The uploader sends every `.md` and `.pdf` in the folder given to `--source`, so pointing it at `v1/` or `v2/` controls what is uploaded.

## Steps

1. **Deploy.** GitHub Actions, workflow *RAG Lab*, `action = deploy`, branch `main`. Wait for the smoke test to pass.
2. **Check credentials.** `aws configure list-profiles`, then `aws sts get-caller-identity --profile NOMBRE_REAL`.
3. **Upload corpus v1 only.**
   ```bash
   cd ~/Desktop/Elias/rag-uploader && source .venv/bin/activate
   python upload_to_s3.py --source ~/Documents/GitHub/eks-learning-lab/scripts/rag/eval/corpus/v1 --dry-run --profile NOMBRE_REAL
   python upload_to_s3.py --source ~/Documents/GitHub/eks-learning-lab/scripts/rag/eval/corpus/v1 --profile NOMBRE_REAL
   ```
   Expected: `6 uploaded, 0 skipped, 0 failed`. Do not use `--skip-existing` after a destroy, because the vectors are gone and everything must be ingested again. Wait about a minute for ingestion.
4. **Run the v1 evaluation.**
   ```bash
   cd ~/Documents/GitHub/eks-learning-lab/scripts/rag/eval
   python run_eval.py --corpus v1 --profile NOMBRE_REAL
   ```
   It writes `results/baseline-<UTC time>.json`. If every call fails it stops and writes nothing.
4b. **Optional: send traffic through the public API** (only when you want to see availability and latency on the dashboard). `run_eval.py` calls the Lambda directly, so those two panels stay empty without this. The site URL is in the summary of the deploy run.
   ```bash
   cd ~/Documents/GitHub/eks-learning-lab
   python3 scripts/rag/api_traffic.py --url https://URL_DEL_SITIO
   ```
   Then open the dashboard `rag-interview-lab` in CloudWatch (us-east-1). Metrics take about 5 minutes to show. Do not commit anything from this step.
5. **Upload corpus v2 (document 07).** Only after step 4 has finished.
   ```bash
   cd ~/Desktop/Elias/rag-uploader
   python upload_to_s3.py --source ~/Documents/GitHub/eks-learning-lab/scripts/rag/eval/corpus/v2 --profile NOMBRE_REAL
   ```
   Expected: `1 uploaded`. Wait about a minute.
6. **Run the v2 evaluation.** `python run_eval.py --corpus v2 --profile NOMBRE_REAL` (runs all 23 questions against the 7 documents).
7. **Commit the results** (each command is explained in [git-workflow.md](git-workflow.md)). Every run kept by the project goes to `scripts/rag/eval/results/` (the README there lists them). Run from the repo root, on a new branch:
   ```bash
   cd ~/Documents/GitHub/eks-learning-lab
   git checkout main && git pull
   git checkout -b results-baseline-v1-v2
   git add scripts/rag/eval/results docs/rag
   git status --short        # only results/ and docs/rag should appear
   git commit -m "Add evaluation results: baseline v1 and v2" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
   git push -u origin results-baseline-v1-v2
   ```
   Then open the pull request from the URL that `git push` prints and merge it on GitHub. The branch name `results-baseline-v1-v2` is an example: for another run, change `baseline-v1-v2` to a new short name (no `< >`). Add a row for each new file in `results/README.md`.
8. **Optional: investigate.** Use the agent once it exists, or inspect the result JSON by hand.
9. **Destroy.** Workflow *RAG Lab*, `action = destroy-all`, field `confirm_destroy` = `rag-interview` (exactly that text). It destroys the runtime and then the source bucket. Check that the run is green. Use `action = destroy` only if you want to keep the uploaded documents.

## If something fails

| Symptom | Likely cause |
| --- | --- |
| `ResourceNotFoundException` / `Function not found` | The lab is not deployed (or was destroyed). Run step 1. |
| Profile not found | The name is not in `aws configure list-profiles`. |
| Uploader says `NoSuchBucket` | Deploy has not finished or the bucket name is wrong. |
| Every question is declined right after the upload | Ingestion not finished yet. Wait and run again. |
| Smoke test fails with no results | Check that `scripts/rag/smoke.sh` sends `source_prefix: smoke/` (branch `fix-smoke-prefix`). |
| Destroy fails at *Validate input* | `confirm_destroy` is not exactly `rag-interview`. |
