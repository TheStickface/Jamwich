#!/bin/sh
# @@JAM_NAME@@ launcher. Run: sh launcher.sh [play|editor|setup|help]
# You may edit this file in a PR. To add an option: add a case below and a line under help.
# No other shell script is accepted.
cd "${0%/*}" || exit 1
OPTION="${1:-play}"

case "$OPTION" in
  play)
    python3 -m jamwitch play
    ;;
  editor)
    python3 -m jamwitch editor
    ;;
  setup)
    python3 -m pip install -r requirements-jam.txt && python3 -m jamwitch provision
    ;;
  help)
    echo "  sh launcher.sh           Play the game"
    echo "  sh launcher.sh editor    Open the project in the editor"
    echo "  sh launcher.sh setup     Install or repair the engine and the jam tools"
    echo "  sh launcher.sh help      Show this list"
    ;;
  *)
    echo "Unknown option: $OPTION"
    exit 1
    ;;
esac
