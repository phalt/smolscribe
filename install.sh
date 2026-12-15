#!/bin/sh
# Install or upgrade smolscribe with uv.
#
#   curl -fsSL https://smolscribe.dev/install.sh | sh
#   curl -fsSL https://smolscribe.dev/install.sh | sh -s -- 0.1.0
#
# The optional argument pins a version. SMOLSCRIBE_SOURCE installs from another
# source that `uv tool install` accepts, such as a git URL or a local folder.
#
# All logic is inside main, which runs on the last line. A truncated download
# therefore runs nothing.

set -eu

PYTHON_VERSION=3.12
UV_INSTALLER=https://astral.sh/uv/install.sh
# L8 sets this to yes. Until then, only SMOLSCRIBE_SOURCE installs run on Linux.
LINUX_READY=no

say() {
    printf '%s\n' "$*"
}

fail() {
    printf 'error: %s\n' "$*" >&2
    exit 1
}

check_platform() {
    os=$(uname -s)
    arch=$(uname -m)
    case "$os $arch" in
        "Darwin arm64") check_macos ;;
        "Linux x86_64") check_linux ;;
        *) fail "smolscribe needs a Mac with Apple silicon or Linux on x86_64. This system is $os $arch." ;;
    esac
}

check_macos() {
    macos=$(sw_vers -productVersion)
    major=${macos%%.*}
    rest=${macos#"$major"}
    rest=${rest#.}
    minor=${rest%%.*}
    minor=${minor:-0}
    if [ "$major" -lt 14 ] || { [ "$major" -eq 14 ] && [ "$minor" -lt 2 ]; }; then
        fail "smolscribe needs macOS 14.2 or later. This Mac has macOS $macos."
    fi
}

check_linux() {
    if [ "$LINUX_READY" != yes ] && [ -z "${SMOLSCRIBE_SOURCE:-}" ]; then
        fail "smolscribe does not support Linux yet."
    fi
    check_audio_tools
}

check_audio_tools() {
    missing=""
    for tool in parec pactl; do
        command -v "$tool" > /dev/null 2>&1 || missing="$missing $tool"
    done
    [ -z "$missing" ] && return
    fail "smolscribe needs parec and pactl to record audio. Missing:$missing. Install them with:
  $(audio_tools_command)
Then run this installer again."
}

audio_tools_command() {
    ids=""
    if [ -r "${OS_RELEASE:-/etc/os-release}" ]; then
        ids=$(. "${OS_RELEASE:-/etc/os-release}" && printf '%s %s' "${ID:-}" "${ID_LIKE:-}")
    fi
    for id in $ids; do
        case $id in
            debian | ubuntu) say "sudo apt install pulseaudio-utils"; return ;;
            fedora | rhel) say "sudo dnf install pulseaudio-utils"; return ;;
            arch) say "sudo pacman -S libpulse"; return ;;
        esac
    done
    say "the pulseaudio-utils package (libpulse on Arch) from your package manager"
}

check_user() {
    if [ "$(id -u)" -eq 0 ]; then
        fail "Do not run this script as root or with sudo."
    fi
}

package_spec() {
    version=${1:-}
    source=${SMOLSCRIBE_SOURCE:-}
    if [ -n "$source" ] && [ -n "$version" ]; then
        fail "Give a version or SMOLSCRIBE_SOURCE, not both."
    fi
    if [ -n "$source" ]; then
        say "$source"
        return
    fi
    if [ -z "$version" ]; then
        say smolscribe
        return
    fi
    version=${version#v}
    case $version in
        "" | *[!0-9A-Za-z.+-]*) fail "Not a version: $1" ;;
    esac
    say "smolscribe==$version"
}

find_uv() {
    if command -v uv > /dev/null 2>&1; then
        command -v uv
        return
    fi
    for dir in "${UV_INSTALL_DIR:-}" "${XDG_BIN_HOME:-}" "$HOME/.local/bin" "$HOME/.cargo/bin"; do
        if [ -n "$dir" ] && [ -x "$dir/uv" ]; then
            say "$dir/uv"
            return
        fi
    done
}

install_uv() {
    say "uv is not installed. Running the official uv installer:"
    say "  curl -LsSf $UV_INSTALLER | UV_NO_MODIFY_PATH=1 sh"
    say "UV_NO_MODIFY_PATH=1 stops it from changing your shell profile."
    curl -LsSf "$UV_INSTALLER" | UV_NO_MODIFY_PATH=1 sh
}

path_hint() {
    shown=$(printf '%s' "$1" | sed "s|^$HOME|\$HOME|")
    case ${SHELL:-} in
        */fish)
            say "  fish_add_path \"$shown\""
            ;;
        */bash)
            say "Add this line to $(bash_profile), then open a new terminal:"
            say "  export PATH=\"$shown:\$PATH\""
            ;;
        *)
            say "Add this line to ~/.zshrc, then open a new terminal:"
            say "  export PATH=\"$shown:\$PATH\""
            ;;
    esac
}

bash_profile() {
    if [ "$(uname -s)" = Linux ]; then
        say "~/.bashrc"
    else
        say "~/.bash_profile"
    fi
}

next_steps() {
    say ""
    say "Next steps:"
    if [ "$(uname -s)" = Linux ]; then
        next_steps_linux
    else
        next_steps_macos
    fi
    say ""
    say "Docs: https://docs.smolscribe.dev"
}

next_steps_linux() {
    say "  1. Run: smolscribe doctor"
    say "  2. Use headphones on calls."
    say "  3. Run smolscribe and press s to download the speech model."
    say "  4. For summaries, install Ollama: curl -fsSL https://ollama.com/install.sh | sh"
}

next_steps_macos() {
    say "  1. Run: smolscribe doctor"
    say "  2. In System Settings > Privacy & Security, give your terminal app:"
    say "     - Microphone"
    say "     - Screen & System Audio Recording > System Audio Recording Only"
    say "  3. Run smolscribe and press s to download the speech model."
    if command -v brew > /dev/null 2>&1; then
        say "  4. For summaries, install Ollama: brew install ollama"
    else
        say "  4. For summaries, install Ollama: https://ollama.com/download"
    fi
}

main() {
    check_user
    check_platform
    spec=$(package_spec "$@")

    uv=$(find_uv)
    if [ -z "$uv" ]; then
        install_uv
        uv=$(find_uv)
        [ -n "$uv" ] || fail "uv is still not found after its installer ran."
    fi
    say "Using uv: $uv"

    say "Installing $spec"
    "$uv" tool install --upgrade --python "$PYTHON_VERSION" "$spec"

    bin_dir=$("$uv" tool dir --bin)
    "$bin_dir/smolscribe" --version

    case ":$PATH:" in
        *":$bin_dir:"*) ;;
        *)
            say ""
            say "$bin_dir is not on your PATH."
            path_hint "$bin_dir"
            ;;
    esac

    next_steps
}

main "$@"
