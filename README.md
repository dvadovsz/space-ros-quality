# Space ROS quality report

Static analysis results for [Space ROS](https://github.com/space-ros/space-ros), published at https://dvadovsz.github.io/space-ros-quality/.

The Space ROS nightly `Docker build` workflow runs `colcon test` with the Space ROS linters and uploads a build results archive. The [Report](.github/workflows/report.yml) workflow here downloads the latest successful archive from `main` and runs the `report` tool from [process_sarif](https://github.com/space-ros/process_sarif) on it. It then publishes the result to the `gh-pages` branch.

Each run keeps its own page under `runs/<run id>/`, listed with its UTC date, ref, and commit at `runs/`. The top-level page shows the newest nightly and links the latest release snapshot. Release tag runs also keep their build results archive, because upstream artifacts expire after 90 days.

`known_issues.toml` lists tracked findings and analysis gaps. A tracked finding turns the report red while it is still present. `badge.json` is a [shields.io endpoint](https://shields.io/badges/endpoint-badge) with the overall status.

The report counts what the analyzers produced. It does not say that a package is certified or fit for flight.

This is a demo. The `report` tool is on the `feature/report-tool` branch of [dvadovsz/process_sarif](https://github.com/dvadovsz/process_sarif) until it is proposed upstream.
