# Space ROS quality report

Static analysis results for [Space ROS](https://github.com/space-ros/space-ros), published at https://dvadovsz.github.io/space-ros-quality/.

The Space ROS nightly `Docker build` workflow runs `colcon test` with the Space ROS linters and uploads a build results archive. The [Report](.github/workflows/report.yml) workflow here downloads the latest successful archive from `main` and runs the `report` tool from [process_sarif](https://github.com/space-ros/process_sarif) on it. It then publishes the result to the `gh-pages` branch.

Each run keeps its own page under `runs/<run id>/`. The top-level page shows the newest run, with the change in each count since the previous one.

The report counts what the analyzers produced. It does not say that a package is certified or fit for flight.

This is a demo. The `report` tool is on the `feature/report-tool` branch of [dvadovsz/process_sarif](https://github.com/dvadovsz/process_sarif) until it is proposed upstream.
