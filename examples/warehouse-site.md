# Al Wadi Logistics Yard

This fictional site has a vehicle gate, an indoor warehouse with two loading areas, and a fence running along the north and east boundaries. The design checks three target distances and assigns five cameras to two PoE switches.

| Area | Cameras | Purpose | Target distance | Target DORI | Switch |
| --- | --- | --- | ---: | --- | --- |
| Main gate | G-01 | Identify a person at the gate approach | 6 m | Identification | SW-01 |
| Warehouse loading areas A and B | W-01, W-02 | Recognize people moving through each loading area | 10 m | Recognition | SW-01 |
| North and east fence | P-01, P-02 | Detect a person within each planned fence view | 20 m | Detection | SW-02 |

The sample assumes one recording stream per camera, 30 days of continuous recording and a 20% storage margin. The gate and fence bitrates are scenario inputs. The warehouse bitrate uses the entered planning factor. The fence views are evaluated at the stated points. Check view overlap and obstructions before claiming continuous fence coverage.

## Three hand-calculated cases

All three lenses have a 90° horizontal field of view, so `tan(45°) = 1` and the scene width is twice the distance. At 30 days of continuous recording, each Mbps requires `30 × 24 × 3,600 ÷ 8,000,000 = 0.324 TB`.

| Case | Scene width | Horizontal density | Achieved DORI | Bitrate | Raw storage per camera |
| --- | ---: | ---: | --- | ---: | ---: |
| G-01, gate | 2 × 6 = 12 m | 3,840 ÷ 12 = 320 px/m | Identification | 8 Mbps entered | 8 × 0.324 = 2.592 TB |
| W-01, warehouse | 2 × 10 = 20 m | 2,560 ÷ 20 = 128 px/m | Recognition | 2,560 × 1,440 × 15 × 0.08 ÷ 1,000,000 = 4.42368 Mbps | 4.42368 × 0.324 = 1.43327232 TB |
| P-01, fence | 2 × 20 = 40 m | 1,920 ÷ 40 = 48 px/m | Detection | 2.5 Mbps entered | 2.5 × 0.324 = 0.81 TB |

W-02 repeats the W-01 assumptions and P-02 repeats the P-01 assumptions at their respective design points. All five camera views meet their assigned pixel-density target. The warehouse design reaches 128 px/m against 125 px/m, a margin of 3 px/m at 10 m. Confirm distance and lens framing on site.

## System totals and bill of quantities

- **Bitrate** is `8 + 2 × 4.42368 + 2 × 2.5 = 21.84736 Mbps`.
- **Raw recording storage** is `21.84736 × 0.324 = 7.07854464 TB`.
- **Planned usable storage** is `7.07854464 × 1.20 = 8.494253568 TB`.
- **SW-01** uses 3 of 8 PoE ports and `18 + 12 + 12 = 42 W` of its 90 W budget. Its highest port load is 18 W against a 30 W limit.
- **SW-02** uses 2 of 4 PoE ports and `9 + 9 = 18 W` of its 45 W budget. Its highest port load is 9 W against a 30 W limit.

| Item | Quantity | Specification |
| --- | ---: | --- |
| Outdoor varifocal camera | 1 | 8 MP stream at the gate |
| Indoor dome camera | 2 | 4 MP stream at each warehouse loading area |
| Outdoor bullet camera | 2 | 2 MP stream on each fence view |
| Managed PoE+ switch | 1 | 8 PoE ports, 90 W total, 30 W per port |
| Managed PoE+ switch | 1 | 4 PoE ports, 45 W total, 30 W per port |
| Usable recording capacity | 8.494253568 TB minimum | Includes 20% planning margin |

The [example inputs](warehouse-site.json) are available via the **Load example** action. Export that design to generate all four workbook sheets.
