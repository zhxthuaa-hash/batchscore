# BatchScore 中文说明

把不同批次的仿真计分结果合成一份报告，避免把 100 条历史和 900 条历史当作同等权重。计算方式为「合计计分值 ÷ 合计历史数」，不是简单地平均各批次的结果。

解压后，在文件夹里打开 PowerShell，已有 Python 3.10+ 时运行：

```powershell
py batchscore.py examples/batches.csv
py batchscore.py examples/batches.csv --format json
py -m unittest discover -s tests -v
```

示例是合成数据，两批基线合计 180 个事件、1000 条历史，每条历史 0.18。零计分允许，漏填会报错。同一条件和计分项的重复批次会被拦截，不同单位分组、不混算。JSON 结果列出输入文件指纹和批次编号，方便回查。

用自己的结果前，参照示例整理为六列：批次、条件、计分项、单位、历史数、原始总和。TOPAS 3.7 使用相匹配的 Sum 和 Histories，不是 Mean 和 Count_In_Bin。这个版本不直接读取 TOPAS 原始文件，也不输出统计误差。不要把相同种子或重叠作业重复计入。仓库不包含实验数据、所内参数或任何学籍文件。
