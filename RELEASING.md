# Showflow releases

Keep versions on 0.1.x. Increment the patch in pyproject.toml for each new build. Never reuse a version for changed files.

1. Create the public GitHub repository dataprofessor/showflow with main as the default branch. Push the contents of the source archive, including .github. Verify the metadata links and check the demo on GitHub.
2. In repository settings create the environments `testpypi` and `pypi`. Restrict deployments to main and require manual review for production.
3. Configure a pending GitHub publisher for project `showflow` on [TestPyPI](https://test.pypi.org/manage/account/publishing/) and separately on [PyPI](https://pypi.org/manage/account/publishing/). Use owner `dataprofessor`, repository `showflow`, workflow `publish.yml` and the matching environment name. For an existing project, use its Publishing settings. No API token is needed.
4. Dispatch Publish Showflow on main with production unchecked. Check that the verify job installs the TestPyPI wheel and compares the two file hashes.
5. For a later authorized production release, select production on the initial run and approve the production environment only after verification. If a test-only run already passed, re-run only the skipped production job if available or promote the original verified artifacts. A new build of the same version can have different hashes and will fail verification. Never bypass the hash comparison.
