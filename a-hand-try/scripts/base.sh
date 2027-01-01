# base.sh: reads the recipe of the main that my branch stands on, once per commit. Prints where it is
SP=SCRATCH; cd REPO
c=$(git merge-base HEAD origin/main); c=${c:0:8}; [ -f $SP/recipes/$c.json ] && { echo $SP/recipes/$c.json; exit; }
mkdir -p $SP/recipes; git archive -o $SP/recipes/$c.tar $c training robot hardware/body
cat > $SP/recipes/read.sh <<X
cd ~/open-wigeon-training; R=SCRATCH/recipes; rm -rf src-base; mkdir src-base; tar xf \$R/$c.tar -C src-base; mkdir -p src-check; cp REPO/training/learn/recipe.py src-check/
export CUDA_VISIBLE_DEVICES= WANDB_MODE=disabled; nice -n 19 .venv/bin/python src-check/recipe.py src-base \$(ls -d logs/rsl_rl/walk-measured/*_avga) model_1.pt \$R/$c.json 2>&1 | tail -12 | cut -c1-300
X
wsl.exe -d Ubuntu -- bash -l < $SP/recipes/read.sh; rm -f $SP/recipes/$c.tar; echo $SP/recipes/$c.json
