# Engineering Harness V1.0 — Benchmark offline

Chỉ đo xử lý dữ liệu và ảnh. Không có game, emulator hay mạng. Median và p95 tính trên các lần chạy bên dưới.

| Chỉ số | Giá trị |
|---|---|
| python | 3.12.10 |
| platform | Windows-10-10.0.19045-SP0 |
| processor | AMD64 Family 23 Model 24 Stepping 1, AuthenticAMD |
| cpu_count | 8 |
| numpy | 2.5.4 |
| opencv | 5.0.0 |
| repeats | 5 |

| Benchmark | Mô tả | Lần chạy | Median (ms) | p95 (ms) | Min | Max |
|---|---|---|---|---|---|---|
| `audit-index` | Đọc và lập chỉ mục toàn bộ source (AST) | 5 | 1716.124 | 1879.323 | 1519.919 | 1879.323 |
| `audit-duplicates` | Phát hiện trùng lặp (3 tầng) | 5 | 26.425 | 30.807 | 24.766 | 30.807 |
| `vision-bar-ratio` | Đo % thanh tài nguyên HUD | 5 | 0.162 | 0.407 | 0.155 | 0.407 |
| `cv2-template-match` | Template matching trên khung 860x732 | 5 | 19.729 | 20.59 | 19.119 | 20.59 |
| `config-io` | Đọc/ghi config qua file tạm | 3 | 2.911 | 5.832 | 2.869 | 5.832 |

- `audit-index`: {"modules": 99, "symbols": 1286}
- `audit-duplicates`: {"identical": 5, "renamed": 3, "near": 36}
- `vision-bar-ratio`: {"frame": "860x732", "bars": 3}
- `cv2-template-match`: {"screen": "860x732", "template": "40x40"}
- `config-io`: {"scope": "temp folder, global config only"}

*Sinh bởi `benchmarks/bench.py`. Máy và phiên bản thư viện đi kèm ở trên để lần đo sau so sánh được.*