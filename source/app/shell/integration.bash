# Loaded instead of ~/.bashrc by the app (bash --rcfile). Loads your own setup, then adds invisible
# marks (OSC 133) around each prompt and command, so the app can show commands as blocks.
[ -f /etc/bash.bashrc ] && . /etc/bash.bashrc
if [[ $OSTYPE == darwin* ]]; then     # on macOS a terminal's shell is a login shell: that is where Homebrew sets PATH
  [ -f /etc/profile ] && . /etc/profile
  for __ct_f in ~/.bash_profile ~/.bash_login ~/.profile ~/.bashrc; do [ -f "$__ct_f" ] && { . "$__ct_f"; break; }; done; unset __ct_f
else
  [ -f ~/.bashrc ] && . ~/.bashrc
fi
__ct_k=$CT_NONCE; __ct_box=$CT_BOX; unset CT_NONCE CT_BOX    # marks without this key are ignored: a printed file can't fake a block
__ct_done() {
  local e=$? v=${VIRTUAL_ENV##*/}
  printf '\e]133;D;%s;v=%s;k=%s\a' "$e" "${v//[^a-zA-Z0-9._-]/}" "$__ct_k"; __ct_n=0
  return $e
}
if [ -n "$__ct_box" ]; then         # the app has its own input box: no prompt text, and each command starts on a clean screen
  __ct_clear=$'\e[H\e[2J\e[3J'; __ct_n=0
  __ct_wrap() {
    local e=$?
    PS1='\[\e]133;B;k='$__ct_k'\a\]'; PS2='\[\e]133;Q;k='$__ct_k'\a\]'
    # several pasted commands run as one block: only the first one clears
    PS0='\e]133;C;k='$__ct_k'\a${__ct_clear:$((__ct_n++ ? 99 : 0))}'
    return $e
  }
else
  __ct_wrap() {                     # last: prompts that are rebuilt every time (starship and others) keep the marks
    local e=$?
    case $PS1 in *'133;B;'*) ;; *) PS1='\[\e]133;A;k='$__ct_k'\a\]'$PS1'\[\e]133;B;k='$__ct_k'\a\]' ;; esac
    case $PS0 in *'133;C;'*) ;; *) PS0=$PS0'\e]133;C;k='$__ct_k'\a' ;; esac
    return $e
  }
fi
. "${BASH_SOURCE[0]%/*}/agents.sh"
__ct_names() {                      # your aliases and functions, so they aren't mistaken for the start of a sentence
  local e=$? n; n=$(compgen -abk -A function | grep -v '^_' | base64 | tr -d '\n')
  [ "$n" = "$__ct_last" ] || { __ct_last=$n; printf '\e]133;N;%s;k=%s\a' "$n" "$__ct_k"; }
  return $e
}
# Element 0 stays the user's: Kali's .bashrc overwrites it while it runs.
[ "${#PROMPT_COMMAND[@]}" -eq 0 ] && PROMPT_COMMAND=(:)
PROMPT_COMMAND+=(__ct_done __ct_wrap __ct_names)
