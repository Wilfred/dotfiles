#!/usr/bin/env python3

import os
import sys

# ANSI colour codes, only used when stdout is a terminal.
if sys.stdout.isatty():
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    CYAN = "\033[36m"
    RESET = "\033[0m"
else:
    GREEN = YELLOW = CYAN = RESET = ""


def display_path(path):
    """Abbreviate the user's home directory to ~ for more concise output."""
    home_path = os.path.expanduser("~")
    if path == home_path:
        return "~"
    if path.startswith(home_path + os.sep):
        return "~" + path[len(home_path) :]
    return path


def colour_status(status):
    if status in ("linked", "relinked"):
        colour = GREEN
    elif status == "already linked":
        colour = CYAN
    else:
        # skipped for some reason
        colour = YELLOW

    return "%s%s%s" % (colour, status, RESET)


class FileExists(OSError):
    pass


DOTFILES_PATH = os.path.dirname(os.path.realpath(__file__))


def points_into_dotfiles(link_path):
    """Is this a symlink to somewhere inside this repository?"""
    destination = os.path.join(os.path.dirname(link_path), os.readlink(link_path))
    destination = os.path.normpath(destination)
    return os.path.commonpath([destination, DOTFILES_PATH]) == DOTFILES_PATH


def create_symlink(source_path, target, overwrite=False):
    """Symlink target to source_path, returning a status string.

    Existing symlinks into this repository are always replaced.
    """
    status = "linked"

    if os.path.islink(target) and os.readlink(target) == source_path:
        raise FileExists("already linked")

    if os.path.islink(target) and points_into_dotfiles(target):
        os.unlink(target)
        status = "relinked"

    elif os.path.exists(target):
        if overwrite:
            os.unlink(target)
        elif os.path.islink(target):
            raise FileExists("skipped, symlink to %s" % os.readlink(target))
        elif os.path.isdir(target):
            raise FileExists("skipped, directory")
        else:
            raise FileExists("skipped, plain file")

    elif os.path.islink(target):
        # It's a broken symlink.
        if overwrite:
            os.unlink(target)
        else:
            raise FileExists("skipped, broken symlink")

    target_parent = os.path.dirname(target)
    if not os.path.exists(target_parent):
        os.makedirs(target_parent)

    os.symlink(source_path, target)
    return status


# Files in this repository named dot_foo are linked to ~/.foo.
DOT_PREFIX = "dot_"


def target_name(file_name):
    """The name in the home directory for a top-level file in this repo."""
    return "." + file_name[len(DOT_PREFIX) :]


def is_ignored_file(file_name):
    """Files that are never worth symlinking, wherever they occur."""
    # emacs backup files
    if file_name.startswith(".#") or file_name.endswith("~"):
        return True

    # macOS directory metadata
    if file_name == ".DS_Store":
        return True

    # python bytecode from this repo
    if file_name == "__pycache__":
        return True

    return False


def is_configuration_file(path):
    file_name = os.path.basename(path)

    if is_ignored_file(file_name):
        return False

    return file_name.startswith(DOT_PREFIX)


def get_configuration_file_names(path):
    for file_name in sorted(os.listdir(path)):
        absolute_path = os.path.join(path, file_name)

        if not is_configuration_file(absolute_path):
            continue

        if os.path.isdir(absolute_path):
            for nested_file_name in sorted(os.listdir(absolute_path)):
                if is_ignored_file(nested_file_name):
                    continue
                yield os.path.join(file_name, nested_file_name)
        else:
            yield file_name


def link_configuration(source_path, target, overwrite=False):
    if (
        os.path.isdir(source_path)
        and os.path.isdir(target)
        and not os.path.islink(target)
    ):
        for file_name in sorted(os.listdir(source_path)):
            if not is_ignored_file(file_name):
                yield from link_configuration(
                    os.path.join(source_path, file_name),
                    os.path.join(target, file_name),
                    overwrite,
                )
        return

    try:
        status = create_symlink(source_path, target, overwrite)
    except FileExists as e:
        status = str(e)
    yield target, status


if __name__ == "__main__":
    home_path = os.path.expanduser("~")

    dotfiles_path = DOTFILES_PATH

    overwrite = False
    if "--force" in sys.argv:
        overwrite = True

    for file_name in get_configuration_file_names(dotfiles_path):
        source_path = os.path.join(dotfiles_path, file_name)
        target_path = os.path.join(home_path, target_name(file_name))

        for target, status in link_configuration(source_path, target_path, overwrite):
            print("%s: %s" % (display_path(target), colour_status(status)))

    # Symlink files from bin directory to ~/bin
    bin_source_dir = os.path.join(dotfiles_path, "bin")
    bin_target_dir = os.path.join(home_path, "bin")

    for file_name in sorted(os.listdir(bin_source_dir)):
        if is_ignored_file(file_name):
            continue

        source_path = os.path.join(bin_source_dir, file_name)
        target_path = os.path.join(bin_target_dir, file_name)

        try:
            status = create_symlink(source_path, target_path, overwrite)
            print("%s: %s" % (display_path(target_path), colour_status(status)))
        except FileExists as e:
            print("%s: %s" % (display_path(target_path), colour_status(str(e))))
