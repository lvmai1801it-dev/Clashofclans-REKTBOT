# Engineering Harness — Benchmark offline

Chỉ đo xử lý dữ liệu và ảnh. Không có game, emulator hay mạng. Phương pháp p95: `nearest-rank: sorted[min(n - 1, ceil(0.95 * n) - 1)]`.

| Chỉ số | Giá trị |
|---|---|
| git_revision | f0f92ea-dirty |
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
| `audit-index` | Đọc và lập chỉ mục toàn bộ source (AST) | 3 (1) | 4003.678 | 4948.36 | 3602.251 | 4948.36 | 33.62% | NO_BASELINE |
| `function-duplicates` | Phát hiện trùng lặp cấp hàm (3 tầng) | 3 (1) | 3726.877 | 4936.304 | 2927.283 | 4936.304 | 53.91% | INCONCLUSIVE |
| `block-duplicates` | Phát hiện trùng lặp khối lệnh (Block clones) | 3 (1) | 3159.777 | 3252.356 | 2697.178 | 3252.356 | 17.57% | NO_BASELINE |
| `full-audit` | Toàn bộ pipeline phân tích audit (không ghi file) | 3 (1) | 15330.489 | 17106.846 | 12481.841 | 17106.846 | 30.17% | NO_BASELINE |
| `vision-bar-ratio` | Đo % thanh tài nguyên HUD | 30 (3) | 0.182 | 0.26 | 0.175 | 0.289 | 62.31% | INCONCLUSIVE |
| `cv2-template-match` | Template matching trên khung 860x732 | 30 (3) | 23.502 | 31.84 | 16.821 | 32.744 | 67.75% | INCONCLUSIVE |
| `config-io` | Đọc/ghi config qua file tạm | 30 (3) | 5.382 | 7.115 | 3.916 | 9.997 | 113.0% | INCONCLUSIVE |

- `audit-index` fixture: `source/ (98 modules, 1285 symbols)` — Chưa có baseline hiệu năng tương thích để đối chiếu; không kết luận nhanh/chậm (lưu baseline bằng --save-baseline).
- `function-duplicates` fixture: `symbols=1285 min_similarity=0.85` — Dao động môi trường lớn (spread=53.9%, n=3); không đủ bằng chứng kết luận.
- `block-duplicates` fixture: `modules=98 min_stmts=4 min_nodes=30` — Chưa có baseline hiệu năng tương thích để đối chiếu; không kết luận nhanh/chậm (lưu baseline bằng --save-baseline).
- `full-audit` fixture: `full source/ (98 modules)` — Chưa có baseline hiệu năng tương thích để đối chiếu; không kết luận nhanh/chậm (lưu baseline bằng --save-baseline).
- `vision-bar-ratio` fixture: `synthetic HSV frame 860x732` — Dao động môi trường lớn (spread=62.3%, n=30); không đủ bằng chứng kết luận.
- `cv2-template-match` fixture: `rng(seed=7) 860x732 + template 40x40` — Dao động môi trường lớn (spread=67.8%, n=30); không đủ bằng chứng kết luận.
- `config-io` fixture: `tempdir global ConfigManager load/save/load` — Dao động môi trường lớn (spread=113.0%, n=30); không đủ bằng chứng kết luận.

*Sinh bởi `benchmarks/bench.py`.*