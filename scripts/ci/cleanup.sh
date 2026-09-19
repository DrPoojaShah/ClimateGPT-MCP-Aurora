#!/bin/sh
# Only containers created by this controller. Never touch other hosted apps.
set -eu
for id in $(docker ps -aq --filter label=org.team-aurora.ci=isolated-v2); do
    docker rm -f "$id" >/dev/null
done
