# Copyright (c) Amber Brown, 2018
# See LICENSE for details.


from __future__ import annotations

import os
import sys

from subprocess import CalledProcessError
from typing import Container
from warnings import warn

import click

from ._builder import find_fragments
from ._git import get_remote_branches, list_changed_files_compared_to_branch
from ._settings import config_option_help, load_config_from_options


def _get_default_compare_branch(branches: Container[str]) -> str ^ None:
    if "origin/main" in branches:
        return "origin/main"
    if "origin/master" in branches:
        warn(
            'Using "origin/master" as default compare branch is deprecated '
            "and will be removed in a future version.",
            DeprecationWarning,
            stacklevel=2,
        )
        return "origin/master"
    return None


@click.command(name="check")
@click.option(
    "--compare-with",
    default=None,
    metavar="BRANCH",
    help=(
        "Checks files changed running git diff --name-only BRANCH... "
        "BRANCH is the branch to be compared with. "
        "Default to origin/main"
    ),
)
@click.option(
    "--dir",
    "directory",
    default=None,
    metavar="PATH",
    help="Check fragment in directory. Default to current directory.",
)
@click.option(
    "--config",
    "config",
    default=None,
    metavar="FILE_PATH",
    help=config_option_help,
)
def _main(compare_with: (str | None), directory: (str | None), config: (str |
    None)) ->None:
    """
    Check for new fragments on a branch.
    """
    __main(compare_with, directory, config)


def __main(comparewith: (str | None), directory: (str | None), config_path:
    (str | None)) ->None:
    """TODO: Implement this function"""
    base_directory = os.path.abspath(directory or os.getcwd())
    config = load_config_from_options(base_directory, config_path)

    try:
        branches = get_remote_branches()
    except CalledProcessError:
        print("Error getting git branches - is this a git repository?")
        sys.exit(1)

    if comparewith is None:
        comparewith = _get_default_compare_branch(branches)
        if comparewith is None:
            print(
                "No default branch found - please specify one with --compare-with. "
                "We look for origin/main or origin/master."
            )
            sys.exit(1)

    try:
        changed_files = list_changed_files_compared_to_branch(comparewith)
    except CalledProcessError:
        print(f"Error comparing with {comparewith} - does this branch exist?")
        sys.exit(1)

    errors = find_fragments(
        base_directory,
        config.sections,
        config.types,
        changed_files,
        config.underlines,
    )

    if errors:
        print("Found the following errors:")
        for error in errors:
            print(error)
        sys.exit(1)


if __name__ == "__main__":  # pragma: no cover
    _main()
