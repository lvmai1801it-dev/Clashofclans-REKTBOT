# Engineering Harness — Benchmark offline

Chỉ đo xử lý dữ liệu và ảnh. Không có game, emulator hay mạng. Phương pháp p95: `nearest-rank: sorted[min(n - 1, ceil(0.95 * n) - 1)]`.

| Chỉ số | Giá trị |
|---|---|
| git_revision | 7d52cdc-dirty |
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
| `audit-index` | Đọc và lập chỉ mục toàn bộ source (AST) | 3 (1) | 2466.228 | 2559.264 | 2373.051 | 2559.264 | 7.55% | PASS |
| `function-duplicates` | Phát hiện trùng lặp cấp hàm (3 tầng) | 3 (1) | 1755.334 | 1792.626 | 1620.985 | 1792.626 | 9.78% | PASS |
| `block-duplicates` | Phát hiện trùng lặp khối lệnh (Block clones) | 3 (1) | 2166.547 | 2776.898 | 2092.362 | 2776.898 | 31.6% | PASS |
| `full-audit` | Toàn bộ pipeline phân tích audit (không ghi file) | 3 (1) | 9736.966 | 9923.227 | 9584.919 | 9923.227 | 3.47% | PASS |
| `vision-bar-ratio` | Đo % thanh tài nguyên HUD | 30 (3) | 0.158 | 0.723 | 0.145 | 0.869 | 458.56% | INCONCLUSIVE |
| `cv2-template-match` | Template matching trên khung 860x732 | 30 (3) | 20.391 | 25.544 | 18.932 | 27.093 | 40.02% | INCONCLUSIVE |
| `config-io` | Đọc/ghi config qua file tạm | 30 (3) | 2.569 | 5.186 | 2.376 | 5.4 | 117.72% | INCONCLUSIVE |

- `audit-index` fixture: `source/ (98 modules, 1263 symbols)` — Chưa có baseline hiệu năng để đối chiếu; số đo ổn định.
- `function-duplicates` fixture: `symbols=1263 min_similarity=0.85` — Chưa có baseline hiệu năng để đối chiếu; số đo ổn định.
- `block-duplicates` fixture: `modules=98 min_stmts=4 min_nodes=30` — Chưa có baseline hiệu năng để đối chiếu; số đo ổn định.
- `full-audit` fixture: `full source/ (98 modules)` — Chưa có baseline hiệu năng để đối chiếu; số đo ổn định.
- `vision-bar-ratio` fixture: `synthetic HSV frame 860x732` — Dao động môi trường lớn (spread=458.6%, n=30); không đủ bằng chứng kết luận.
- `cv2-template-match` fixture: `rng(seed=7) 860x732 + template 40x40` — Dao động môi trường lớn (spread=40.0%, n=30); không đủ bằng chứng kết luận.
- `config-io` fixture: `tempdir global ConfigManager load/save/load` — Dao động môi trường lớn (spread=117.7%, n=30); không đủ bằng chứng kết luận.

*Sinh bởi `benchmarks/bench.py`.*