# Directory layout and packaging

## Recommended project layout

```text
project/
  configs/        active matrices and profiles
  scripts/        executable acquisition, benchmark, scoring, and reporting tools
  fixtures/       immutable prompts, repositories, and scoring data
  runs/           one directory per execution, including raw evidence
  artifacts/
    data/         normalized CSV/JSON
    charts/       generated figures
    report/       narrative reports and source maps
    presentation/ deck or dashboard
    package/      shareable archives and checksums
    video/        video material when requested
  legacy/         preserved superseded scripts/results
```

Keep scripts, raw runs, and publishable artifacts separate. Avoid folders named “final”; use dates, model revisions, or artifact roles.

## Package safely

Create a reviewed file list that contains files, not recursive directory entries. This prevents a data-only archive from pulling in videos or dependency trees through a parent directory.

Example:

```bash
tar -czf /absolute/path/package.tar.gz --no-recursion -T /absolute/path/files.txt
tar -tzf /absolute/path/package.tar.gz
shasum -a 256 /absolute/path/package.tar.gz
```

Check:

- every listed path exists;
- the archive does not include itself;
- video, model weights, caches, `node_modules`, temporary screenshots, and secrets are excluded unless explicitly requested;
- generated pages retain the assets or standalone bundles they need;
- the manifest and checksum sit beside the archive.

Do not delete source material merely because a package exists. Packaging and cleanup are separate user decisions.
