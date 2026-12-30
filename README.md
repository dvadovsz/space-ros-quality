# Space ROS quality report

Static analysis results for [Space ROS](https://github.com/space-ros/space-ros), published at https://dvadovsz.github.io/space-ros-quality/.

The Space ROS nightly `Docker build` workflow runs `colcon test` with the Space ROS linters and uploads a build results archive. Each night, the [Report](.github/workflows/report.yml) workflow here takes the latest successful nightly from `main` and the build of the latest release tag. It runs the `report` tool from [process_sarif](https://github.com/space-ros/process_sarif) on each, and publishes the result to the `gh-pages` branch.

The workflow has two jobs. `generate` has a read-only token and no other permissions. It checks each upstream run with `scripts/validate_run.py` and downloads its archive, then parses the archives in a step with no token in its environment. `publish` writes the generated files to `gh-pages`, with git kept outside the site and hooks turned off, so nothing in the site runs there. Only successful Docker build runs from space-ros/space-ros itself, started by its schedule or by a push to `main` or a tag, are published. The [Check](.github/workflows/check.yml) workflow runs shellcheck, then `validate_run.py`, `generate_run.sh`, and `build_index.py` on made-up runs, for every pull request.

## What the site shows

The top-level page shows the newest nightly and links the latest release snapshot. It warns when the newest upstream nightly failed, when the published nightly is more than three days old, or when the latest release tag has no report. `badge.json` then reads, for example, "amber, not current", in red. `runs/` lists each published run with its UTC date, ref, commit, and new and gone results, under a chart of findings and config errors over time.

The site keeps every release and the newest 30 runs that are not releases: nightlies, and pushes to `main` when they are published by hand. Release runs also keep their build results archive, so their report can be rebuilt after the upstream artifact expires, after 90 days by default. To rebuild one, run the Report workflow by hand with its run id. When the process_sarif report version changes, the runs made with the old version are removed, and can be rebuilt the same way while their archive is still available.

A package with results that the previous run of the same kind did not have is marked "N new" in the table. A nightly is compared with the nightly before it, and a release with the release before it. Opening a package lists the new and gone results first. A result is the same one when its tool, rule, file, and message match, so a line that only moved is not counted. Then it shows each tool's results, grouped by rule. Each rule shows what it means, every result linked to its line at the analyzed commit where the source is known, and links to search for or file an issue with the details filled in. The results are loaded from `runs/<run id>/packages/<package>.json` when the package is opened.

Results are counted by category: likely defect, flight coding standard (JPL), code structure, formatting, license header, analyzer setup, and other. The SARIF from the Space ROS linters has no usable severity, because the ament wrappers set one level per tool, so `report_config.toml` sets each rule's category from the tool's own classification. Formatting and license headers start hidden: the "By category" table on each page has a checkbox per category, and an unticked category is left out of the package table and the opened packages. A cell then shows how many results it hides. The summary and the status still count every result.

`badge.json` is a [shields.io endpoint](https://shields.io/badges/endpoint-badge) with the overall status.

The report counts what the analyzers produced. It does not say that a package is certified or fit for flight.

## Files

- `report_config.toml` sets the page title, the workspace source path, the fallback issue tracker, the column order, and the categories, with which start hidden and which rule is in which.
- `rule_docs.toml` says what each analyzer rule means and where it is documented. A rule with no entry shows the tool's own documentation link when its SARIF names one.
- `known_issues.toml` lists tracked findings and analysis gaps. A tracked finding turns the status red while it is still present.

A commit to `main` that changes any of these three files regenerates the newest nightly and release reports. To regenerate older runs too, run the Report workflow by hand with their run ids.

## Tracking a finding

1. Open the package and find the rule.
2. Use *Search existing issues*. If there is no issue yet, use *file an issue*. It opens a new issue in the package's repository with the details filled in. Config errors, and packages whose repository the archive does not show, go to Space ROS instead.
3. Copy the rule's *Known issues entry* into `known_issues.toml`, put the issue URL in `url`, and commit to `main`.
4. The commit regenerates the reports. The finding then shows as tracked and turns the status red until an archive no longer has it.

## Later

[microsoft/sarif-web-component](https://github.com/microsoft/sarif-web-component) is a maintained React component that renders SARIF in a browser. It is worth exploring if the analyzers start to report code flows, the paths through the code that lead to a result, because the plain result lists here do not show them. None of the Space ROS archives checked so far, a release and two nightlies from late 2026, has any code flows.

This is a demo. The `report` tool is on the `feature/report-tool` branch of [dvadovsz/process_sarif](https://github.com/dvadovsz/process_sarif) until it is proposed upstream.

## License

Apache-2.0, see [LICENSE](LICENSE).
