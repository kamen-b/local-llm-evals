# gpt-oss-20b reruns, 2026-12-29

Same command both times, for `$n` in 24, 16, 14:

    llama-bench -m gpt-oss-20b-MXFP4.gguf -ngl 99 -ncmoe $n -fa on -p 512 -n 128 -r 3

Copied from the terminal. Device and backend loading lines are left out, and local paths are shortened.
Other GPU memory use was not recorded during either run.

## Rerun 1: 14 ran out of GPU memory

| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | --------------: | -------------------: |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CUDA       |  99 |         24 |   1 |           pp512 |       566.62 ± 13.21 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CUDA       |  99 |         24 |   1 |           tg128 |         20.64 ± 0.01 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CUDA       |  99 |         16 |   1 |           pp512 |       709.11 ± 14.92 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CUDA       |  99 |         16 |   1 |           tg128 |         27.11 ± 0.18 |

With `-ncmoe 14` (stack trace omitted):

    CUDA error: out of memory
      current device: 0, in function ggml_cuda_mul_mat_q at ggml/src/ggml-cuda/mmq.cu:311
      cudaGetLastError()
    ggml/src/ggml-cuda/ggml-cuda.cu:115: CUDA error

## Rerun 2: all three worked

| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | --------------: | -------------------: |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CUDA       |  99 |         24 |   1 |           pp512 |       587.79 ± 14.06 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CUDA       |  99 |         24 |   1 |           tg128 |         21.00 ± 0.02 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CUDA       |  99 |         16 |   1 |           pp512 |       731.04 ± 15.53 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CUDA       |  99 |         16 |   1 |           tg128 |         27.29 ± 0.13 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CUDA       |  99 |         14 |   1 |           pp512 |       776.15 ± 13.54 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CUDA       |  99 |         14 |   1 |           tg128 |         30.03 ± 0.14 |

build: 765f2807b (13554), both runs
