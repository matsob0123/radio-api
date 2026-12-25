# Repository maintainer guide

After publishing the project to https://github.com/matsob0123/radio-api:

- Use main as the default branch and enable Issues.
- Enable private vulnerability reporting under repository security settings. SECURITY.md explains the reporting process but does not enable the feature.
- Enable available secret scanning and push protection, Dependabot alerts and dependency review features as appropriate.
- Configure branch rules to require successful Verify checks and use pull requests. In a single-maintainer repository, avoid a reviewer rule that prevents you from merging your own changes; choose rules appropriate to the team.
- Review CodeQL and Dependabot results. Code scanning requires an eligible repository and enabled security features.
- Keep package visibility and permissions appropriate after GHCR publishing.
- Do not commit .env, data, TLS keys, personal logs or backups.

## Version and release procedure

Update VERSION, the VERSION constant in radio_api/server.py, radio_api/config.yaml, the Dockerfile version label, README.md, and both changelogs. Run:

```sh
python3 scripts/check_version.py
python3 -m unittest discover -s tests -v
```

After reviewing and merging the release commit, create and push a matching semantic version tag, for example v1.1.1:

```sh
git tag -a v1.1.1 -m "Release v1.1.1"
git push origin v1.1.1
```

The release workflow verifies the tag and tests before pushing amd64/arm64 images to GHCR. It also creates a GitHub Release if needed and uploads the source ZIP and SHA-256 checksum. The workflow runs only on matching version-tag pushes. CODEOWNERS and issue forms take effect once committed to the default branch.

Review permissions, action results and generated artifacts before announcing a release. If a release fails, investigate the log rather than changing security policies to make a test pass.

## GitHub references

- [Private vulnerability reporting](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/report-privately)
- [Issue forms](https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/syntax-for-issue-forms)
- [Dependabot configuration](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/configure-version-updates)
