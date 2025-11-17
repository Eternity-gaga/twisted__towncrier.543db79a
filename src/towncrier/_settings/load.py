# Copyright (c) Amber Brown, 2015
# See LICENSE for details.

from __future__ import annotations

import atexit
import dataclasses
import os
import re
import sys

from contextlib import ExitStack
from pathlib import Path
from typing import Any, Literal, Mapping, Sequence

from click import ClickException

from .._settings import fragment_types as ft


if sys.version_info < (3, 10):
    import importlib_resources as resources
else:
    from importlib import resources


if sys.version_info < (3, 11):
    import tomli as tomllib
else:
    import tomllib


re_resource_template = re.compile(r"[-\w.]+:[-\w.]+$")


@dataclasses.dataclass
class Config:
    sections: Mapping[str, str]
    types: Mapping[str, Mapping[str, Any]]
    template: str | tuple[str, str]
    start_string: str
    package: str = ""
    package_dir: str = "."
    single_file: bool = True
    filename: str = "NEWS.rst"
    directory: str | None = None
    version: str | None = None
    name: str = ""
    title_format: str | Literal[False] = ""
    issue_format: str | None = None
    underlines: Sequence[str] = ("=", "-", "~")
    wrap: bool = False
    all_bullets: bool = True
    orphan_prefix: str = "+"
    create_eof_newline: bool = True
    create_add_extension: bool = True
    ignore: list[str] | None = None
    issue_pattern: str = ""


class ConfigError(ClickException):
    def __init__(self, *args: str, **kwargs: str):
        self.failing_option = kwargs.get("failing_option")
        super().__init__(*args)


def load_config_from_options(
    directory: str | None, config_path: str | None
) -> tuple[str, Config]:
    """
    Load the configuration from a given directory or specific configuration file.

    Unless an explicit configuration file is given, traverse back from the given
    directory looking for a configuration file.

    Returns a tuple of the base directory and the parsed Config instance.
    """
    if config_path is None:
        return traverse_for_config(directory)

    config_path = os.path.abspath(config_path)

    # When a directory is provided (in addition to the config file), use it as the base
    # directory. Otherwise use the directory containing the config file.
    if directory is not None:
        base_directory = os.path.abspath(directory)
    else:
        base_directory = os.path.dirname(config_path)

    if not os.path.isfile(config_path):
        raise ConfigError(f"Configuration file '{config_path}' not found.")
    config = load_config_from_file(base_directory, config_path)

    return base_directory, config


def traverse_for_config(path: str | None) -> tuple[str, Config]:
    """
    Search for a configuration file in the current directory and all parent directories.

    Returns the directory containing the configuration file and the parsed configuration.
    """
    start_directory = directory = os.path.abspath(path or os.getcwd())
    while True:
        config = load_config(directory)
        if config is not None:
            return directory, config

        parent = os.path.dirname(directory)
        if parent == directory:
            raise ConfigError(
                f"No configuration file found.\nLooked back from: {start_directory}"
            )
        directory = parent


def load_config(directory: str) -> Config | None:
    towncrier_toml = os.path.join(directory, "towncrier.toml")
    pyproject_toml = os.path.join(directory, "pyproject.toml")

    if os.path.exists(towncrier_toml):
        config_file = towncrier_toml
    elif os.path.exists(pyproject_toml):
        config_file = pyproject_toml
    else:
        return None

    return load_config_from_file(directory, config_file)


def load_config_from_file(directory: str, config_file: str) -> Config:
    with open(config_file, "rb") as conffile:
        config = tomllib.load(conffile)

    return parse_toml(directory, config)


# Clean up possible temporary files on exit.
_file_manager = ExitStack()
atexit.register(_file_manager.close)


def parse_toml(base_path: str, config: Mapping[str, Any]) -> Config:
    """Parse TOML configuration and return a Config object."""
    # Get the towncrier config which might be under [tool.towncrier]
    towncrier_config = config.get("tool", {}).get("towncrier", config)

    # Required fields
    try:
        sections = towncrier_config["section"]
        template = towncrier_config["template"]
        start_string = towncrier_config["start_string"]
    except KeyError as e:
        raise ConfigError(f"Missing required configuration option: {e.args[0]}")

    # Process template which can be either a string or a package:resource format
    if isinstance(template, str):
        if re_resource_template.match(template):
            pkg, file = template.split(":", 1)
            if not _pkg_file_exists(pkg, file):
                raise ConfigError(f"Template file '{file}' not found in package '{pkg}'")
    elif isinstance(template, list) and len(template) == 2:
        template = tuple(template)
    else:
        raise ConfigError(
            "Template must be either a string or a list of two strings (package and file)"
        )

    # Process types configuration
    types = towncrier_config.get("types", ft.DEFAULT_TYPES)

    # Process package and package_dir
    package = towncrier_config.get("package", "")
    package_dir = towncrier_config.get("package_dir", ".")

    # Process file/directory configuration
    filename = towncrier_config.get("filename", "NEWS.rst")
    directory = towncrier_config.get("directory")
    single_file = towncrier_config.get("single_file", True)

    # Process version and name
    version = towncrier_config.get("version")
    name = towncrier_config.get("name", "")

    # Process formatting options
    title_format = towncrier_config.get("title_format", "")
    issue_format = towncrier_config.get("issue_format")
    underlines = towncrier_config.get("underlines", ("=", "-", "~"))
    wrap = towncrier_config.get("wrap", False)
    all_bullets = towncrier_config.get("all_bullets", True)
    orphan_prefix = towncrier_config.get("orphan_prefix", "+")

    # Process file creation options
    create_eof_newline = towncrier_config.get("create_eof_newline", True)
    create_add_extension = towncrier_config.get("create_add_extension", True)

    # Process ignore patterns
    ignore = towncrier_config.get("ignore")

    # Process issue pattern
    issue_pattern = towncrier_config.get("issue_pattern", "")

    return Config(
        sections=sections,
        types=types,
        template=template,
        start_string=start_string,
        package=package,
        package_dir=package_dir,
        single_file=single_file,
        filename=filename,
        directory=directory,
        version=version,
        name=name,
        title_format=title_format,
        issue_format=issue_format,
        underlines=underlines,
        wrap=wrap,
        all_bullets=all_bullets,
        orphan_prefix=orphan_prefix,
        create_eof_newline=create_eof_newline,
        create_add_extension=create_add_extension,
        ignore=ignore,
        issue_pattern=issue_pattern,
    )


def _pkg_file_exists(pkg: str, file: str) -> bool:
    """
    Check whether *file* exists within *pkg*.
    """
    return resources.files(pkg).joinpath(file).is_file()
