---
name: circuit-sim
description: 电路仿真与波形分析。用于通过仿真验证电路设计、执行电源瞬态与故障自动验收、排查供电或时序问题、扫描元件容差与负载工况、验证 Verilog 数字逻辑，或分析 SPICE RAW、VCD 和 Touchstone 数据。
---

# 电路仿真与波形分析

先检查 [运行环境](README.md)。若环境已配置 sim-python，可用它代替 python。可选的 sim-check 只验证工具链。

## 按任务选工具

- **电源设计、负载阶跃、容差或故障验证**　阅读 [电源验收](references/power.md)，用 scripts/power.py 在新目录执行计划，复核报告和模型适用性。

- **模拟电路、KiCad 网表、SPICE 波形**　按需读 [模拟电路与波形](references/spice.md)，使用 ngspice、spicelib 和 raw_convert。
- **数字逻辑、时序测试、VCD**　按需读 [数字电路与时序](references/digital.md)，使用 Icarus Verilog 和 vcdvcd。
- **Touchstone 网络参数**　用 `Python` 中的 `skrf.Network(path)` 读取文件。核对端口顺序、参考阻抗 `z0` 和频率范围。`s[:, 1, 0]` 是双端口的 S21，`f` 的单位是 Hz。只解释数据覆盖的频带。

## 从问题到结论

优先复用项目已有的模型、网表、测试台和运行命令。对设计验证，从拟验证的版本确定网络、器件值、工况和验收依据。按问题选择最小可验证电路。分析现有波形时，先核对信号、时间或频率单位及采样范围。

实际运行所需分析，保留可复现的命令、输入和关键结果。报告最差工况、对应测量值和阈值来源。没有明确阈值时给出量化结果与假设。区分仿真未完成、指标超限和模型未覆盖。标明影响结论的简化及对应的实测项目。
