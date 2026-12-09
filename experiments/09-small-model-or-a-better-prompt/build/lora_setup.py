"""D's LoRA run with mlx-lm (design §5: rank 16, learning rate 1e-4, 3 epochs, 10% validation; the checkpoint is chosen
by validation loss, never by the evaluation).

  python3 build/lora_setup.py config   -> writes train/lora.yaml (iterations computed from the training set size)
  pipeline/.venv-mlx/bin/python -m mlx_lm lora --config train/lora.yaml | tee logs/NN-lora-train.log
  pipeline/.venv-mlx/bin/python -I build/lora_setup.py pick
                                       -> scores every saved checkpoint on the whole validation set, picks the lowest,
                                          copies it to <adapter dir>/chosen/ and writes train/ADAPTER.json

Fixed choices not named in the design, recorded here: LoRA on all 32 layers, batch 4, scale 20 and dropout 0 (mlx-lm
defaults), prompt tokens masked out of the loss (the model learns only the answer), max 2048 tokens per example,
validation on the whole validation set twice per epoch, a checkpoint saved at each validation, seed 20261208.
Memory (08/12): with batch 4 the run ran out of GPU memory at the first training step, with and without gradient
checkpointing (logs 11 and 11b). In training mode, mlx-lm runs Qwen3.5's 24 linear-attention (Gated DeltaNet) layers
as a step-by-step loop that keeps a 32x128x128 fp32 state per token for the backward pass. Measured on the longest
example (855 tokens), one step peaks at 13.7 GB with 1 example and 21.9 GB with 2; the GPU limit is 40.2 GB.
So each pass takes 2 examples, and the gradients of 2 passes are averaged before each optimizer update: 4 examples
per update and 228 updates, as planned. One difference remains: mlx-lm averages the loss over the tokens of each
pass, so each pair of examples weighs the same in an update, instead of each token of the 4. Gradient checkpointing
(recompute activations in the backward pass) is on; it changes memory and speed, not the gradients.
"""
import hashlib
import json
import math
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODEL = json.loads((ROOT / "MODEL.json").read_text())
ADAPTERS = Path("<ssd>/v10/adapters/run1")
RANK, LR, EPOCHS, BATCH, LAYERS, SEED = 16, 1e-4, 3, 4, 32, 20261208
MICRO = 2          # examples per forward/backward pass; BATCH // MICRO passes are accumulated per optimizer update


def config():
    man = json.loads((ROOT / "train/sft/manifest.json").read_text())
    accum = BATCH // MICRO
    per_epoch = math.ceil(man["train"] / MICRO)          # mlx-lm counts iterations in micro-batches
    iters = EPOCHS * per_epoch
    every = max(1, per_epoch // 2)
    y = f"""# written by build/lora_setup.py config; see its docstring
model: "{MODEL['path']}"
train: true
fine_tune_type: lora
data: "{ROOT / 'train/sft'}"
adapter_path: "{ADAPTERS}"
seed: {SEED}
num_layers: {LAYERS}
batch_size: {MICRO}
grad_accumulation_steps: {accum}   # {MICRO} x {accum} = {BATCH} examples per optimizer update
iters: {iters}            # {EPOCHS} epochs x {per_epoch} micro-batches ({man['train']} examples / {MICRO}) = {iters // accum} updates
learning_rate: {LR}
optimizer: adam
mask_prompt: true
max_seq_length: 2048
grad_checkpoint: true     # recompute activations in the backward pass: same gradients, less memory
steps_per_report: 10
steps_per_eval: {every}
val_batches: -1           # the whole validation set ({man['valid']} examples)
save_every: {every}
lora_parameters:
  rank: {RANK}
  scale: 20.0
  dropout: 0.0
"""
    (ROOT / "train/lora.yaml").write_text(y)
    print(y)


def val_loss(adapter_dir, data):
    """Exact loss on the whole validation set (batch 1, prompt masked), for one adapter or the bare base model."""
    from mlx_lm import load
    from mlx_lm.tuner.datasets import CacheDataset, ChatDataset
    from mlx_lm.tuner.trainer import evaluate
    model, tok = load(MODEL["path"], adapter_path=str(adapter_dir) if adapter_dir else None)
    ds = CacheDataset(ChatDataset(data, tok, mask_prompt=True))
    return float(evaluate(model=model, dataset=ds, batch_size=1, num_batches=-1, max_seq_length=2048))


def pick():
    """mlx-lm reports a validation loss before the step it is printed at, and saves the checkpoint after it, so the
    printed numbers are one step off. Here every saved checkpoint (and the final file) is loaded and scored again."""
    data = [json.loads(l) for l in open(ROOT / "train/sft/valid.jsonl")]
    saved = {int(p.name.split("_")[0]): p for p in ADAPTERS.glob("*_adapters.safetensors")}
    iters = int(next(l for l in (ROOT / "train/lora.yaml").read_text().splitlines() if l.startswith("iters:")).split()[1])
    if iters not in saved and (ADAPTERS / "adapters.safetensors").exists():
        saved[iters] = ADAPTERS / "adapters.safetensors"          # the final weights, when the last step is not a save step
    tmp = ADAPTERS / "_score"
    tmp.mkdir(exist_ok=True)
    shutil.copy(ADAPTERS / "adapter_config.json", tmp / "adapter_config.json")
    losses = {"0 (base, no adapter)": val_loss(None, data)}
    print("base", losses["0 (base, no adapter)"], flush=True)
    for step in sorted(saved):
        shutil.copy(saved[step], tmp / "adapters.safetensors")
        losses[step] = val_loss(tmp, data)
        print(step, losses[step], flush=True)
    shutil.rmtree(tmp)
    best = min(saved, key=lambda s: (losses[s], s))
    chosen = ADAPTERS / "chosen"
    chosen.mkdir(exist_ok=True)
    shutil.copy(saved[best], chosen / "adapters.safetensors")
    shutil.copy(ADAPTERS / "adapter_config.json", chosen / "adapter_config.json")
    sha = hashlib.sha256((chosen / "adapters.safetensors").read_bytes()).hexdigest()
    rec = {"path": str(chosen), "checkpoint": best, "val_loss": losses[best], "sha256": sha,
           "val_losses": {str(k): round(v, 5) for k, v in losses.items()},
           "rule": "lowest exact validation loss among saved checkpoints (whole validation set, batch 1, prompt "
                   "masked); ties go to the earlier step"}
    (ROOT / "train/ADAPTER.json").write_text(json.dumps(rec, indent=1) + "\n")
    print(json.dumps(rec, indent=1))


if __name__ == "__main__":
    {"config": config, "pick": pick}[sys.argv[1]]()
