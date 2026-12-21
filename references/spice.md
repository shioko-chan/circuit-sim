# 模拟电路与波形

## 从原理图建模

已有可运行网表时直接使用。KiCad 需要导出时在工作副本或独立输出目录执行，保留模型的相对引用。

```powershell
kicad-cli sch export netlist --format spice --output circuit.cir circuit.kicad_sch
```

核对地节点 0、器件模型、符号引脚与 .SUBCKT 端口顺序、激励和分析指令。厂商宏模型先用其参考工况复核。缺少模型时可用可解释的等效电路限定结论，例如用脉冲电流源模拟射频或功放的供电负载。理想稳压源无法验证环路响应、限流或欠压关断。

## 批处理

在网表及依赖可解析的目录运行。下列两种调用按产物选择。每个工况使用新文件名或独立目录，避免读取旧结果。

**获取波形**　网表含 .tran、.ac 或 .dc 等分析指令时，用 RAW 保留数据。需要表格时再转 CSV。

```powershell
ngspice -n -b -o run.log -r run.raw circuit.cir
raw_convert -D ngspice -s ',' -o run.csv run.raw
```

**获取 .measure 测量值**　批处理时省略 `-r`，从日志读取每个预期指标。同时需要波形时可分别调用。依赖项目 .spiceinit 的模型需保留该配置，去掉跳过它的 `-n`。

```powershell
ngspice -n -b -o measurements.log circuit.cir
```

检查退出码、日志中的收敛和模型错误、失败的测量、采样终点及结果是否有限。退出码为零时仍可能有 .measure 未找到交点。若交点缺失，区分信号确实未达阈值、时间窗不足与仿真中断。

## 分析与扫描

用 `python analyze.py` 运行。示例针对单次瞬态分析，用实际信号名和目标时间窗替换示例值。交流结果保留复数，计算增益时取输出与输入的比值。

```python
import numpy as np
from spicelib import RawRead

raw = RawRead("run.raw", dialect="ngspice")
print(raw.get_trace_names())
t, v = raw.get_axis(), raw.get_wave("v(out)")
window = (t >= 1e-3) & (t <= 5e-3)
if t[0] > 1e-3 or t[-1] < 5e-3 or not window.any() or not np.isfinite(v[window]).all():
    raise ValueError("Incomplete measurement window")
i = np.flatnonzero(window)[np.argmin(v[window])]
print(float(t[i]), float(v[i]))
```

扫描时从同一基准电路改变有依据的参数，记录参数组合及指标。电源问题尤其关注源阻抗、电容有效容量、负载边沿与持续时间。将启动阶段和稳态分开判断。对接近限值的尖峰缩小最大时间步长复算，确认结果对步长的敏感性。
