"""avg.py <run folder name> <number> run:iteration ...: the mean of nearby states of one walk, which walks calmer than each of them"""
import sys, glob, os, torch
L = os.path.expanduser("~/open-wigeon-training/logs/rsl_rl/walk-measured"); name, n, *files = sys.argv[1:]
got = [torch.load(glob.glob(f"{L}/*_{x.split(':')[0]}/model_{x.split(':')[1]}.pt")[0], map_location="cpu", weights_only=False) for x in files]
out = got[-1]
for part in ("actor_state_dict", "critic_state_dict"):
    for k, v in out[part].items():
        if v.is_floating_point(): out[part][k] = torch.stack([g[part][k] for g in got]).mean(0)
old = glob.glob(f"{L}/*_{name}"); d = old[0] if old else f"{L}/2026-12-30_00-00-00_{name}"; os.makedirs(d, exist_ok=True); torch.save(out, f"{d}/model_{n}.pt"); print("mean of", len(got), "->", name, n)
