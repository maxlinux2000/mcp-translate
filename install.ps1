# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
# install.ps1 [-Target CARPETA] [-NoService] [-NoModels]
param([string]$Target, [switch]$NoService, [switch]$NoModels, [switch]$y)
$py = if ($env:KASAII_PYTHON) { $env:KASAII_PYTHON } else { 'python' }
$opts = @('-X', 'utf8', (Join-Path $PSScriptRoot 'tools\install.py'))
if ($Target) { $opts += @('--home', $Target) }
if ($NoModels) { $opts += '--no-models' }
& $py @opts
exit $LASTEXITCODE
