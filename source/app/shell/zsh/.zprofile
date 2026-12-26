if [[ -n $__ct_yours ]]; then ZDOTDIR=$__ct_yours; else unset ZDOTDIR; fi
[[ -f ${ZDOTDIR:-$HOME}/.zprofile ]] && . "${ZDOTDIR:-$HOME}/.zprofile"
__ct_yours=${ZDOTDIR-}
ZDOTDIR=$__ct_dir
