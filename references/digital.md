# 数字电路与时序

若通过 WSL 运行 Icarus Verilog，需注意路径格式。在工程目录使用相对路径和正斜杠，避免传入 Windows 盘符路径。按项目替换顶层名、文件列表、宏定义和包含目录。

```powershell
iverilog -g2012 -s tb -o test.vvp design.sv tb.sv
if ($LASTEXITCODE -ne 0) { throw 'Compilation failed' }
vvp test.vvp
```

优先运行现有自检测试台。新建测试台时为目标行为设置可断言的期望值，考虑复位、边界输入、未知态和超时。失败用 `$fatal(1, ...)`，完成全部检查后打印成功标记。核对退出码与成功标记，避免把提前退出当作通过。

需要波形时在测试台的 initial 块加入 `$dumpfile("test.vcd");` 和 `$dumpvars(0, tb);`。分析已有 VCD 时直接读取。

```python
from vcdvcd import VCDVCD

wave = VCDVCD("test.vcd")
print(wave.timescale, wave.signals)
print(wave["tb.clk"].tv[:10])
```

用 `python` 执行脚本。按文件中的 timescale 将时间戳换成物理时间，使用实际层级信号名，保留 x 和 z。RTL 功能仿真只覆盖模型定义的逻辑与延迟，验证建立时间、保持时间或板级信号质量，需要相应的时序或电气模型。
