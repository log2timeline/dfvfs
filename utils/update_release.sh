#!/bin/bash
#
# Script that makes changes in preparation of a new release, such as updating
# the version and documentation.

VERSION=$(date -u +"%Y%m%d")

# Update the Python module version.
sed "s/__version__ = \"[0-9]*\"/__version__ = \"${VERSION}\"/" -i dfvfs/__init__.py

# Update the version in the pyproject configuration.
sed "s/version = \"[0-9]*\"/version = \"${VERSION}\"/" -i pyproject.toml

# Ensure shebangs of Python scripts are consistent.
find dfvfs docs tests utils run_tests.py -name '*.py' -exec sed '1s?^#!.*$?#!/usr/bin/env python3?' -i {} \;

# Update the version in the dpkg configuration files.
DPKG_DATE=$(date -R)

cat > config/dpkg/changelog << EOT
dfvfs (${VERSION}-1) unstable; urgency=low

  * Auto-generated

 -- Log2Timeline maintainers <log2timeline-maintainers@googlegroups.com>  ${DPKG_DATE}
EOT

# Regenerate the supported formats documentation.
SUPPORTED_FORMATS="docs/sources/Supported-formats.md"

if ! PYTHONPATH=. ./utils/export_supported_formats.py > "${SUPPORTED_FORMATS}.tmp"
then
  rm -f "${SUPPORTED_FORMATS}.tmp"
  exit 1
fi
mv "${SUPPORTED_FORMATS}.tmp" "${SUPPORTED_FORMATS}"

# Regenerate the API documentation.
tox -edocs
