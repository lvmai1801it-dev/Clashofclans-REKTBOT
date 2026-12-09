# Engineering Harness — Benchmark offline

Chỉ đo xử lý dữ liệu và ảnh. Không có game, emulator hay mạng. Phương pháp p95: `nearest-rank: sorted[min(n - 1, ceil(0.95 * n) - 1)]`.

| Chỉ số | Giá trị |
|---|---|
| git_revision | 7df7fb7-dirty |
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
| `audit-index` | Đọc và lập chỉ mục toàn bộ source (AST) | 3 (1) | 2644.005 | 2829.726 | 2512.534 | 2829.726 | 12.0% | PASS |
| `function-duplicates` | Phát hiện trùng lặp cấp hàm (3 tầng) | 3 (1) | 1948.62 | 1965.645 | 1800.647 | 1965.645 | 8.47% | PASS |
| `block-duplicates` | Phát hiện trùng lặp khối lệnh (Block clones) | 3 (1) | 2314.424 | 2764.565 | 2262.2 | 2764.565 | 21.71% | PASS |
| `full-audit` | Toàn bộ pipeline phân tích audit (không ghi file) | 3 (1) | 10221.763 | 10303.757 | 10092.425 | 10303.757 | 2.07% | PASS |
| `vision-bar-ratio` | Đo % thanh tài nguyên HUD | 30 (3) | 0.164 | 0.244 | 0.146 | 0.286 | 85.78% | INCONCLUSIVE |
| `cv2-template-match` | Template matching trên khung 860x732 | 30 (3) | 22.485 | 35.281 | 19.888 | 37.789 | 79.61% | INCONCLUSIVE |
| `config-io` | Đọc/ghi config qua file tạm | 30 (3) | 3.49 | 4.808 | 2.504 | 5.231 | 78.15% | INCONCLUSIVE |

- `audit-index` fixture: `source/ (98 modules, 1263 symbols)` — Chưa có baseline hiệu năng để đối chiếu; số đo ổn định.
- `function-duplicates` fixture: `symbols=1263 min_similarity=0.85` — Chưa có baseline hiệu năng để đối chiếu; số đo ổn định.
- `block-duplicates` fixture: `modules=98 min_stmts=4 min_nodes=30` — Chưa có baseline hiệu năng để đối chiếu; số đo ổn định.
- `full-audit` fixture: `full source/ (98 modules)` — Chưa có baseline hiệu năng để đối chiếu; số đo ổn định.
- `vision-bar-ratio` fixture: `synthetic HSV frame 860x732` — Dao động môi trường lớn (spread=85.8%, n=30); không đủ bằng chứng kết luận.
- `cv2-template-match` fixture: `rng(seed=7) 860x732 + template 40x40` — Dao động môi trường lớn (spread=79.6%, n=30); không đủ bằng chứng kết luận.
- `config-io` fixture: `tempdir global ConfigManager load/save/load` — Dao động môi trường lớn (spread=78.2%, n=30); không đủ bằng chứng kết luận.

*Sinh bởi `benchmarks/bench.py`.*