# avg.sh <run name> <number> run:iteration ...: average the states and export the walk as policies/<run name>-<number>.onnx
S=SCRATCH
echo "cd ~/open-wigeon-training; nice -n 19 .venv/bin/python SCRATCH/avg.py $*" | wsl.exe -d Ubuntu -- bash -l; bash $S/get.sh $1 $2 | tail -1
