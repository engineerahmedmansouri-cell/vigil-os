# VIGIL OS prompt: two lines, the machine first, then the command line.
# Colours are VIGIL's own: dim ink for the machine, the accent for the prompt
# glyph. Readable with no colour at all, because every segment is labelled in
# words.
case "$PS1" in
  *VIGIL*) ;;                       # already set, do not stack
  *)
    if [ -n "${BASH_VERSION:-}" ]; then
      __vigil_accent='\[\033[38;5;208m\]'
      __vigil_dim='\[\033[38;5;244m\]'
      __vigil_off='\[\033[0m\]'
      PS1="${__vigil_dim}\u@\h${__vigil_off} ${__vigil_dim}\w${__vigil_off}\n${__vigil_accent}\$${__vigil_off} "
    fi
    ;;
esac

# A command that is not installed names the package that provides it.
#
# The shell should be able to answer "which package", not only "not found": on a
# security distribution the tools are the point, and a name you cannot place is
# the most common way a session stalls. One line out, then the normal failure.
#
# Cost: nothing until it fires. The search index (apt-file's Contents, roughly
# 100-200 MB on disk) is read only when a command is missing and only if the
# package that carries it is installed; without it the answer is the package
# name match, and without that the honest "I do not know".
if [ -n "${BASH_VERSION:-}" ] && [ -z "${VIGIL_NO_SUGGEST:-}" ]; then
  command_not_found_handle() {
    local cmd="$1" pkg=""
    printf 'vigil: %s is not installed\n' "$cmd" >&2
    if command -v apt-file >/dev/null 2>&1; then
      pkg=$(apt-file search -x "/(usr/)?(s?bin/)?${cmd}$" 2>/dev/null | head -n 1 | cut -d: -f1)
    fi
    if [ -z "$pkg" ]; then
      pkg=$(apt-cache --names-only search "^${cmd}$" 2>/dev/null | head -n 1 | cut -d' ' -f1)
    fi
    if [ -n "$pkg" ]; then
      printf 'vigil: the package is %s  ·  sudo apt install %s\n' "$pkg" "$pkg" >&2
    else
      printf 'vigil: no package in the index provides that name (apt-file update, or check the spelling)\n' >&2
    fi
    return 127
  }
fi
