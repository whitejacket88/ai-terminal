# complete.bash <command line up to the cursor>: what Tab would offer, one per line, using the system's bash-completion.
for d in /usr /opt/homebrew /usr/local /opt/local; do
  . $d/share/bash-completion/bash_completion 2>/dev/null && found=1 && break
done
[ -n "$found" ] || exit 0
COMP_WORDBREAKS=${COMP_WORDBREAKS//[:=]/}
COMP_LINE=$1 COMP_POINT=${#1} COMP_TYPE=9 COMP_KEY=9
read -ra COMP_WORDS <<<"$1"
[[ $1 == *[[:space:]] ]] && COMP_WORDS+=("")
COMP_CWORD=$((${#COMP_WORDS[@]} - 1))
c=${COMP_WORDS[0]##*/}
{ _comp_load -- "$c" || _comp_load "$c" || _completion_loader "$c"; } >/dev/null 2>&1
spec=$(complete -p -- "$c" 2>/dev/null) || exit 0
if [[ $spec =~ \ -F\ ([^ ]+) ]]; then
  "${BASH_REMATCH[1]}" "$c" "${COMP_WORDS[COMP_CWORD]}" "${COMP_WORDS[COMP_CWORD-1]}" >/dev/null 2>&1
  printf '%s\n' "${COMPREPLY[@]}"
fi
