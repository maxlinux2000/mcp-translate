#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
# start-mcp-translate.sh: arranca el servidor en primer plano
cd "$(dirname "$0")" || exit 1
exec ./.venv/bin/python -X utf8 src/server.py "$@"
