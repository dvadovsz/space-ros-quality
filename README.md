# Space ROS quality report

Static analysis results for [Space ROS](https://github.com/space-ros/space-ros), published at https://dvadovsz.github.io/space-ros-quality/.

The Space ROS nightly `Docker build` workflow runs `colcon test` with the Space ROS linters and uploads a build results archive. The [Report](.github/workflows/report.yml) workflow here downloads the latest successful archive from `main` and runs the `report` tool from [process_sarif](https://github.com/space-ros/process_sarif) on it. It then publishes the result to the `gh-pages` branch.

Each run keeps its own page under `runs/<run id>/`, listed with its UTC date, ref, and commit at `runs/`. The top-level page shows the newest nightly and links the latest release snapshot. Release tag runs also keep their build results archive, because upstream artifacts expire after 90 days.

`rule_docs.toml` says what each analyzer rule means and where it is documented. The findings detail shows that text, up to five examples linked to the line at the analyzed commit, and links to search for or file an issue with the details filled in. A rule with no entry says that no documentation was found and links the tool's own documentation.

`known_issues.toml` lists tracked findings and analysis gaps. A tracked finding turns the report red while it is still present.

## Tracking a finding

1. Open the package in the findings detail and find the rule.
2. Use *Search existing issues*. If there is no issue yet, use *file an issue*. It opens a new issue in the package's repository with the details filled in. Config errors go to Space ROS, because they are about the analysis setup.
3. Copy the rule's *Known issues entry* into `known_issues.toml`, put the issue URL in `url`, and commit to `main`.
4. The commit regenerates the newest nightly and release reports. The finding then shows as tracked and turns the status red until an archive no longer has it. `badge.json` is a [shields.io endpoint](https://shields.io/badges/endpoint-badge) with the overall status.

The report counts what the analyzers produced. It does not say that a package is certified or fit for flight.

This is a demo. The `report` tool is on the `feature/report-tool` branch of [dvadovsz/process_sarif](https://github.com/dvadovsz/process_sarif) until it is proposed upstream.
