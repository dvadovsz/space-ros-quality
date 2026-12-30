# Space ROS quality report

Static analysis results for [Space ROS](https://github.com/space-ros/space-ros), published at https://dvadovsz.github.io/space-ros-quality/.

The Space ROS nightly `Docker build` workflow runs `colcon test` with the Space ROS linters and uploads a build results archive. Each night, the [Report](.github/workflows/report.yml) workflow here takes the latest successful nightly from `main` and the build of the latest release tag. It runs the `report` tool from [process_sarif](https://github.com/space-ros/process_sarif) on each, and publishes the result to the `gh-pages` branch.

The workflow has two jobs. `generate` reads the upstream archives with a token that can only read this repository, and parses them in a step with no token in its environment. `publish` only writes the generated files to `gh-pages`. Only successful Docker build runs from space-ros/space-ros itself, started by its schedule or by a push to `main` or a tag, are published. The [Check](.github/workflows/check.yml) workflow runs the same scripts on a made-up archive for every pull request.

## What the site shows

The top-level page shows the newest nightly and links the latest release snapshot. It says so when the newest upstream nightly failed, or when the published one is more than three days old, and `badge.json` then reads "not current". `runs/` lists each published run with its UTC date, ref, commit, and new and gone results, under a chart of findings and config errors over time. The site keeps the newest 30 nightlies and every release. Release runs also keep their build results archive, so their report can be rebuilt after the upstream artifact expires at 90 days.

A package with results that the previous run did not have is marked "N new" in the table. Opening it lists the new and gone results first: a result is the same one when its tool, rule, file, and message match, so a line that only moved is not counted. Then it shows each tool's results, grouped by rule. Each rule shows what it means, every result linked to its line at the analyzed commit where the source is known, and links to search for or file an issue with the details filled in. The results are loaded from `runs/<run id>/packages/<package>.json` when the package is opened.

`badge.json` is a [shields.io endpoint](https://shields.io/badges/endpoint-badge) with the overall status.

The report counts what the analyzers produced. It does not say that a package is certified or fit for flight.

## Files

- `report_config.toml` sets the page title, the column order, and which rules are analyzer setup errors.
- `rule_docs.toml` says what each analyzer rule means and where it is documented. A rule with no entry shows the tool's own documentation link when its SARIF names one.
- `known_issues.toml` lists tracked findings and analysis gaps. A tracked finding turns the status red while it is still present.

A commit to `main` that changes any of these three files regenerates the newest nightly and release reports.

## Tracking a finding

1. Open the package and find the rule.
2. Use *Search existing issues*. If there is no issue yet, use *file an issue*. It opens a new issue in the package's repository with the details filled in. Config errors, and packages whose repository the archive does not show, go to Space ROS instead.
3. Copy the rule's *Known issues entry* into `known_issues.toml`, put the issue URL in `url`, and commit to `main`.
4. The commit regenerates the reports. The finding then shows as tracked and turns the status red until an archive no longer has it.

## Later

[microsoft/sarif-web-component](https://github.com/microsoft/sarif-web-component) is a maintained React component that renders SARIF in a browser. It is worth exploring if the analyzers start to report code flows, the paths through the code that lead to a result, because the plain result lists here do not show them. None of the tools in the Space ROS nightly reports code flows today.

This is a demo. The `report` tool is on the `feature/report-tool` branch of [dvadovsz/process_sarif](https://github.com/dvadovsz/process_sarif) until it is proposed upstream.

## License

Apache-2.0, see [LICENSE](LICENSE).
