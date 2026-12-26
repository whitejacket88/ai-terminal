# The same marks as integration.bash (OSC 133), for zsh. Loaded after your own .zshrc.
typeset -g __ct_k=$CT_NONCE __ct_box=$CT_BOX __ct_last=; unset CT_NONCE CT_BOX    # marks without this key are ignored: a printed file can't fake a block
__ct_done() {
  local e=$? v=${VIRTUAL_ENV##*/}
  printf '\e]133;D;%s;v=%s;k=%s\a' $e "${v//[^a-zA-Z0-9._-]/}" $__ct_k
}
if [[ -n $__ct_box ]]; then         # the app has its own input box: no prompt text, and each command starts on a clean screen
  setopt no_prompt_sp
  __ct_wrap() {
    PROMPT=$'%{\e]133;B;k='$__ct_k$'\a%}' PROMPT2=$'%{\e]133;Q;k='$__ct_k$'\a%}' RPROMPT= RPROMPT2=
  }
  __ct_start() { printf '\e]133;C;k=%s\a\e[H\e[2J\e[3J' $__ct_k; }
else
  setopt transient_rprompt; PROMPT_EOL_MARK=      # both would end up in the text of a block
  __ct_wrap() {                     # last: prompts that are rebuilt every time (starship and others) keep the marks
    [[ $PROMPT == *'133;B;'* ]] || PROMPT=$'%{\e]133;A;k='$__ct_k$'\a%}'$PROMPT$'%{\e]133;B;k='$__ct_k$'\a%}'
  }
  __ct_start() { printf '\e]133;C;c=%s;k=%s\a' "$(print -r -- "$1" | /usr/bin/base64 | /usr/bin/tr -d '\n')" $__ct_k; }
fi
. "${${(%):-%x}:A:h}/agents.sh"
__ct_names() {                      # your aliases and functions, so they aren't mistaken for the start of a sentence
  emulate -L zsh
  local n=${(F)${(@)${(@k)aliases}:#_*}}$'\n'${(F)${(@)${(@k)functions}:#_*}}$'\n'${(F)${(@k)builtins}}$'\n'${(F)${(@k)reswords}}
  [[ $n == $__ct_last ]] || { __ct_last=$n; printf '\e]133;N;%s;k=%s\a' "$(print -r -- $n | /usr/bin/base64 | /usr/bin/tr -d '\n')" $__ct_k; }
}
zmodload zsh/parameter
precmd_functions=(__ct_done $precmd_functions __ct_wrap __ct_names)
preexec_functions+=(__ct_start)
