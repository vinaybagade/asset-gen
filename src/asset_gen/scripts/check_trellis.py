#!/usr/bin/env python3
"""Exercise the installed CUDA extension ABI before downloading/loading a model."""
import argparse
import os
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path(os.environ.get("ASSET_GEN_HOME") or Path.home() / ".local/share/asset-gen") / "vendor/TRELLIS.2")
    args = parser.parse_args()
    sys.path.insert(0, str(args.repo))
    import torch
    from flash_attn import flash_attn_func
    import cumesh
    import flex_gemm
    import o_voxel
    import nvdiffrast.torch as dr
    from trellis2.pipelines import Trellis2ImageTo3DPipeline

    assert torch.cuda.is_available(), "CUDA unavailable"
    with torch.inference_mode():
        query = torch.randn(1, 16, 2, 64, device="cuda", dtype=torch.bfloat16)
        result = flash_attn_func(query, query, query)
        assert result.shape == query.shape and torch.isfinite(result).all()
        vertices = torch.tensor([[-0.6, -0.6, 0], [0.6, -0.6, 0], [0, 0.6, 0]], device="cuda")
        faces = torch.tensor([[0, 1, 2]], device="cuda", dtype=torch.int32)
        mesh = cumesh.CuMesh()
        mesh.init(vertices, faces)
        recovered, recovered_faces = mesh.read()
        assert recovered.shape == vertices.shape and recovered_faces.shape == faces.shape
        context = dr.RasterizeCudaContext()
        homogeneous = torch.cat([vertices, torch.ones(3, 1, device="cuda")], dim=1)[None]
        raster, _ = dr.rasterize(context, homogeneous, faces, resolution=[16, 16])
        assert (raster[..., 3] > 0).any(), "CUDA rasterization produced no triangle"
    print("TRELLIS_CUDA_CHECK_PASSED", torch.cuda.get_device_name(0), "torch=" + torch.__version__)


if __name__ == "__main__":
    main()
