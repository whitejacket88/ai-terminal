if [[ -n $__ct_yours ]]; then ZDOTDIR=$__ct_yours; else unset ZDOTDIR; fi
[[ $HISTFILE == $__ct_dir/* ]] && HISTFILE=${ZDOTDIR:-$HOME}/.zsh_history     # macOS's /etc/zshrc went by our folder
[[ -f ${ZDOTDIR:-$HOME}/.zshrc ]] && . "${ZDOTDIR:-$HOME}/.zshrc"
. "$__ct_dir/../integration.zsh"
unset __ct_dir __ct_yours
