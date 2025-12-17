# Continue writing Dream of the Red Chamber

这是一个《红楼梦》后 40 回（第 81–120 回）的**大纲**与**续写文本**成果集，按不同模型分别存放。

## 大纲放在哪里？

- **项目内置大纲**：`outline/dagang_*.json`
  - 命名形式：`outline/dagang_<model>.json`
  - 例如：`outline/dagang_kimi-k2.json`

> 说明：如果你后续用脚本重新生成，大纲也可能出现在项目根目录下的 `dagang_<model>.json`（与 `outline/` 目录并存）。

## 续写内容放在哪里？

- **按模型分别存放**：`续写内容_<model>/`
  - **单回正文**：`续写内容_<model>/第<回数>回_<回目>.txt`
  - **汇总文本**：`续写内容_<model>/全部续写内容.txt`
  - **汇总 JSON**：`续写内容_<model>/全部续写内容.json`

例如（以 kimi-k2 为例）：

- `续写内容_kimi-k2/第81回_...txt`
- `续写内容_kimi-k2/全部续写内容.txt`
- `续写内容_kimi-k2/全部续写内容.json`

## 怎么快速找某一回？

- **按回数找**：在对应的 `续写内容_<model>/` 目录里搜索 `第85回_` 这类文件名
- **看整本汇总**：直接打开 `续写内容_<model>/全部续写内容.txt`

## 代码入口（可忽略）

若你确实需要运行脚本，入口在：`src/run_dagang_xuxie.py`



