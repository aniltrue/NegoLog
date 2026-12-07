#!/usr/bin/env sh
# Create the NegoLog virtual environment and install NegoLog into it (macOS / Linux).
#
# Finds a supported Python (3.12 preferred, then 3.13, 3.11), creates .venv in the
# repository root and runs `python -m pip install -e .` there, which installs the
# dependencies listed in pyproject.toml. Running it again updates the environment.
#
# Usage:
#   ./install.sh                   runtime dependencies only
#   ./install.sh --dev             also install the test tools (pytest)
#   ./install.sh --docs            also install the documentation tools (Sphinx)
#   ./install.sh --python 3.11     use a specific supported version
#   ./install.sh --recreate        delete and rebuild an existing .venv
#   ./install.sh --install-python  install Python 3.12 if it is missing
#                                  (Homebrew on macOS, apt on Ubuntu/Debian, dnf on Fedora)
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
VENV="$ROOT/.venv"
VENV_PYTHON="$VENV/bin/python"
SUPPORTED="3.12 3.13 3.11"
DEFAULT="3.12"

WANTED=""
DEV=0
DOCS=0
RECREATE=0
INSTALL_PYTHON=0

usage() { awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"; }
step() { printf '==> %s\n' "$1"; }
fail() { printf 'Error: %s\n' "$1" >&2; exit 1; }

while [ $# -gt 0 ]; do
    case "$1" in
        --dev) DEV=1 ;;
        --docs) DOCS=1 ;;
        --recreate) RECREATE=1 ;;
        --install-python) INSTALL_PYTHON=1 ;;
        --python)
            [ $# -ge 2 ] || fail "--python needs a version, e.g. --python 3.12"
            WANTED="$2"; shift ;;
        -h|--help) usage; exit 0 ;;
        *) usage; fail "Unknown option: $1" ;;
    esac
    shift
done

if [ -n "$WANTED" ]; then
    case " $SUPPORTED " in
        *" $WANTED "*) ;;
        *) fail "Python $WANTED is not supported. Choose one of: $SUPPORTED" ;;
    esac
    CANDIDATES="$WANTED"
else
    CANDIDATES="$SUPPORTED"
fi
TARGET=${WANTED:-$DEFAULT}

py_version() {
    "$1" -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null || true
}

find_python() {
    for v in $1; do
        for name in "python$v" python3 python; do
            command -v "$name" >/dev/null 2>&1 || continue
            if [ "$(py_version "$name")" = "$v" ]; then
                command -v "$name"
                return 0
            fi
        done
    done
    return 1
}

as_root() {
    if [ "$(id -u)" -eq 0 ]; then "$@"; else sudo "$@"; fi
}

# Install Python $TARGET (and its venv module) with the system package manager.
install_python() {
    if command -v brew >/dev/null 2>&1; then
        step "Installing Python $TARGET with Homebrew"
        brew install "python@$TARGET"
    elif command -v apt-get >/dev/null 2>&1; then
        as_root apt-get update || fail "apt-get update failed; check the network or proxy settings and try again."
        # Prefer the requested version, then any other supported one the distribution ships.
        for v in $CANDIDATES; do
            if apt-cache show "python$v-venv" >/dev/null 2>&1; then
                step "Installing Python $v with apt"
                as_root apt-get install -y "python$v" "python$v-venv"
                return 0
            fi
        done
        fail "apt has no package for Python $CANDIDATES. On older Ubuntu releases enable the deadsnakes PPA first: sudo add-apt-repository ppa:deadsnakes/ppa"
    elif command -v dnf >/dev/null 2>&1; then
        step "Installing Python $TARGET with dnf"
        as_root dnf install -y "python$TARGET"
    else
        return 1
    fi
}

missing_python_help() {
    printf 'No supported Python (%s) was found.\n' "$CANDIDATES" >&2
    printf 'Rerun with --install-python, or install Python %s yourself and run this script again:\n' "$TARGET" >&2
    printf '  macOS:          brew install python@%s\n' "$TARGET" >&2
    printf '  Ubuntu/Debian:  sudo apt install python%s python%s-venv\n' "$TARGET" "$TARGET" >&2
    printf '  Fedora:         sudo dnf install python%s\n' "$TARGET" >&2
    printf '  Other:          https://www.python.org/downloads/\n' >&2
    exit 1
}

# Reuse an existing environment when it already runs a supported version.
if [ -x "$VENV_PYTHON" ] && [ "$RECREATE" -eq 0 ]; then
    CURRENT=$(py_version "$VENV_PYTHON")
    case " $CANDIDATES " in
        *" $CURRENT "*) step "Using existing .venv (Python $CURRENT). Pass --recreate to rebuild it." ;;
        *) step "Existing .venv uses Python '$CURRENT'; rebuilding it."; RECREATE=1 ;;
    esac
fi

if [ ! -x "$VENV_PYTHON" ] || [ "$RECREATE" -eq 1 ]; then
    PYTHON=$(find_python "$CANDIDATES" || true)
    if [ -z "$PYTHON" ]; then
        [ "$INSTALL_PYTHON" -eq 1 ] || missing_python_help
        install_python || missing_python_help
        PYTHON=$(find_python "$CANDIDATES" || true)
        [ -n "$PYTHON" ] || fail "Python $TARGET was installed but is not on PATH. Open a new terminal and run this script again."
    fi

    if [ -e "$VENV" ]; then
        step "Removing old .venv"
        rm -rf "$VENV"
    fi
    VERSION=$(py_version "$PYTHON")
    step "Creating .venv with Python $VERSION ($PYTHON)"
    if ! "$PYTHON" -m venv "$VENV"; then
        rm -rf "$VENV"
        # Debian/Ubuntu ship the venv module separately from the interpreter.
        if [ "$INSTALL_PYTHON" -eq 1 ] && command -v apt-get >/dev/null 2>&1; then
            step "Installing the venv module for Python $VERSION"
            as_root apt-get install -y "python$VERSION-venv"
            "$PYTHON" -m venv "$VENV" || fail "Could not create the virtual environment."
        else
            fail "Could not create the virtual environment. On Ubuntu/Debian run: sudo apt install python$VERSION-venv (or rerun with --install-python)."
        fi
    fi
fi

EXTRAS=""
if [ "$DEV" -eq 1 ]; then EXTRAS="dev"; fi
if [ "$DOCS" -eq 1 ]; then EXTRAS="${EXTRAS:+$EXTRAS,}docs"; fi
SPEC="$ROOT"
if [ -n "$EXTRAS" ]; then SPEC="$ROOT[$EXTRAS]"; fi

step "Upgrading pip"
"$VENV_PYTHON" -m pip install --upgrade pip

step "Installing NegoLog and its dependencies"
"$VENV_PYTHON" -m pip install -e "$SPEC"
"$VENV_PYTHON" -m pip check

printf '\nNegoLog is ready.\n'
printf 'Activate:         source .venv/bin/activate\n'
printf 'Run a tournament: .venv/bin/python run.py tournament_configurations/quickstart.yaml\n'
printf 'Start the web UI: .venv/bin/python app.py\n'
if [ "$DEV" -eq 1 ]; then printf 'Run the tests:    .venv/bin/python -m pytest -q tests\n'; fi
