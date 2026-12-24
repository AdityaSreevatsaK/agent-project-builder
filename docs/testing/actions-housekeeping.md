# GitHub Actions housekeeping

## Inventory (21 December 2026)

Repository-wide paginated inventory: 831 unexpired artefacts, 5,880,209 bytes (5.88 MB); 512 historical runs. Six current root workflow definitions. Deep-event evidence accounted for 303 artefacts and 4,965,015 bytes (84.4%). Cache inventory and billing/administration endpoints were unavailable through the current connector; their usage is unknown. No deletion endpoint was available, so no reclaimed bytes are claimed. The old one-time branch-prune workflow is already absent from source; retain its single historical run as branch-deletion audit evidence rather than deleting it for negligible storage benefit. Retired NYC 311 live workflow remains absent. Preserve Dependabot and all six current workflows (including manual-only live smoke, which must remain unexecuted without separate approval).

## Retention and execution policy

| Evidence | Previous | New |
| --- | --- | --- |
| M7/M9/M10 synthetic historical demonstrations | 14 days, three uploads per matrix leg | One combined successful master Linux 3.12 bundle, 1 day; all checks still run |
| M19 machine smoke (`m19-machine-smoke-*`) | 14 days | 7 days |
| Provider matrix (`comprehensive-matrix-*`) | 30 days | 7 days |
| Resolved CI dependency versions (`ci-resolved-*`) | 14 days | 14 days (unchanged) |
| Isolated installs and their resolved versions (`isolated-install-*`) | 30 days | 14 days |
| Deep-event and Windows corpus race | 90 days | 7 days; preserve provenance/hashes and test assertions |
| Dependency audit (`dependency-audit-*`) | 30 days | 14 days |
| Reference image SBOM (`reference-image-sbom`) | repository default | explicit 90 days |

Why these periods:

- The dependency audit is scheduled weekly, and scheduled runs can start many hours late, so 7 days could leave a gap between one run's evidence expiring and the next run's arriving. Resolved dependency versions are kept equally long so that an audit finding can be compared with what CI installed.
- The SBOM is preserved as reference-image evidence and is only regenerated when deployment inputs change or on manual request.
- Test evidence uses a fixed period, not one based on job status. Status is evaluated when the upload step runs, so a later failure in the same job would otherwise leave earlier evidence with the shorter success period.
- `ci.yml` evidence is uploaded after failures and step timeouts, but not from cancelled runs.

Keep five required CI jobs, all generated-app tests and browser, Docker, isolation, race and security gates. Keep distinct post-merge verification. Cancel superseded PR revisions in CI, dependency audit, boundary compatibility and reference-image workflows; manual/scheduled/tag runs remain independent. Disable persistent setup-python pip caches and Trivy cache saves; pip/Trivy may still use ephemeral runner-local caches. No new privileged cleanup workflow. Review cold-run timings and cache benefit before any restoration. Normal CI must remain offline-inference and use standard runners; do not activate paid services.

## Safe historical cleanup (operator with existing Actions write access)

1. Authenticate GitHub CLI locally using the owner's existing authorisation. Verify repository and current branch/PR/run state. Run the commands below to export metadata locally. Do not commit inventories or credentials.
2. Select explicit IDs only: routine or redundant completed-run artefacts older than their useful retention, excluding open PRs, latest successful master evidence and cited audit/release/incident/adoption evidence. Deep-event and RAG race evidence needs explicit provenance review. Preserve all reference SBOMs, dependency-audit evidence and any run referenced by an active issue or documentation unless verified replacement exists. Inspect old workflow runs before deleting; retain the one-time prune run. Cache candidates must be unused or superseded, not actively consumed. Do not delete an entire workflow history or cache namespace by default.
3. Delete only individually reviewed IDs using the endpoint shown below. Check current metadata immediately before each operation; if state changed, stop and re-review. Verify deletion by re-listing; report successful ID count and sum of pre-deletion size_in_bytes (not billing credits), and cache bytes separately. Retention changes apply to future uploads, not existing ones.

~~~powershell
$repo = 'AdityaSreevatsaK/agentic-engineering-toolkit'
gh api --paginate "repos/$repo/actions/artifacts?per_page=100" --jq '.artifacts[] | {id,name,size_in_bytes,expired,created_at,expires_at,workflow_run}'
gh api --paginate "repos/$repo/actions/runs?per_page=100" --jq '.workflow_runs[] | {id,path,head_branch,head_sha,status,conclusion,created_at}'
gh cache list --repo $repo --limit 10000 --json id,key,ref,sizeInBytes,lastAccessedAt
# After reviewing a specific ID, inspect its metadata and use only the appropriate command:
# gh api "repos/$repo/actions/artifacts/ARTIFACT_ID"
# gh api --method DELETE "repos/$repo/actions/artifacts/ARTIFACT_ID"
# gh cache delete CACHE_ID --repo $repo
# gh run view RUN_ID --repo $repo
# gh run delete RUN_ID --repo $repo
~~~

Keep repository and central records aligned. No blanket deletion, token expansion, new paid runner or automated destructive housekeeping.
