# Repository Coverage

[Full report](https://htmlpreview.github.io/?https://github.com/Uno-Takashi/MiraBox-Docker-Plugin/blob/python-coverage-comment-action-data/htmlcov/index.html)

| Name                                              |    Stmts |     Miss |   Branch |   BrPart |   Cover |   Missing |
|-------------------------------------------------- | -------: | -------: | -------: | -------: | ------: | --------: |
| src/docker\_plugin/adapters/streamdock/actions.py |      217 |        1 |       42 |        0 |     99% |        55 |
| src/docker\_plugin/adapters/streamdock/runtime.py |      152 |        4 |       30 |        2 |     97% |41, 54-\>58, 66-67, 184 |
| src/docker\_plugin/application/monitor.py         |      125 |        0 |       22 |        1 |     99% | 64-\>exit |
| **TOTAL**                                         | **1167** |    **5** |  **230** |    **3** | **99%** |           |

22 files skipped due to complete coverage.


## Setup coverage badge

Below are examples of the badges you can use in your main branch `README` file.

### Direct image

[![Coverage badge](https://raw.githubusercontent.com/Uno-Takashi/MiraBox-Docker-Plugin/python-coverage-comment-action-data/badge.svg)](https://htmlpreview.github.io/?https://github.com/Uno-Takashi/MiraBox-Docker-Plugin/blob/python-coverage-comment-action-data/htmlcov/index.html)

This is the one to use if your repository is private or if you don't want to customize anything.

### [Shields.io](https://shields.io) Json Endpoint

[![Coverage badge](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/Uno-Takashi/MiraBox-Docker-Plugin/python-coverage-comment-action-data/endpoint.json)](https://htmlpreview.github.io/?https://github.com/Uno-Takashi/MiraBox-Docker-Plugin/blob/python-coverage-comment-action-data/htmlcov/index.html)

Using this one will allow you to [customize](https://shields.io/endpoint) the look of your badge.
It won't work with private repositories. It won't be refreshed more than once per five minutes.

### [Shields.io](https://shields.io) Dynamic Badge

[![Coverage badge](https://img.shields.io/badge/dynamic/json?color=brightgreen&label=coverage&query=%24.message&url=https%3A%2F%2Fraw.githubusercontent.com%2FUno-Takashi%2FMiraBox-Docker-Plugin%2Fpython-coverage-comment-action-data%2Fendpoint.json)](https://htmlpreview.github.io/?https://github.com/Uno-Takashi/MiraBox-Docker-Plugin/blob/python-coverage-comment-action-data/htmlcov/index.html)

This one will always be the same color. It won't work for private repos. I'm not even sure why we included it.

## What is that?

This branch is part of the
[python-coverage-comment-action](https://github.com/marketplace/actions/python-coverage-comment)
GitHub Action. All the files in this branch are automatically generated and may be
overwritten at any moment.