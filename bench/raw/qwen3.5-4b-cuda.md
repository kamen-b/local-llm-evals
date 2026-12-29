| model                          |       size |     params | backend    | ngl |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | --------------: | -------------------: |
| qwen35 4B Q4_K - Medium        |   2.54 GiB |     4.21 B | CUDA       |  99 |           pp512 |      2838.64 ± 21.68 |
| qwen35 4B Q4_K - Medium        |   2.54 GiB |     4.21 B | CUDA       |  99 |           tg128 |         78.68 ± 0.50 |
| qwen35 4B Q4_K - Medium        |   2.54 GiB |     4.21 B | CUDA       |  99 |   pp512 @ d4096 |      2725.76 ± 10.98 |
| qwen35 4B Q4_K - Medium        |   2.54 GiB |     4.21 B | CUDA       |  99 |   tg128 @ d4096 |         76.27 ± 0.21 |
| qwen35 4B Q4_K - Medium        |   2.54 GiB |     4.21 B | CUDA       |  99 |   pp512 @ d8192 |      2561.71 ± 42.19 |
| qwen35 4B Q4_K - Medium        |   2.54 GiB |     4.21 B | CUDA       |  99 |   tg128 @ d8192 |         74.38 ± 0.11 |

build: 765f2807b (13554)
