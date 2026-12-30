#!/bin/sh
# Work on a borrowed Linux computer and leave nothing behind. Copy this file there, then:
#
#   sh guest.sh start ~/bob 08:30          makes the folder, and stops everything and deletes it at 08:30
#   sh ~/bob/guest.sh run uv run ...       runs something. What it writes to the home and temp folders stays in ~/bob
#   sh ~/bob/guest.sh end                  stops what was started with run and deletes the folder now
#
# Fetch the results first: `python tools/not_in_git.py` shows what is only there. If the computer restarts, nobody
# deletes the folder at the set time, so check. Ask the owner before you start, and how many processors you may use.

mark=this-folder-may-be-deleted

start() {
    [ -n "$1" ] && [ ! -e "$1" ] || { echo "Give a folder that doesn't exist yet."; exit 1; }
    wait=$(($(date -d "$2" +%s) - $(date +%s))) || exit 1
    [ $wait -gt 0 ] || wait=$((wait + 86400))
    mkdir -p "$1/home" "$1/tmp" && cp "$0" "$1/guest.sh" && touch "$1/$mark" && cd "$1" || exit 1
    GUEST=$PWD setsid nohup sh -c "sleep $wait; exec sh '$PWD/guest.sh' end" > /dev/null 2>&1 < /dev/null &
    echo "$1 is ready. It will be gone in $((wait / 3600)) h $((wait % 3600 / 60)) min."
}

run() {
    export GUEST="$folder" HOME="$folder/home" TMPDIR="$folder/tmp"
    export XDG_CACHE_HOME="$HOME/.cache" XDG_CONFIG_HOME="$HOME/.config" XDG_DATA_HOME="$HOME/.local/share"
    export UV_CACHE_DIR="$HOME/.cache/uv" UV_PYTHON_INSTALL_DIR="$HOME/python" PATH="$HOME/.local/bin:$PATH"
    exec nice "$@"
}

end() {
    [ -f "$folder/$mark" ] || { echo "$folder wasn't made by this."; exit 1; }
    for signal in TERM TERM KILL; do
        for process in /proc/[0-9]*; do
            id=${process#/proc/}
            [ "$id" != $$ ] && tr '\0' '\n' 2> /dev/null < "$process/environ" | grep -qxF "GUEST=$folder" && kill -$signal "$id" 2> /dev/null
        done
        sleep 2
    done
    cd / && rm -rf -- "$folder" && echo "$folder is gone."
}

folder=$(cd "$(dirname "$0")" && pwd)
case $1 in
start | run | end) "$@" ;;
*) sed -n '2,10s/^# \{0,1\}//p' "$0" ;;
esac
exit
