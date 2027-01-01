# Kaggle GPU test for VisionEdit

This is the first on-demand inference path for VisionEdit. The web application stays in GitHub Codespaces; Kaggle is used only to run a GPU notebook and produce an MP4.

## Notebook

Import [visionedit_wan21_lite.ipynb](visionedit_wan21_lite.ipynb) into Kaggle using the notebook import/upload option, then:

1. Open notebook Settings.
2. Set Accelerator to an available GPU.
3. Enable Internet so the notebook can clone Wan and download the public checkpoint.
4. Run the notebook from top to bottom.
5. Download visionedit_wan21_lite.mp4 from the notebook Output pane.

No Hugging Face token or Kaggle API token is needed for this public model download. Do not paste secrets into notebook cells.

## What it tests

- Wan-AI/Wan2.1-T2V-1.3B (public Apache-2.0 model).
- Text-to-video only, 480p landscape.
- Initial run: 1 second, 16 fps, 17 frames, 20 sampling steps.
- MP4 output under /kaggle/working/visionedit_outputs/.

The checkpoint repository is approximately 17.6 GB. The notebook stores weights under /kaggle/temp; they are lost when the session is discarded. Only the generated MP4 is saved under /kaggle/working.

## Compatibility note

Wan 2.1 upstream defaults to BF16. For GPUs without native BF16 support, the notebook applies a local FP16 adjustment to the Wan configuration and model loader. This patch is temporary and experimental; it does not change the VisionEdit worker code. The notebook uses Wan's PyTorch SDPA fallback if FlashAttention is unavailable. A successful GPU preflight does not guarantee inference will complete.

Wan 2.1's official repository recommends 480p for the 1.3B model and documents the offload, CPU T5, shift, and guidance settings used by the notebook:
- https://github.com/Wan-Video/Wan2.1
- https://huggingface.co/Wan-AI/Wan2.1-T2V-1.3B

## Free-tier limits and architecture

Kaggle documents a weekly GPU quota of 30 hours (sometimes higher depending on demand), with availability and session limits. Check the live quota shown in your Kaggle account and stop the GPU session when finished:
- https://www.kaggle.com/docs/efficient-gpu-usage
- https://www.kaggle.com/docs/notebooks

A Kaggle notebook is not a persistent web server. It will not stay online as the app's always-on GPU worker, and this notebook does not open a tunnel or expose a public API. The initial goal is to prove that the model can generate a video on the available free GPU. After that succeeds, we can design a secure, user-controlled hand-off from the notebook output to VisionEdit.

## Status

This is an unvalidated prototype. No successful Kaggle inference has been run yet. Model download, dependency compatibility, GPU memory, and generated output all need to be tested in a real Kaggle session.