# Dark Nexus OS — shell defaults
export HISTSIZE=20000
export SAVEHIST=20000
setopt hist_ignore_dups share_history autocd
source /usr/share/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh 2>/dev/null
source /usr/share/zsh-autosuggestions/zsh-autosuggestions.zsh 2>/dev/null

PROMPT='%F{208}%n@dnx%f %F{39}%~%f %F{240}❯%f '

alias ll='eza -la --group-directories-first --icons'
alias ls='eza --icons'
alias cat='bat --style=plain'
alias grep='rg'
alias ports='ss -tulpn'
alias myip='curl -s https://ifconfig.me; echo'
alias listen='sudo tcpdump -i any -nn -s0 -A'
alias serve='python3 -m http.server 8000'
alias cheat='dnx help'
alias status='dnx status'
