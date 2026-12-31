#!/usr/bin/env bash
# Revisa Epic, sube los cambios y avisa con un issue si hay juegos nuevos.
set -euo pipefail
python epic_gratis.py
git add state.json docs/
if ! git diff --cached --quiet; then
  git commit -qm "Actualiza juegos gratis"
  git push -q
fi
if [ -f aviso.md ]; then
  gh issue create --title "$(head -1 aviso.md | sed 's/^# //')" --body-file aviso.md --assignee "$GITHUB_REPOSITORY_OWNER"
  rm -f aviso.md
fi
