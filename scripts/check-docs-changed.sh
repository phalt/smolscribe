#!/bin/sh
# Fail when a pull request changes src/ but no docs page. The no-docs label skips this check.
changed=$(git diff --name-only "$1"...HEAD)
echo "$changed" | grep -q '^src/' || exit 0
echo "$changed" | grep '^docs/' | grep -qv '^docs/CHANGELOG.md$' && exit 0
echo "This pull request changes src/ but no page in docs/. Update the page for the feature, or add the no-docs label."
exit 1
