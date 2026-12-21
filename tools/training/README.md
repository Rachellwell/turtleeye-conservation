# Training tools

This folder keeps **logic only**. Weights, datasets, annotations, class
catalogues, image sizes, epoch counts, learning rates and all other tuned
numbers stay outside the repository.

| File | Purpose |
| --- | --- |
| `cbam_patch.py` | Optional CBAM injection for Ultralytics YOLO YAML models via placeholders (no copied `parse_model`). |
| `train_detector.py` | Config-driven training entry point; reads paths and hyper-parameters from a local, git-ignored YAML file. |

## Local setup

```bash
pip install ultralytics pyyaml python-dotenv
cp ../configs/training.example.yaml ../configs/training.local.yaml
cp ../configs/dataset.example.yaml /path/to/private/dataset.yaml
# edit both YAML files; dataset images/labels and weights stay local
```

From the repository root:

```bash
python tools/training/train_detector.py --config configs/training.local.yaml
```

Outputs go to Ultralytics' `runs/` (git-ignored) or the `project` directory you
configure. Never commit `.pt`/`.onnx` weights or exported label catalogues.

## CBAM layers (optional)

1. Put `CBAM` layers in your own architecture YAML (a copy of an Ultralytics
   model YAML kept under a git-ignored path):

   ```yaml
   # example line inside backbone or head
   - [-1, 1, CBAM, []]
   ```

2. Set the two private numbers in `.env` (see `.env.example`):

   ```dotenv
   TURTLEYE_CBAM_REDUCTION=
   TURTLEYE_CBAM_KERNEL_SIZE=
   ```

3. Set `use_cbam: true` and point `model` at your YAML in the local training
   config.

How it works: `install_cbam_placeholder()` registers a no-op module as
`ultralytics.nn.tasks.CBAM`. The no-op records the incoming channel count
during model construction (Ultralytics runs a stride-check forward pass).
`finalize_cbam(model)` then replaces each no-op with a real CBAM block using
the recorded channels plus `TURTLEYE_CBAM_REDUCTION` and
`TURTLEYE_CBAM_KERNEL_SIZE`. No Ultralytics source file is copied or
monkey-patched; only the `CBAM` attribute is registered on the tasks module.

Caveats:

- The placeholder injection depends on the Ultralytics release you install;
  it has not been smoke-tested against every release in this repository.
  Run a tiny smoke test with your pinned Ultralytics version before training.
- CBAM blocks are inserted before training starts, so their parameters are
  included in the optimizer. Fine-tuning from weights built without CBAM will
  not align layer-for-layer; train the modified architecture from scratch or
  design your own transfer procedure.
- The placeholder approach relies on Ultralytics internals (`tasks.CBAM`
  lookup and a construction-time forward pass). Re-test after upgrading.

All training numbers are placeholders by design. The repository maintainers do
not ship tuned weights or configurations; train your own or contact the
authors.
