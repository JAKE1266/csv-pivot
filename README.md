# csv-pivot

![Python](https://img.shields.io/badge/python-3.8%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Tests](https://img.shields.io/badge/tests-52%20passing-success)
![Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)

零依赖的 CSV 分组透视工具 —— 一条命令完成 group by → 聚合 → 排序 → 渲染。

- **聚合丰富**：`count / sum / avg / min / max / first / last / uniq` 八种函数
- **灵活分组**：`--group` 可指定多列组合；`--where` 可多列精确过滤
- **数字智能**：`sum/avg/min/max` 自动解析 int/float，解析失败报出**行号 + 列名**
- **排序取 Top**：`--sort` 数值排序，`--top N` 取前 N 行
- **三种输出**：对齐纯文本（CJK 宽度对齐）/ Markdown 表格 / CSV
- **零依赖**：标准库 `csv` + `dataclasses`，Python ≥ 3.8

## 安装

```bash
pip install csv-pivot
```

## 真实运行示例

对 `samples/sales.csv`（8 条销售记录，含华东/华北/华南三个大区）：

按地区汇总销售额：

```console
$ python -m csv_pivot samples/sales.csv -g region -a amount:sum:total
| region | total |
|--------|-------|
| 华东   | 2400  |
| 华北   | 1775  |
| 华南   | 150   |
```

多聚合：每地区订单数与销售额：

```console
$ python -m csv_pivot samples/sales.csv -g region -a order:count:n -a amount:sum:total
| region | n | total |
|--------|---|-------|
| 华东   | 3 | 2400  |
| 华北   | 3 | 1775  |
| 华南   | 2 | 150   |
```

过滤（`--where status:done`，仅统计已完成订单）：

```console
$ python -m csv_pivot samples/sales.csv -g region -a amount:sum --where status:done
| region | amount_sum |
|--------|------------|
| 华东   | 2400       |
| 华北   | 1500       |
| 华南   | 150        |
```

按销售额降序取 Top 2：

```console
$ python -m csv_pivot samples/sales.csv -g region -a amount:sum:total -s total --desc --top 2
| region | total |
|--------|-------|
| 华东   | 2400  |
| 华北   | 1775  |
```

输出 Markdown 表格（`--format md`）：

```console
$ python -m csv_pivot samples/sales.csv -g region -a amount:sum:total -f md
| region | total |
| --- | --- |
| 华东 | 2400 |
| 华北 | 1775 |
| 华南 | 150 |
```

管道输入（`-` 表示 stdin）：

```console
$ type sales.csv | python -m csv_pivot - -g region -a amount:sum
```

## 作为库使用

```python
from csv_pivot import Agg, pivot, read_rows, sort_table, to_markdown

rows = read_rows("samples/sales.csv")
t = pivot(rows, ["region"], [Agg.parse("amount:sum:total")])
t = sort_table(t, "total", reverse=True)
print(to_markdown(t))
```

`pivot(rows, group, aggs, where=None)` 返回 `Table(columns, rows)`；`where` 为
`{"列": "值"}` 的精确匹配字典。`Agg.parse("列:函数[:输出名]")` 省略函数时默认 `count`。

## 命令参数速查

| 参数 | 含义 |
|------|------|
| `-g, --group 列` | 分组列，可重复（至少 1 个） |
| `-a, --agg 列:函数[:输出名]` | 聚合定义，可重复 |
| `--where 列:值` | 精确过滤，可重复（多列同时约束） |
| `-s, --sort 列` | 按输出列排序（默认数值升序） |
| `--desc` | 降序（配合 `--sort`） |
| `--top N` | 取前 N 行（无 `--sort` 时按最后一列降序） |
| `-f, --format {text,md,csv}` | 输出格式，默认 `text` |

## 设计取舍

- **错误带定位**：数值解析失败时输出「第 N 行：列 'x' 的值 'y' 无法解析为数字」，CSV 脏数据一眼定位
- **缺值不算 0**：`sum/avg/min/max` 遇到全空值返回空串而非 0，避免把"无数据"误当"零"
- **结果保持顺序**：分组结果按首次出现顺序排列，排序是显式动作，不悄悄改序
- **CJK 宽度对齐**：纯文本渲染按东亚字符宽度计算列宽，中文表格不歪斜
- **Markdown 安全**：表头与单元格中的反斜杠、竖线会转义，换行统一转为 `<br>`，CSV 与纯文本保持原数据
- **UTF-8 管道**：stdin/stdout/stderr 显式使用 UTF-8，Windows 默认编码下也能处理中文；非法输入明确报错，不静默替换
- **零依赖**：`pip install csv-pivot` 不拉任何包

## 运行测试

```bash
python -m unittest discover -s tests
# Ran 52 tests ... OK
```

CI 会构建 wheel/sdist，并在 Ubuntu、Windows、macOS 的 Python 3.8/3.9/3.11/3.13 上从仓库外安装真实 wheel，运行安装冒烟与全部测试。

## 项目结构

```
csv-pivot/
├── .github/workflows/ci.yml
├── CHANGELOG.md
├── LICENSE
├── MANIFEST.in
├── csv_pivot/
│   ├── __init__.py
│   ├── __main__.py
│   └── core.py
├── pyproject.toml
├── samples/
│   └── sales.csv
├── tests/
│   ├── smoke_installed.py
│   ├── test_cli.py
│   └── test_core.py
└── README.md
```

## License

MIT
