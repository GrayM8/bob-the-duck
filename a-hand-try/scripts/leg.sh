# NOISE=0.15 KL=0.004 ENVS="SHOVE=0.6 HANDS=4 ..." GAIT=m50 leg.sh <old run> <iteration> <new run>: writes sole.sh for the next leg, and lets it
# read its finished setup back on the processor first. plans/<new run>.txt has to say beforehand what differs from main. Only if that's so, the old training is stopped.
# The start itself checks the same once more, with what is really on the graphics card, and ends with 4 if it's not as planned.
SP=SCRATCH; W=SCRATCH; NOISE=${NOISE:-0.15}; KL=${KL:-0.004}
[ -f $SP/plans/$3.txt ] || { echo "no plans/$3.txt: write down first what changes"; exit 4; }
BASE=$(bash $SP/base.sh | tail -1); [ -f $BASE ] || { echo "no recipe of main"; exit 4; }
D=$(wsl.exe -d Ubuntu -- bash -lc "ls ~/open-wigeon-training/logs/rsl_rl/walk-measured" | tr -d '\r' | grep "_$1\$" | tail -1); echo "from $D $2"
S=src-$3; sed "s#^D=.*; S=#D=~/open-wigeon-training/$S; S=#" $SP/snap-sole.sh | wsl.exe -d Ubuntu -- bash -l > /dev/null
ALL="WANDB_MODE=disabled SRC=\$HOME/open-wigeon-training/$S RUN=$3 FROM=model_$2.pt POLISH=1100 QUIET=${QUIET:-5400,6600,$NOISE} NOISE=$NOISE KL=$KL $ENVS BASE=$W/recipes/$(basename $BASE) PLANNED=$W/plans/$3.txt BESIDE=\$HOME/open-wigeon-training/recipes/$3"
RUNIT="trial_sole.py ${GAIT:-m50} $D --agent.max-iterations 1200 --agent.save-interval 25"
echo "cd ~/open-wigeon-training; export CHECK=1 CUDA_VISIBLE_DEVICES= $ALL; nice -n 19 .venv/bin/python $W/$RUNIT > check.log 2>&1; r=\$?; [ -f recipes/$3/recipe.txt ] && cut -c1-230 recipes/$3/recipe.txt || tail -5 check.log; exit \$r" > $SP/check.sh
wsl.exe -d Ubuntu -- bash -l < $SP/check.sh; r=$?; [ $r = 0 ] || { echo "not started, ends with $r"; exit $r; }
[ -n "$ONLY" ] && exit 0
bash $SP/stop.sh
cat > $SP/sole.sh <<X
cd ~/open-wigeon-training; export $ALL
echo "\$(date +%T) start $3" >> $W/queue.log
nice -n 19 .venv/bin/python $W/$RUNIT > trial-sole-\$(date +%H%M).log 2>&1 &
echo \$! > mine.pid; wait \$!; echo "\$(date +%T) done $3 exit \$?" >> $W/queue.log
X
date +%T
