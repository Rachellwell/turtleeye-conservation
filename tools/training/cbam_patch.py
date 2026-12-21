"""Optional CBAM support for Ultralytics YOLO architectures via YAML.

Why this exists
---------------
Some Ultralytics releases ship a ``CBAM`` module but ``parse_model`` does not
pass the input-channel count to custom (non-base) modules. Copying and
patching ``parse_model`` is brittle and licensing-sensitive, so this module
uses a two-step placeholder approach instead:

1. ``install_cbam_placeholder()`` registers a no-op module under ``tasks.CBAM``
   so a YAML containing ``[-1, 1, CBAM, []]`` builds successfully. The
   no-op records the input channel count during the model's stride-check
   forward pass (or a fallback dummy pass).
2. ``finalize_cbam(model)`` swaps every placeholder for a real CBAM block
   with the recorded channel count.

Both the channel-reduction ratio and spatial kernel size are private
configuration: they are read from ``TURTLEYE_CBAM_REDUCTION`` and
``TURTLEYE_CBAM_KERNEL_SIZE`` and never hard-coded here.

This approach is version-sensitive: pin Ultralytics in your private
environment and verify it with your own YAML before training.
"""

from __future__ import annotations

import os
from typing import List, Optional, Tuple

import torch
from torch import nn


def _env_positive_int(name: str) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        raise RuntimeError(f"{name} must be set before finalizing CBAM layers")
    try:
        value = int(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be an integer") from exc
    if value <= 0:
        raise RuntimeError(f"{name} must be a positive integer")
    return value


def _env_odd_int(name: str) -> int:
    value = _env_positive_int(name)
    if value % 2 == 0:
        raise RuntimeError(f"{name} must be an odd integer (padding='same')")
    return value


class CBAM(nn.Module):
    """Channel Attention followed by Spatial Attention."""

    def __init__(self, channels: int, reduction: int, kernel_size: int) -> None:
        super().__init__()
        if channels <= 0:
            raise ValueError("channels must be positive")
        hidden = max(1, channels // reduction)
        self.mlp = nn.Sequential(
            nn.Conv2d(channels, hidden, kernel_size=1, bias=False),
            nn.ReLU(inplace=True),
            nn.Conv2d(hidden, channels, kernel_size=1, bias=False),
        )
        self.spatial = nn.Conv2d(2, 1, kernel_size=kernel_size, padding=kernel_size // 2, bias=False)
        self.sigmoid = nn.Sigmoid()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        avg_pool = torch.mean(x, dim=(2, 3), keepdim=True)
        max_pool = torch.amax(x, dim=(2, 3), keepdim=True)
        channel_attention = self.sigmoid(self.mlp(avg_pool) + self.mlp(max_pool))
        x = x * channel_attention
        avg_map = torch.mean(x, dim=1, keepdim=True)
        max_map = torch.amax(x, dim=1, keepdim=True)
        spatial_attention = self.sigmoid(self.spatial(torch.cat([avg_map, max_map], dim=1)))
        return x * spatial_attention


class _CBAMPlaceholder(nn.Module):
    """No-op module that records the channel count of its input tensor."""

    def __init__(self, *args, **kwargs) -> None:  # noqa: ANN002, ANN003 - YAML args vary
        super().__init__()
        self.in_channels: Optional[int] = None

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        self.in_channels = int(x.shape[1])
        return x


def install_cbam_placeholder() -> None:
    """Register the placeholder so ``CBAM`` resolves inside model YAML."""
    import ultralytics.nn.tasks as tasks

    if getattr(tasks, "CBAM", None) is _CBAMPlaceholder:
        return
    tasks.CBAM = _CBAMPlaceholder


def _unwrap_model(model):
    """Return the underlying ``nn.Module`` from a YOLO wrapper if needed."""
    inner = getattr(model, "model", None)
    if isinstance(inner, nn.Module):
        return inner
    if isinstance(model, nn.Module):
        return model
    raise TypeError("finalize_cbam expects a YOLO wrapper or an nn.Module")


def _find_placeholders(module: nn.Module) -> List[Tuple[nn.Module, str, _CBAMPlaceholder]]:
    found: List[Tuple[nn.Module, str, _CBAMPlaceholder]] = []
    for parent in module.modules():
        for name, child in parent.named_children():
            if isinstance(child, _CBAMPlaceholder):
                found.append((parent, name, child))
    return found


def _run_dummy_forward(det_model: nn.Module) -> None:
    was_training = det_model.training
    det_model.eval()
    try:
        with torch.no_grad():
            for size in (256, 640, 128):
                try:
                    det_model(torch.zeros(1, 3, size, size))
                    return
                except Exception:  # model-specific minimum input size
                    continue
        raise RuntimeError(
            "Unable to determine CBAM input channels; run finalize_cbam after "
            "model construction with a standard 3-channel image input."
        )
    finally:
        det_model.train(was_training)


def finalize_cbam(model) -> None:
    """Replace CBAM placeholders in ``model`` with real CBAM modules."""
    det_model = _unwrap_model(model)
    placeholders = _find_placeholders(det_model)
    if not placeholders:
        return

    if any(ph.in_channels is None for _, _, ph in placeholders):
        _run_dummy_forward(det_model)

    reduction = _env_positive_int("TURTLEYE_CBAM_REDUCTION")
    kernel_size = _env_odd_int("TURTLEYE_CBAM_KERNEL_SIZE")

    try:
        first_param = next(det_model.parameters())
        device, dtype = first_param.device, first_param.dtype
    except StopIteration:
        device, dtype = None, None

    for parent, name, ph in placeholders:
        if not ph.in_channels:
            raise RuntimeError("CBAM placeholder never received an input tensor")
        block = CBAM(ph.in_channels, reduction, kernel_size)
        if device is not None:
            block = block.to(device=device, dtype=dtype)
        # Ultralytics' BaseModel forward relies on these metadata attributes.
        for attr in ("i", "f", "type", "np"):
            if hasattr(ph, attr):
                setattr(block, attr, getattr(ph, attr))
        parent._modules[name] = block


def patch_cbam() -> None:
    """Backward-compatible alias: install the placeholder before building YOLO."""
    install_cbam_placeholder()
