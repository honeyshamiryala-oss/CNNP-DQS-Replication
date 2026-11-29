#!/usr/bin/env bash
# Illustrative OVS queue setup: replace interface and rates after confirming link capacity.
set -euo pipefail
IFACE="${1:?Usage: queue_config.sh <interface> [max-rate-bps]}"
MAX_RATE="${2:-10000000}"
sudo ovs-vsctl -- set Port "$IFACE" qos=@newqos -- \
  --id=@newqos create QoS type=linux-htb other-config:max-rate="$MAX_RATE" \
  queues:0=@q0 queues:1=@q1 queues:2=@q2 queues:3=@q3 queues:4=@q4 \
  queues:5=@q5 queues:6=@q6 queues:7=@q7 queues:8=@q8 queues:9=@q9 \
  -- --id=@q0 create Queue other-config:min-rate=500000 \
  -- --id=@q1 create Queue other-config:min-rate=500000 \
  -- --id=@q2 create Queue other-config:min-rate=1500000 \
  -- --id=@q3 create Queue other-config:min-rate=500000 \
  -- --id=@q4 create Queue other-config:min-rate=500000 \
  -- --id=@q5 create Queue other-config:min-rate=500000 \
  -- --id=@q6 create Queue other-config:min-rate=2000000 \
  -- --id=@q7 create Queue other-config:min-rate=2000000 \
  -- --id=@q8 create Queue other-config:min-rate=1500000 \
  -- --id=@q9 create Queue
