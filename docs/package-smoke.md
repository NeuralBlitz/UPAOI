# Installed package smoke gate

The package workflow builds a wheel and installs it into a clean virtual environment, then runs pip dependency checks and the deterministic specialist CLI outside the source checkout. It does not upload, sign or publish artifacts. The workflow's success is packaging evidence only. Dependency pinning, SBOM generation, provenance signing and independent release approval are separate requirements.
