#!/bin/sh
# Derived from https://github.com/subils/Comeback (MIT, Gsubils).
exec 2>/dev/null
input=$(cat)

field() {
  case $input in *"\"$1\":\""*) ;; *) return ;; esac
  v=${input#*"\"$1\":\""}
  printf %s "${v%%\"*}"
}

event=$(field hook_event_name)
id=$(field session_id)
log() {
  level=$1 msg=$2
  shift 2
  dotlog claude-resume "$level" "$msg" pid="$PPID" event="$event" session="$id" "$@"
}

[ -n "$OSC7577_TOKEN" ] || { log debug "skipped: no OSC7577_TOKEN"; exit 0; }
[ -z "$CLAUDE_ENV_FILE" ] || echo 'unset OSC7577_TOKEN' >>"$CLAUDE_ENV_FILE"

# hooks.json must exec this script: $PPID is then the claude process, which owns the record.
tty=$(ps -o tty= -p "$PPID" | tr -d ' ')
case $tty in '' | \?*) log info "skipped: claude has no tty"; exit 0 ;; esac

b64() { printf %s "$1" | base64 -w0; }
send() {
  body="pid=$PPID:time=$(date +%s):$1"
  shift
  mac=$(printf '%s:%s' "$body" "$OSC7577_TOKEN" | sha256sum)
  if printf '\033]7577;%s:mac=%s\033\\' "$body" "${mac%% *}" >"/dev/$tty"; then
    log info "$@" tty="$tty"
  else
    log error "failed to write report" tty="$tty"
  fi
}

if [ "$event" = SessionEnd ]; then
  reason=$(field reason)
  # Only a deliberate quit clears; a shutdown must leave the record for the next start.
  case $reason in
  prompt_input_exit | logout) send clear=1 "cleared record" reason="$reason" ;;
  *) log info "kept record" reason="$reason" ;;
  esac
  exit 0
fi

case $id in '' | *[!0-9a-f-]*) log warn "skipped: no valid session_id"; exit 0 ;; esac

# A fresh session has no transcript at SessionStart and can't be resumed yet;
# at UserPromptSubmit it may still be unwritten, so don't check there.
resume=$id
[ "$event" != SessionStart ] || [ -e "$(field transcript_path)" ] || resume=
argv=$(b64 claude)
[ -n "$resume" ] && argv="$argv,$(b64 --resume),$(b64 "$resume")"
dir=${CLAUDE_PROJECT_DIR:-$PWD}
send "argv=$argv:cwd=$(b64 "$dir")" "sent record" command="claude${resume:+ --resume $resume}" cwd="$dir"
