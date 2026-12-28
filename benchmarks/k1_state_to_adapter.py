"""K1 · the kept state of a stopped training (`reader.state.pt`) -> a PEFT adapter folder, without a video card or the weights.

Usage: python benchmarks/k1_state_to_adapter.py --state reader.state.pt --config FOLDER_WITH_config.json --out reader_70
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", type=Path, required=True)
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    import torch
    from peft import LoraConfig, get_peft_model
    from safetensors.torch import save_file
    from transformers import AutoConfig, AutoModelForCausalLM

    from uki.lab.families import lora_targets
    from uki.lab.lora_lab import linear_module_names

    state = torch.load(a.state, map_location="cpu", weights_only=True)
    with torch.device("meta"):
        model = AutoModelForCausalLM.from_config(AutoConfig.from_pretrained(a.config))
        targets = lora_targets(linear_module_names(model)).modules
        pm = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, target_modules=list(targets), task_type="CAUSAL_LM"))
    names = [(n, p.shape) for n, p in pm.named_parameters() if p.requires_grad]  # the order the training loop had
    assert [s for _, s in names] == [p.shape for p in state["params"]], "the state is of another model"
    a.out.mkdir(parents=True)
    pm.peft_config["default"].save_pretrained(a.out)
    save_file({n.replace(".default", ""): p.contiguous() for (n, _), p in zip(names, state["params"], strict=True)}, a.out / "adapter_model.safetensors")
    print("steps", len(state["losses"]), "tensors", len(names))


if __name__ == "__main__":
    main()
