# zsh reads its start files from this folder (ZDOTDIR). Each one loads yours; after .zshrc, ZDOTDIR is yours again.
__ct_dir=$ZDOTDIR
if [[ -n $CT_ZDOTDIR ]]; then ZDOTDIR=$CT_ZDOTDIR; else unset ZDOTDIR; fi
unset CT_ZDOTDIR
[[ -f ${ZDOTDIR:-$HOME}/.zshenv ]] && . "${ZDOTDIR:-$HOME}/.zshenv"
__ct_yours=${ZDOTDIR-}
ZDOTDIR=$__ct_dir
