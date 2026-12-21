# circuit-sim

Codex 电路仿真技能。支持 ngspice 瞬态批量验收，并提供 KiCad、数字仿真、RAW、VCD 和 Touchstone 分析指南。电源执行器可独立用于命令行或 CI。

## 安装与验证

将仓库克隆到 Codex 技能目录下的 circuit-sim。建议使用 Python 3.12 的独立虚拟环境，安装 ngspice 并确保终端能调用。Windows 可把 NGSPICE_BINARY 设为 ngspice_con.exe 的完整路径。

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/power.py examples/step.json results/rc
```

测试应通过。最后一条命令演示故障检出，预期退出码 1。打开 results/rc/report.html 查看四个工况。重复执行时指定不同的输出目录。

[电源工作流与配置](references/power.md) · [模拟电路](references/spice.md) · [数字逻辑](references/digital.md)

可选工具按需安装。数字电路使用 Icarus Verilog 和 vcdvcd，网络参数使用 scikit-rf，原理图导出使用 KiCad CLI。仅运行可信输入。这里不包含任何芯片厂商模型或私有硬件设计。
