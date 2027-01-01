# watch8.sh <run> <first> <last> [step]: the card's quick form for the mean of the last five states every step iterations. Slower or lower feet than 90 % of walk v3.2 twice in a row: stops that training.
# The states that walk get the whole card here
SP=SCRATCH; P=REPO/training/.venv/Scripts/python.exe; T=$SP/table-$1.txt; out=0
for i in $(seq $2 ${4:-100} $3); do
  until wsl.exe -d Ubuntu -- bash -lc "ls ~/open-wigeon-training/logs/rsl_rl/walk-measured/*_$1/model_$i.pt" > /dev/null 2>&1; do grep -q "done $1 " $SP/queue.log && { echo "$(date +%H:%M) the training ended before step $i" >> $T; tail -40 $T; exit; }; sleep 10; done; sleep 2
  bash $SP/avg.sh m$1 $i $1:$((i-50)) $1:$((i-25)) $1:$i > /dev/null; cd $SP/judge-touch/training
  echo "$(date +%H:%M) $(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader) C, step $i" >> $T
  $P walk_card.py $SP/policies/m$1-$i.onnx --quick --jobs 6 --against $SP/card-v32.json >> $T 2>&1; if [ $? = 3 ]; then out=$((out+1)); else out=0; $P walk_card.py $SP/policies/m$1-$i.onnx --jobs 10 --against $SP/card-v32.json >> $T 2>&1; fi
  if [ $out -ge 2 ] && [ -z "$KEEP" ]; then echo "$(date +%H:%M) stopped the training: twice out" >> $T; bash $SP/stop.sh; break; fi
done; tail -60 $T
