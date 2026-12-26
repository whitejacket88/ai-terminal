# For bash and zsh. An agent that you start yourself is told about this app too (soul.md, Settings -> Soul).
# Only when it starts as an agent: "claude mcp list" and the like stay as they are. Your own alias or function of that name wins.
__ct_agent() {
  local n=$1 s=; shift
  case ${1-} in ''|-*|*' '*) [ -r "$CT_SOUL.$n" ] && s=$(cat "$CT_SOUL.$n") ;; esac
  case " $* " in *' --append-system-prompt'*|*developer_instructions*|*' --rules'*) s= ;; esac
  [ -z "$s" ] && { command "$n" "$@"; return; }
  case $n in
    claude)
      case " $* " in *' --settings'*) ;; *) [ -r "$CT_SOUL.settings" ] && set -- --settings "$CT_SOUL.settings" "$@" ;; esac    # for a conversation that you resume
      command claude --append-system-prompt "$s" "$@" ;;
    codex) command codex -c "$s" "$@" ;;
    grok) command grok --rules "$s" "$@" ;;
  esac
}
if [ -n "$CT_SOUL" ]; then
  for __ct_n1 in claude codex grok; do
    alias "$__ct_n1" >/dev/null 2>&1 || typeset -f "$__ct_n1" >/dev/null 2>&1 || eval "$__ct_n1() { __ct_agent $__ct_n1 \"\$@\"; }"
  done; unset __ct_n1
  case ":$PATH:" in ":${CT_SOUL%/*}/bin:"*) ;; *) PATH="${CT_SOUL%/*}/bin:$PATH" ;; esac      # start files can put other folders first
fi
