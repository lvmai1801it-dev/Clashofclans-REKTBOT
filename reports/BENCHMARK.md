# Engineering Harness — Benchmark offline

Chỉ đo xử lý dữ liệu và ảnh. Không có game, emulator hay mạng. Phương pháp p95: `nearest-rank: sorted[min(n - 1, ceil(0.95 * n) - 1)]`.

| Chỉ số | Giá trị |
|---|---|
| git_revision | 63def14-dirty |
| mode | quick |
| python | 3.12.10 |
| platform | Windows-10-10.0.19045-SP0 |
| processor | AMD64 Family 23 Model 24 Stepping 1, AuthenticAMD |
| cpu_count | 8 |
| numpy | 2.5.4 |
| opencv | 5.0.0 |
| opencv_threads | 8 |

| Benchmark | Mô tả | n (warmup) | Median (ms) | p95 (ms) | Min | Max | Spread | Verdict |
|---|---|---|---|---|---|---|---|---|
| `audit-index` | Đọc và lập chỉ mục toàn bộ source (AST) | 3 (1) | 2576.818 | 2819.209 | 2422.065 | 2819.209 | 15.41% | PASS |
| `function-duplicates` | Phát hiện trùng lặp cấp hàm (3 tầng) | 3 (1) | 1865.309 | 1867.713 | 1812.801 | 1867.713 | 2.94% | PASS |
| `block-duplicates` | Phát hiện trùng lặp khối lệnh (Block clones) | 3 (1) | 2218.236 | 2568.67 | 2177.918 | 2568.67 | 17.62% | PASS |
| `full-audit` | Toàn bộ pipeline phân tích audit (không ghi file) | 3 (1) | 9805.029 | 9966.437 | 9798.59 | 9966.437 | 1.71% | PASS |
| `vision-bar-ratio` | Đo % thanh tài nguyên HUD | 30 (3) | 0.232 | 0.314 | 0.178 | 0.366 | 80.75% | INCONCLUSIVE |
| `cv2-template-match` | Template matching trên khung 860x732 | 30 (3) | 21.63 | 25.831 | 19.699 | 31.814 | 56.01% | INCONCLUSIVE |
| `config-io` | Đọc/ghi config qua file tạm | 30 (3) | 3.346 | 4.561 | 2.537 | 4.599 | 61.62% | INCONCLUSIVE |

- `audit-index` fixture: `source/ (98 modules, 1256 symbols)` — Chưa có baseline hiệu năng để đối chiếu; số đo ổn định.
- `function-duplicates` fixture: `symbols=1256 min_similarity=0.85` — Chưa có baseline hiệu năng để đối chiếu; số đo ổn định.
- `block-duplicates` fixture: `modules=98 min_stmts=4 min_nodes=30` — Chưa có baseline hiệu năng để đối chiếu; số đo ổn định.
- `full-audit` fixture: `full source/ (98 modules)` — Chưa có baseline hiệu năng để đối chiếu; số đo ổn định.
- `vision-bar-ratio` fixture: `synthetic HSV frame 860x732` — Dao động môi trường lớn (spread=80.8%, n=30); không đủ bằng chứng kết luận.
- `cv2-template-match` fixture: `rng(seed=7) 860x732 + template 40x40` — Dao động môi trường lớn (spread=56.0%, n=30); không đủ bằng chứng kết luận.
- `config-io` fixture: `tempdir global ConfigManager load/save/load` — Dao động môi trường lớn (spread=61.6%, n=30); không đủ bằng chứng kết luận.

*Sinh bởi `benchmarks/bench.py`.*