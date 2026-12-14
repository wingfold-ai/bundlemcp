# Spec Delta

## ADDED Requirements

### Requirement: DEP-20 Python minor versions move on purpose
Automated update pull requests SHALL NOT move a Python image to a new minor or major version, nor to a pre-release;
patch and digest updates still arrive. A new minor is adopted by one pull request that moves `.python-version`, every
image and the CI jobs together ([ARC-2](../architecture/spec.md)). So that it is not forgotten, a weekly check SHALL
compare `.python-version` with the newest stable minor python.org publishes: 30 days after that minor's `.0` release
it opens an issue listing the steps of the move, unless one is open; from 120 days on, the check fails on every run
until the move lands. The 30 days give the compiled dependencies time to publish wheels for the new minor.

#### Scenario: An alpha is not offered
- **GIVEN** the images run `python:3.15.2` and `python:3.16.0a2` is published
- **WHEN** Dependabot looks for image updates
- **THEN** it opens no pull request for it, and still offers `python:3.15.3` once that is published

#### Scenario: A new minor opens an issue after 30 days
- **GIVEN** `.python-version` declares 3.15 and Python 3.16.0 was released 31 days ago
- **WHEN** the weekly check runs and no issue for the move is open
- **THEN** it opens an issue titled `Move to Python 3.16` that lists the files and jobs to move, and the run passes

#### Scenario: The move is overdue
- **GIVEN** `.python-version` declares 3.15 and Python 3.16.0 was released 120 days ago
- **WHEN** the weekly check runs
- **THEN** the run fails, naming the minor and how long it has been out, and no second issue is opened

#### Scenario: Too early to move
- **GIVEN** Python 3.16.0 was released 10 days ago
- **WHEN** the weekly check runs
- **THEN** it reports when the move becomes due, opens no issue and passes

#### Scenario: python.org cannot be reached
- **WHEN** the release list cannot be fetched or read
- **THEN** the check exits with status 2 and judges nothing
