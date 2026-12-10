# Engineering Harness — Benchmark offline

Chỉ đo xử lý dữ liệu và ảnh. Không có game, emulator hay mạng. Phương pháp p95: `nearest-rank: sorted[min(n - 1, ceil(0.95 * n) - 1)]`.

| Chỉ số | Giá trị |
|---|---|
| git_revision | de96fa2-dirty |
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
| `audit-index` | Đọc và lập chỉ mục toàn bộ source (AST) | 3 (1) | 3874.908 | 4574.065 | 3547.094 | 4574.065 | 26.5% | NO_BASELINE |
| `function-duplicates` | Phát hiện trùng lặp cấp hàm (3 tầng) | 3 (1) | 2639.164 | 2713.475 | 2087.407 | 2713.475 | 23.72% | NO_BASELINE |
| `block-duplicates` | Phát hiện trùng lặp khối lệnh (Block clones) | 3 (1) | 2824.471 | 2974.409 | 2281.23 | 2974.409 | 24.54% | NO_BASELINE |
| `full-audit` | Toàn bộ pipeline phân tích audit (không ghi file) | 3 (1) | 10827.041 | 13529.131 | 10748.465 | 13529.131 | 25.68% | NO_BASELINE |
| `vision-bar-ratio` | Đo % thanh tài nguyên HUD | 30 (3) | 0.406 | 3.423 | 0.282 | 7.828 | 1856.48% | INCONCLUSIVE |
| `cv2-template-match` | Template matching trên khung 860x732 | 30 (3) | 39.467 | 49.841 | 32.515 | 66.593 | 86.35% | INCONCLUSIVE |
| `config-io` | Đọc/ghi config qua file tạm | 30 (3) | 8.011 | 9.371 | 5.323 | 9.586 | 53.22% | INCONCLUSIVE |

- `audit-index` fixture: `source/ (98 modules, 1291 symbols)` — Chưa có baseline hiệu năng tương thích để đối chiếu; không kết luận nhanh/chậm (lưu baseline bằng --save-baseline).
- `function-duplicates` fixture: `symbols=1291 min_similarity=0.85` — Chưa có baseline hiệu năng tương thích để đối chiếu; không kết luận nhanh/chậm (lưu baseline bằng --save-baseline).
- `block-duplicates` fixture: `modules=98 min_stmts=4 min_nodes=30` — Chưa có baseline hiệu năng tương thích để đối chiếu; không kết luận nhanh/chậm (lưu baseline bằng --save-baseline).
- `full-audit` fixture: `full source/ (98 modules)` — Chưa có baseline hiệu năng tương thích để đối chiếu; không kết luận nhanh/chậm (lưu baseline bằng --save-baseline).
- `vision-bar-ratio` fixture: `synthetic HSV frame 860x732` — Dao động môi trường lớn (spread=1856.5%, n=30); không đủ bằng chứng kết luận.
- `cv2-template-match` fixture: `rng(seed=7) 860x732 + template 40x40` — Dao động môi trường lớn (spread=86.3%, n=30); không đủ bằng chứng kết luận.
- `config-io` fixture: `tempdir global ConfigManager load/save/load` — Dao động môi trường lớn (spread=53.2%, n=30); không đủ bằng chứng kết luận.

*Sinh bởi `benchmarks/bench.py`.*