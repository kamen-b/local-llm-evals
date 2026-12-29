## n-cpu-moe=24
| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | --------------: | -------------------: |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CUDA       |  99 |         24 |   1 |           pp512 |       581.64 ± 13.28 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CUDA       |  99 |         24 |   1 |           tg128 |         20.50 ± 0.03 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CUDA       |  99 |         24 |   1 |   pp512 @ d4096 |        586.95 ± 5.84 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CUDA       |  99 |         24 |   1 |   tg128 @ d4096 |         20.65 ± 0.01 |

build: 765f2807b (13554)
## n-cpu-moe=16
| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | --------------: | -------------------: |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CUDA       |  99 |         16 |   1 |           pp512 |       729.96 ± 14.99 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CUDA       |  99 |         16 |   1 |           tg128 |         28.30 ± 0.37 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CUDA       |  99 |         16 |   1 |   pp512 @ d4096 |        723.45 ± 7.14 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CUDA       |  99 |         16 |   1 |   tg128 @ d4096 |         27.96 ± 0.10 |

build: 765f2807b (13554)
## n-cpu-moe=14
| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | --------------: | -------------------: |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CUDA       |  99 |         14 |   1 |           pp512 |       773.70 ± 14.51 |
| gpt-oss 20B MXFP4 MoE          |  11.27 GiB |    20.91 B | CUDA       |  99 |         14 |   1 |           tg128 |         30.03 ± 0.51 |
FAILED (exit 1) - see ncmoe-14.stderr
## n-cpu-moe=12
| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | --------------: | -------------------: |
FAILED (exit 1) - see ncmoe-12.stderr
## n-cpu-moe=10
| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | --------------: | -------------------: |
FAILED (exit 1) - see ncmoe-10.stderr
## n-cpu-moe=8
| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | --------------: | -------------------: |
FAILED (exit 1) - see ncmoe-8.stderr
