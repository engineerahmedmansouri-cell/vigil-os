# VIGIL OS prompt: two lines, the machine first, then the command line.
# Colours come from the Kali-Dark palette the desktop uses, so a terminal and
# the rest of the system look like one thing. Readable with no colour at all,
# because every segment is labelled in words.
case "$PS1" in
  *VIGIL*) ;;                       # already set, do not stack
  *)
    if [ -n "${BASH_VERSION:-}" ]; then
      __vigil_blue='\[\033[38;5;33m\]'
      __vigil_dim='\[\033[38;5;244m\]'
      __vigil_off='\[\033[0m\]'
      PS1="${__vigil_dim}\u@\h${__vigil_off} ${__vigil_dim}\w${__vigil_off}\n${__vigil_blue}\$${__vigil_off} "
    fi
    ;;
esac
