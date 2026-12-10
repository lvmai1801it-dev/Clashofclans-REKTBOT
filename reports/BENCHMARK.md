# Engineering Harness — Benchmark offline

Chỉ đo xử lý dữ liệu và ảnh. Không có game, emulator hay mạng. Phương pháp p95: `nearest-rank: sorted[min(n - 1, ceil(0.95 * n) - 1)]`.

| Chỉ số | Giá trị |
|---|---|
| git_revision | c684113-dirty |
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
| `audit-index` | Đọc và lập chỉ mục toàn bộ source (AST) | 3 (1) | 3736.82 | 4045.13 | 3570.858 | 4045.13 | 12.69% | NO_BASELINE |
| `function-duplicates` | Phát hiện trùng lặp cấp hàm (3 tầng) | 3 (1) | 2915.495 | 3003.586 | 2849.103 | 3003.586 | 5.3% | NO_BASELINE |
| `block-duplicates` | Phát hiện trùng lặp khối lệnh (Block clones) | 3 (1) | 3401.239 | 3900.079 | 2954.348 | 3900.079 | 27.81% | NO_BASELINE |
| `full-audit` | Toàn bộ pipeline phân tích audit (không ghi file) | 3 (1) | 11574.709 | 12127.546 | 11288.757 | 12127.546 | 7.25% | NO_BASELINE |
| `vision-bar-ratio` | Đo % thanh tài nguyên HUD | 30 (3) | 0.201 | 0.396 | 0.159 | 0.509 | 173.44% | INCONCLUSIVE |
| `cv2-template-match` | Template matching trên khung 860x732 | 30 (3) | 22.86 | 30.713 | 17.225 | 31.325 | 61.68% | INCONCLUSIVE |
| `config-io` | Đọc/ghi config qua file tạm | 30 (3) | 4.346 | 6.422 | 2.892 | 7.258 | 100.49% | INCONCLUSIVE |

- `audit-index` fixture: `source/ (98 modules, 1270 symbols)` — Chưa có baseline hiệu năng tương thích để đối chiếu; không kết luận nhanh/chậm (lưu baseline bằng --save-baseline).
- `function-duplicates` fixture: `symbols=1270 min_similarity=0.85` — Chưa có baseline hiệu năng tương thích để đối chiếu; không kết luận nhanh/chậm (lưu baseline bằng --save-baseline).
- `block-duplicates` fixture: `modules=98 min_stmts=4 min_nodes=30` — Chưa có baseline hiệu năng tương thích để đối chiếu; không kết luận nhanh/chậm (lưu baseline bằng --save-baseline).
- `full-audit` fixture: `full source/ (98 modules)` — Chưa có baseline hiệu năng tương thích để đối chiếu; không kết luận nhanh/chậm (lưu baseline bằng --save-baseline).
- `vision-bar-ratio` fixture: `synthetic HSV frame 860x732` — Dao động môi trường lớn (spread=173.4%, n=30); không đủ bằng chứng kết luận.
- `cv2-template-match` fixture: `rng(seed=7) 860x732 + template 40x40` — Dao động môi trường lớn (spread=61.7%, n=30); không đủ bằng chứng kết luận.
- `config-io` fixture: `tempdir global ConfigManager load/save/load` — Dao động môi trường lớn (spread=100.5%, n=30); không đủ bằng chứng kết luận.

*Sinh bởi `benchmarks/bench.py`.*