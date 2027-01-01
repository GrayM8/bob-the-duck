# next.sh <old run name> <iteration> <new run name>: stop my training and go on from that state with the worktree's code
S=SCRATCH
bash $S/stop.sh
D=$(wsl.exe -d Ubuntu -- bash -lc "ls ~/open-wigeon-training/logs/rsl_rl/walk-measured" | tr -d '\r' | grep "_$1\$" | tail -1); echo "from $D $2"
cat > $S/sole.sh <<X
cd ~/open-wigeon-training; export WANDB_MODE=disabled RUN=$3 FROM=model_$2.pt POLISH=1100 QUIET=$4 NOISE=$5 KL=$6
W=SCRATCH
echo "\$(date +%T) start $3" >> \$W/queue.log
.venv/bin/python \$W/trial_sole.py m50 $D --agent.max-iterations 1200 --agent.save-interval 50 > trial-sole-\$(date +%H%M).log 2>&1 &
echo \$! > mine.pid; wait \$!
echo "\$(date +%T) done $3 exit \$?" >> \$W/queue.log
X
wsl.exe -d Ubuntu -- bash -l < $S/snap-sole.sh | tail -1; date +%T
