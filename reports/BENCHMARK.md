# Engineering Harness — Benchmark offline

Chỉ đo xử lý dữ liệu và ảnh. Không có game, emulator hay mạng. Phương pháp p95: `nearest-rank: sorted[min(n - 1, ceil(0.95 * n) - 1)]`.

| Chỉ số | Giá trị |
|---|---|
| git_revision | d88d832-dirty |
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
| `audit-index` | Đọc và lập chỉ mục toàn bộ source (AST) | 3 (1) | 2483.53 | 2627.224 | 2433.204 | 2627.224 | 7.81% | NO_BASELINE |
| `function-duplicates` | Phát hiện trùng lặp cấp hàm (3 tầng) | 3 (1) | 1913.418 | 1930.954 | 1907.085 | 1930.954 | 1.25% | NO_BASELINE |
| `block-duplicates` | Phát hiện trùng lặp khối lệnh (Block clones) | 3 (1) | 2117.758 | 2430.546 | 2093.408 | 2430.546 | 15.92% | NO_BASELINE |
| `full-audit` | Toàn bộ pipeline phân tích audit (không ghi file) | 3 (1) | 9828.033 | 10405.32 | 9595.38 | 10405.32 | 8.24% | NO_BASELINE |
| `vision-bar-ratio` | Đo % thanh tài nguyên HUD | 30 (3) | 0.195 | 0.225 | 0.163 | 0.261 | 50.31% | INCONCLUSIVE |
| `cv2-template-match` | Template matching trên khung 860x732 | 30 (3) | 22.448 | 27.291 | 19.849 | 29.669 | 43.74% | INCONCLUSIVE |
| `config-io` | Đọc/ghi config qua file tạm | 30 (3) | 3.624 | 4.782 | 2.576 | 4.975 | 66.21% | INCONCLUSIVE |

- `audit-index` fixture: `source/ (101 modules, 1291 symbols)` — Chưa có baseline hiệu năng tương thích để đối chiếu; không kết luận nhanh/chậm (lưu baseline bằng --save-baseline).
- `function-duplicates` fixture: `symbols=1291 min_similarity=0.85` — Chưa có baseline hiệu năng tương thích để đối chiếu; không kết luận nhanh/chậm (lưu baseline bằng --save-baseline).
- `block-duplicates` fixture: `modules=101 min_stmts=4 min_nodes=30` — Chưa có baseline hiệu năng tương thích để đối chiếu; không kết luận nhanh/chậm (lưu baseline bằng --save-baseline).
- `full-audit` fixture: `full source/ (101 modules)` — Chưa có baseline hiệu năng tương thích để đối chiếu; không kết luận nhanh/chậm (lưu baseline bằng --save-baseline).
- `vision-bar-ratio` fixture: `synthetic HSV frame 860x732` — Dao động môi trường lớn (spread=50.3%, n=30); không đủ bằng chứng kết luận.
- `cv2-template-match` fixture: `rng(seed=7) 860x732 + template 40x40` — Dao động môi trường lớn (spread=43.7%, n=30); không đủ bằng chứng kết luận.
- `config-io` fixture: `tempdir global ConfigManager load/save/load` — Dao động môi trường lớn (spread=66.2%, n=30); không đủ bằng chứng kết luận.

*Sinh bởi `benchmarks/bench.py`.*