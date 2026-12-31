"""Make an .onnx file from any saved state of a training, for judge.py and the robot. The training itself only
exports its newest one.

    uv run export.py logs/rsl_rl/walk/<folder>/model_3950.pt walk-3950.onnx
    uv run export.py model_6400.pt model_6450.pt model_6500.pt walk-mean.onnx

Of several states of one training it makes the mean. While it learns, a walk wanders around the best one without ever
standing on it, so the mean of some neighbors often is better than each of them. Walk v3.2 is one.
"""

import sys

import torch
from torch import nn


class Policy(nn.Module):
    def __init__(self, saved: dict):
        super().__init__()
        self.mean, self.spread = saved["obs_normalizer._mean"], saved["obs_normalizer._std"]
        layers = []
        for name in [key.removesuffix(".weight") for key in saved if key.startswith("mlp.") and key.endswith(".weight")]:
            weight = saved[f"{name}.weight"]
            layer = nn.Linear(weight.shape[1], weight.shape[0])
            layer.weight.data, layer.bias.data = weight, saved[f"{name}.bias"]
            layers += [layer, nn.ELU()]
        self.layers = nn.Sequential(*layers[:-1])

    def forward(self, seen):
        return self.layers((seen - self.mean) / (self.spread + 0.01))


def main():
    *files, onnx = sys.argv[1:]
    states = [torch.load(file, map_location="cpu", weights_only=False)["actor_state_dict"] for file in files]
    policy = Policy({name: sum(state[name] for state in states) / len(states) for name in states[0]})
    nothing = torch.zeros(1, policy.mean.shape[-1])
    torch.onnx.export(policy, nothing, onnx, input_names=["obs"], output_names=["actions"], opset_version=18, dynamo=False)


if __name__ == "__main__":
    main()
