#!/bin/bash

PROJECT="$HOME/cnnp_project"
CONTAINER="cnnp-ryu"

while true; do
    for file in qnm_openflow.json topology.json; do
        TMP="$PROJECT/logs/.${file}.tmp"

        if docker cp "$CONTAINER:/controller/logs/$file" "$TMP" >/dev/null 2>&1; then
            if python3 -m json.tool "$TMP" >/dev/null 2>&1; then
                mv "$TMP" "$PROJECT/logs/$file"
            else
                rm -f "$TMP"
            fi
        fi
    done

    sleep 10
done
