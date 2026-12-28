#!/bin/sh
# @@JAM_NAME@@ launcher. Run: sh launcher.sh [play|editor|setup|help]
# You may edit this file in a PR. To add an option: add a case below and a line under help.
# No other shell script is accepted.
case "$0" in */*) cd "${0%/*}" || exit 1 ;; esac
OPTION="${1:-play}"

case "$OPTION" in
  play)
    python3 -m jamwich play
    ;;
  editor)
    python3 -m jamwich editor
    ;;
  setup)
    python3 -m pip install -r requirements-jam.txt || exit 1
    if python3 -m jamwich join; then
      echo "Setup finished. Run sh launcher.sh to play."
    else
      echo "Setup is not finished. Fix what is listed above, then run sh launcher.sh setup again."
      echo "If the engine is installed, you can already play: sh launcher.sh"
      exit 1
    fi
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
