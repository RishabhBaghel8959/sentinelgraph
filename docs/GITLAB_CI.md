# GitLab integration

The repository includes a GitLab-native pipeline and collaboration templates. To use these features, import/mirror this GitHub project into a GitLab project or push the same source tree to a GitLab repository; GitLab will discover `.gitlab-ci.yml` automatically.

## Included pipeline stages
1. **Validate:** Ruff linting and mypy type checking.
2. **Package:** build and publish an immutable commit-SHA image to the GitLab Container Registry; version tags are also published for tag pipelines.
3. **Test:** pytest with JUnit and Cobertura artifacts, plus GitLab SAST, pipeline secret detection, SBOM-based dependency scanning v2, and container scanning templates.
4. **Security:** Bandit and pip-audit.

The pipeline supports merge-request pipelines and suppresses duplicate branch pipelines when an MR is open. Security scanning reports and vulnerability-management UI features vary by GitLab version and subscription tier. The dependency scanning v2 template and `AST_ENABLE_MR_PIPELINES` variable should be checked against the GitLab version used by the project.

## Runner and project configuration
- Enable the project Container Registry.
- Use a Linux Docker or Kubernetes executor for security analyzers.
- The container image build job uses Docker-in-Docker; self-managed runners must be configured for privileged Docker-in-Docker operation.
- Ensure GitLab CI predefined registry variables are available to the job.
- For self-managed GitLab, ensure dependency-scanning package metadata is synchronized and analyzer images can be pulled (or configure an approved mirror).
- Keep protected variables and deployment credentials out of merge-request pipelines from untrusted forks.

## Collaboration features
- `.gitlab/merge_request_templates/Default.md` provides a review checklist for tests, privacy/security, and rollback.
- `.gitlab/issue_templates/bug.md` provides a redaction-aware bug report template.
- `CODEOWNERS` defines ownership for platform, GitLab, and docs paths.

## Production deployment
The pipeline deliberately builds and scans images; it does not automatically deploy to production. Add environment-specific protected deployment jobs only after a deployment target, approval policy, secrets strategy, rollback plan, and on-call owner are defined.
