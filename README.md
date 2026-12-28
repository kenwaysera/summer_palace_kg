# 基于轻量化知识图谱的颐和园伴游讲解内容可控生成研究

毕业设计原型系统 · 王乐源（202311023001）· 数字媒体技术 · 指导教师 张园

本仓库实现了一个可运行的颐和园伴游讲解原型：

- 8 篇颐和园文本 → 结构化知识图谱（263 个实体 / 287 条三元组 / 109 种关系）；
- Neo4j 图数据库 + 全文索引 + 向量索引；
- 外挂 TransE 语义检索（64 维）；
- GraphRAG 基线讲解；
- GraphRAG + TransE + 人工校对图谱的增强讲解；
- FastAPI + 浏览器前端对比演示；
- 10 题对比实验与评判记录。

> 本仓库包含原型系统、运行说明和实验记录，不包含论文正文与答辩 PPT。

## 立即使用

演示页面（当前已在后台启动）：

**http://127.0.0.1:8000/**

重启或换机器后，双击项目根目录的 `start_all.cmd`，保持弹出的 PowerShell 窗口开启：

```text
start_all.cmd
```

也可以用 PowerShell 手动执行：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_all.ps1
```

服务端口：

| 服务 | 地址 | 说明 |
|---|---|---|
| Web 演示 | http://127.0.0.1:8000/ | FastAPI + 页面 |
| Neo4j | http://127.0.0.1:7474 | 本机副本，认证关闭 |
| one-api | http://127.0.0.1:3000 | OpenAI 兼容中转 |

**启动窗口不要关闭**；关闭后会停止本次启动的服务。

## 页面功能

1. **伴游讲解对比**：输入问题，生成 GraphRAG 基线版与 TransE 增强版，并展示相似实体、实体简介、补充三元组、2D 知识子图。
2. **语义检索**：输入实体名，查看 TransE 相似实体及 Neo4j 三元组。
3. **知识图谱**：使用本地 3D ForceGraph 查看全图或实体邻域子图。
4. **系统信息**：查看 Neo4j / GraphRAG / 大模型状态、图谱规模、TransE 指标。

推荐演示问题：

- 介绍一下佛香阁
- 长廊有什么特点？
- 王国维在颐和园的什么位置投湖？
- 慈禧太后和颐和园有什么关系？
- 颐和园经历了哪些重要的历史事件？

## 系统结构

```text
8 篇颐和园文本
   │
   ├── GraphRAG 1.2.2 中文提示词索引
   │      299 实体 / 367 关系 / 15 社区报告
   │      │
   │      └── local search ───────────────▶ 基线讲解
   │
   └── 结构化知识图谱（人工校对）
          263 实体 / 287 三元组
          │
          ├── Neo4j（全文索引 + 向量索引）
          ├── TransE（64 维，相似实体召回）
          │
          └── GraphRAG 讲解 + 相似实体 + 第一版提及实体
                  + 三元组子图 ───────────▶ 增强讲解
```

## 数据与图规模

| 项目 | 数量 |
|---|---|
| 输入文本 | 8 篇（见 `data/input/`） |
| 最终实体 | 263 |
| 最终三元组 | 287 |
| 关系类型 | 109 |
| 实体类型 | 14 |
| GraphRAG 实体 / 关系 | 299 / 367 |
| GraphRAG 社区报告 | 15 |
| TransE 维度 / 训练轮数 | 64 / 1000 |

数据来源说明：

- 结构化知识图谱以早期 256 节点图谱导出为基础，结合 8 篇文本做清洗、补全与人工校对；清洗过程、人工修正和新增关系见 `scripts/build_kg_dataset.py`、`scripts/apply_manual_review.py` 与 `data/triples/manual_review_changes.csv`。
- GraphRAG 索引独立从 8 篇文本抽取，和人工校对图谱不是同一份数据。这正是“基线 vs 增强”的对照来源。
- GraphRAG 最终表在 `graphrag/output/`，清洗后的图谱在 `data/triples/` 与 `data/embeddings/`。

## 环境

本机路径：

```text
D:\rag_project
├─ summer_palace_kg\       本项目
└─ tools\
   ├─ one-api\             one-api v0.6.8
   ├─ neo4j\               Neo4j 5.26.0（Java 26）
   └─ tiktoken-cache\      tiktoken 缓存
```

Python 环境：

| 环境 | Python | 用途 |
|---|---:|---|
| `summer_palace` | 3.10.20 | 知识图谱清洗、Neo4j 导入、TransE 训练 |
| `rag_test1` | 3.11.16 | GraphRAG、FastAPI、Web 演示、实验 |

`rag_test1` 关键版本：`graphrag 1.2.2`、`fastapi 0.112.0`、`uvicorn 0.30.6`、`neo4j 6.3.0`、`torch 2.2.2`、`pandas 2.3.3`、`numpy 1.26.4`、`requests 2.34.2`、`lancedb 0.17.0`、`tiktoken 0.8.0`。

完整包清单：

- [requirements_rag_test1.txt](docs/requirements_rag_test1.txt)
- [requirements_summer_palace.txt](docs/requirements_summer_palace.txt)

模型：

- 对话模型：`qwen-plus`
- 向量模型：`text-embedding-v1`
- 评判模型：`qwen-max`
- 通过本机 one-api 转发到阿里云 DashScope。

密钥：

- `graphrag/.env` 保存 one-api 的访问令牌。示例见 `graphrag/.env.example`。
- `tools/one-api/one-api.db` 保存上游渠道配置。
- 这两个文件包含凭据，**不要上传公开仓库或发给他人**，`.gitignore` 已排除。

## 手动启动（三个终端）

```powershell
# 1) one-api
$env:TIKTOKEN_CACHE_DIR='D:\rag_project\tools\tiktoken-cache'
Set-Location 'D:\rag_project\tools\one-api'
.\one-api.exe --port 3000 --log-dir logs
```

```powershell
# 2) Neo4j（Java 26 直连启动）
$env:JAVA_HOME='C:\Program Files\Java\jdk-26.0.2.1'
& 'C:\Program Files\Java\jdk-26.0.2.1\bin\java.exe' -cp 'D:\rag_project\tools\neo4j\lib\*' `
  -Dbasedir='D:\rag_project\tools\neo4j' org.neo4j.server.startup.Neo4jCommand console
```

```powershell
# 3) Web 演示
Set-Location 'D:\rag_project\summer_palace_kg'
& 'C:\Users\serak\.conda\envs\rag_test1\python.exe' -m uvicorn src.api_server:app `
  --host 127.0.0.1 --port 8000
```

`scripts/run_oneapi.ps1`、`scripts/run_neo4j.ps1`、`scripts/run_demo.ps1` 是上面三步的脚本化版本。

## 重建流程

### 1. 知识图谱与 TransE

```powershell
& 'C:\Users\serak\.conda\envs\summer_palace\python.exe' scripts\build_kg_dataset.py
& 'C:\Users\serak\.conda\envs\summer_palace\python.exe' scripts\apply_manual_review.py
& 'C:\Users\serak\.conda\envs\summer_palace\python.exe' scripts\import_neo4j.py
& 'C:\Users\serak\.conda\envs\summer_palace\python.exe' scripts\train_transe.py
```

- `import_neo4j.py` 会清空当前图谱再导入，并创建唯一约束、全文索引和向量索引。
- `train_transe.py` 会重新训练并写入 Neo4j 的 `transe_embedding` 属性。
- 当前 TransE 链接预测：MRR=0.300、Hits@1=0.214、Hits@3=0.357、Hits@10=0.464（留出 14 条测试三元组）。数据规模小，主要用它的相似实体召回能力。

### 2. GraphRAG 索引

索引已生成，直接使用即可。若需重建，注意以下实现细节：

- 本机 `graphrag 1.2.2` 的 `skip_workflows` 在 `api.build_index` 中不生效；直接 CLI 重跑会因重复抽取/社区检测而卡住。
- `graspologic` / `hyppo` 在本机导入极慢；社区由 `scripts/build_communities.py` 使用 NetworkX Louvain 生成 `base_communities.parquet`。
- `scripts/run_graphrag_final.py` 用补丁后的工作流列表完成最终表、社区报告和向量生成。
- 中文提示词在 `graphrag/prompts_zh_clean/`。

重建命令（会产生 LLM 调用费用）：

```powershell
& 'C:\Users\serak\.conda\envs\rag_test1\python.exe' scripts\run_graphrag_final.py
```

如改动输入文本或提示词，需要先重新完成基础抽取，再运行上述脚本。

## 实验

### 设计

- 固定 10 个问题，参考要点 49 条，问题与要点见 `data/eval/qa_set.json`；
- 基线：GraphRAG local search；
- 增强：GraphRAG 讲解 + TransE 相似实体 + 第一版提及实体 + Neo4j 三元组，再由 `qwen-plus` 二次生成；
- 评判：`qwen-max`，按参考要点评分，A/B 顺序交替，避免位置偏好；
- 指标：覆盖要点比例、错误数、Accuracy、Completeness、Groundedness、Naturalness、Overall。

### 结果（10 题）

| 系统 | 覆盖率 | 平均错误数 | 平均字数 | Accuracy | Completeness | Groundedness | Naturalness | Overall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| GraphRAG 基线 | 0.746 | 0.30 | 472.1 | 4.70 | 4.20 | 4.40 | 4.80 | 4.50 |
| TransE 增强 | 0.751 | 0.00 | 389.7 | 4.90 | 4.40 | 4.70 | 4.90 | 4.80 |

- 裁判总体判定：增强 6 题、基线 4 题；
- 按 overall 分数比较：增强 4 题、基线 1 题、平局 5 题；非平局符号检验 p=0.375，样本量小，不能作强显著性结论；
- 增强版平均更短，错误数更少，Accuracy / Groundedness / Overall 略高；
- 覆盖率仅从 0.746 到 0.751，提升有限。

完整逐题结果、裁判原始记录和人工抽检问题见：

- [04_实验与交付.md](docs/04_实验与交付.md)
- [experiment_summary.md](outputs/experiment_summary.md)
- [experiment_judged.json](outputs/experiment_judged.json)

复现实验：

```powershell
& 'C:\Users\serak\.conda\envs\rag_test1\python.exe' scripts\run_experiment.py
& 'C:\Users\serak\.conda\envs\rag_test1\python.exe' scripts\judge_experiment.py
& 'C:\Users\serak\.conda\envs\rag_test1\python.exe' scripts\summarize_experiment.py
```

## 已知局限

1. LLM 仍可能沿用或引入资料之外的知识。人工抽检发现 Q01 增强版仍把“大报恩延寿寺佛殿”写成佛香阁前身；参考要点没有覆盖这一性质，因此自动评判未扣分。
2. 参考要点法只能检验预设要点，不能覆盖所有史实错误；评判模型与生成模型同属 Qwen 系列，存在同源偏差。
3. 实验只有 10 题，差异不具统计显著性；需要扩充问题集和人工复核。
4. TransE 链接预测测试集只有 14 条三元组，MRR 不高；本系统主要用其相似实体召回。
5. GraphRAG local search 默认会用较长的 `full_content`，在本机 token 预算下容易放不进社区报告，因此本项目在内存中改用社区摘要进入 local search 上下文；完整报告仍保留在 parquet。
6. 3D 图谱依赖浏览器 WebGL；2D 子图不依赖 WebGL。
7. 自动截图环境受 Windows 沙箱限制，页面视觉效果需人工打开确认。

## 文档

- [01_数据与图谱验收.md](docs/01_数据与图谱验收.md)
- [02_双路讲解验收.md](docs/02_双路讲解验收.md)
- [03_Web演示验收.md](docs/03_Web演示验收.md)
- [04_实验与交付.md](docs/04_实验与交付.md)

## 目录结构（简）

```text
summer_palace_kg/
├─ data/
│  ├─ input/                 8 篇颐和园文本
│  ├─ triples/               清洗后实体/三元组、人工修改记录
│  ├─ embeddings/            TransE 模型、向量、指标
│  ├─ legacy_graph/          早期图谱导出
│  └─ eval/qa_set.json       10 题测试集与参考要点
├─ graphrag/
│  ├─ settings.yaml
│  ├─ prompts_zh_clean/      中文提示词
│  ├─ .env.example
│  └─ output/                GraphRAG 最终表、社区报告、向量库
├─ src/                      FastAPI、检索、TransE、讲解生成
├─ scripts/                  导入、训练、实验、验收、启动脚本
├─ web/                      前端页面、样式、JS、本地 vendor 库
├─ docs/                     分部分验收与实验/交付文档
├─ outputs/                  实验、验收、服务日志
├─ start_all.cmd             一键启动脚本
└─ README.md
```

## 依赖与致谢

本项目使用 GraphRAG 1.2.2、Neo4j、one-api、Qwen（通义千问）、vis-network 与 3d-force-graph。8 篇颐和园文本和早期图谱来自毕业设计资料；项目用于毕业设计原型研究，不作为官方讲解资料。
