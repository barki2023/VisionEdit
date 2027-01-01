# VisionEdit model profiles: implementation decision

This note compares smaller open-weight video models against the current Wan 2.2 TI2V-5B worker. It is a planning document, not a claim that any model has been tested in this repository.

## Current profile: Wan 2.2 TI2V-5B

- Text-to-video and image-to-video.
- 720p at 24 fps.
- Official single-GPU command documents at least 24 GB VRAM.
- Best fit for the current UI and API, which expose both generation modes.
- Model files occupy roughly 34 GB, so allow at least 50 GB persistent storage.

Official references:
- https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B
- https://github.com/Wan-Video/Wan2.2

## Candidate Lite profile: Wan 2.1 T2V-1.3B

- Text-to-video only in the 1.3B checkpoint.
- Recommended output is 480p; the upstream README says 720p is possible but less stable.
- The official README states 8.19 GB VRAM and gives an offload/T5-on-CPU command.
- It cannot replace the current image-to-video mode with this checkpoint.
- It is the clearest smaller Wan-family option because it uses the same upstream Wan generation code pattern, but it still needs a compatible NVIDIA GPU and is not expected to run on this Codespace.

Official references:
- https://github.com/Wan-Video/Wan2.1
- https://huggingface.co/Wan-AI/Wan2.1-T2V-1.3B

## Alternative candidate: CogVideoX-2B via Diffusers

- Text-to-video, 720 x 480, 6 seconds, 8 fps.
- The model card lists Diffusers FP16 from 4 GB VRAM and INT8 from 3.6 GB with memory optimizations.
- The model authors note these memory figures were tested on A100/H100 and may vary on other GPU architectures.
- This would require a separate inference adapter and different worker implementation; it is not a drop-in replacement for the existing Wan command.

Official references:
- https://huggingface.co/zai-org/CogVideoX-2b
- https://github.com/zai-org/CogVideo

## Recommended implementation path

1. Keep Wan 2.2 TI2V-5B as the existing High Quality profile; do not remove its image-to-video capability.
2. Add Wan 2.1 T2V-1.3B as a separate Lite profile for text-to-video at 480p.
3. Make model capability metadata explicit so the UI disables image upload when Lite is selected rather than silently ignoring it.
4. Keep the worker API contract stable where possible, but validate the different frame rate, frame-count, resolution, model files, and inference flags for each profile.
5. Add CogVideoX only if Wan 2.1 Lite is not suitable; it needs its own adapter and separate validation.

## Important limitations

- No GPU inference has been run from this repository yet.
- No model download or Docker build has been run on a suitable GPU host.
- A lower VRAM minimum does not mean generation will be fast, reliable, or available on a free service.
- Do not enable paid GPU billing without reviewing costs and receiving the account owner's/guardian's approval.
