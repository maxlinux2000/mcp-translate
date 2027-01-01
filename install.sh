#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
# install.sh [--home CARPETA] [--no-service] [--no-models] [-y]
here=$(cd "$(dirname "$0")" && pwd) || exit 1
exec "${KASAII_PYTHON:-python3}" -X utf8 "$here/tools/install.py" "$@"
