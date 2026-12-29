---
name: release-guard
description: Audit a local project before publishing a release or opening a repository. Use for release readiness, missing documentation, accidental secret exposure, uncommitted files, and test evidence.
---

# Release Guard

Resolve the project root. Run the bundled script from this skill's folder with Python 3.9 or later.

```
python check.py "/absolute/path/to/project" --json
```

Review each finding. Never print a secret or paste a sensitive file into the report. If a credential seems real, stop publication and recommend revocation and replacement. Review ignored paths, skipped files, repository history and the actual release archive separately. Do not infer a license or add one without the owner's direction.

Inspect the project's documented test commands and scripts before executing them. Only run trusted, authorized tests in an isolated working directory. Record command, exit status and failures. When no tests are available, describe one minimal reproducible smoke test. Re-run checks after approved fixes.

Report blockers, warnings, exact files and lines, tests performed, coverage gaps and a release recommendation. A clean scan alone does not authorize a push or release. Do not publish without the user's explicit request.
