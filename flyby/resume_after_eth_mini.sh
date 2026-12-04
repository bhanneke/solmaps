#!/bin/zsh -l
# After a restart of the compute host (2026-12-04 update): wait until reth, lighthouse and the Ethereum ETL have been off
# for ten minutes (they compete for memory; Björn handles them himself), then resume the flyby queue (run_more_mini.sh:
# skips finished jobs, retries the failed ones, continues Pallas) and, when it is through, the verification runs
# (run_reruns_mini.sh). Gives up after 7 days of waiting. Start: nohup zsh -l ~/solmaps-flyby/flyby/resume_after_eth_mini.sh > /dev/null 2>&1 &
cd ~/solmaps-flyby
log() { echo "$(date '+%F %T') $*" >> queue.log; }
eth() { ps -axo command | grep -cE '[b]in/reth node|[l]ighthouse bn|[e]tl\.py'; }
log "resume: waiting until the Ethereum services have been off for 10 minutes"
quiet=0
for i in {1..2016}; do                                   # every 5 minutes, at most 7 days
  if (( $(eth) == 0 )); then quiet=$((quiet + 1)); else quiet=0; fi
  if (( quiet >= 2 )); then
    log "resume: Ethereum services off; starting the flyby queue"
    zsh -l flyby/run_more_mini.sh
    log "resume: queue through; starting the verification runs"
    zsh -l flyby/run_reruns_mini.sh
    exit 0
  fi
  sleep 300
done
log "resume: gave up after 7 days; the Ethereum services are still running"
