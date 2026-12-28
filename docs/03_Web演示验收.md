# 第 3 部分验收：Web 演示

## 访问地址

**http://127.0.0.1:8000/**

服务当前在后台运行，使用的是 `rag_test1` 环境。

如果服务停止，可在项目目录下重新启动：

```powershell
cd D:\rag_project\summer_palace_kg
C:\Users\serak\.conda\envs\rag_test1\python.exe -m uvicorn src.api_server:app --host 127.0.0.1 --port 8000
```

## 页面功能

1. **伴游讲解对比**：输入问题，选择“生成对比 / 仅 GraphRAG / 仅增强”，显示基线与增强讲解、语义相近实体、实体简介、补充三元组和 2D 知识子图。
2. **语义检索**：输入实体和 Top K，显示 TransE 相似实体、相似度进度条和该实体的三元组。
3. **知识图谱**：使用本地 3D ForceGraph 查看全部图谱或某个实体的邻域子图，可点击节点聚焦；提供 Neo4j Browser 链接。
4. **系统信息**：显示 Neo4j 状态、GraphRAG 状态、LLM 配置、知识图谱/GraphRAG 数量、TransE 指标，并提供“检测大模型连接”。

## 已完成的接口验证

| 检查 | 结果 |
|---|---|
| `/` | 200，页面标题正确 |
| `/static/styles.css` | 200 |
| `/static/app.js` | 200 |
| vis-network / 3d-force-graph 本地库 | 200 |
| `/api/health` | Neo4j=true，GraphRAG=true，263 实体 / 287 关系，模型 qwen-plus |
| `/api/stats` | KG 263/287；GraphRAG 299/367、15 社区报告；TransE MRR 0.300、Hits@10 0.464 |
| `/api/graph/all` | 263 节点、287 关系 |
| `/api/similar`（佛香阁） | 排云殿 0.893、长廊 0.828、乐寿堂 0.806、仁寿殿 0.739、玉澜堂 0.733 |
| `/api/graph?entity=佛香阁` | 10 节点、9 关系 |
| `/api/guide`（compare，佛香阁） | HTTP 200，约 20 秒，基线 492 字，增强 295 字 |
| `/api/health?check_llm=true` | `llm_ping: true` |

静态检查结果：
- `app.js` 通过 Node 语法检查；
- HTML 中的 36 个 id 与 JS 使用的 31 个 id 全部匹配，无缺失；
- 5 个静态资源文件全部存在；
- vis-network 和 3d-force-graph 均为 UMD 本地库，3d-force-graph 1.81.4 暴露 `ForceGraph3D` 全局。

## 已知限制

- 本环境中的无头 Edge 受 Windows 沙箱限制，无法创建浏览器配置目录，因此没有生成自动截图；页面最终视觉效果需要你在浏览器中打开确认。
- 3D 图谱依赖 WebGL，若浏览器禁用 WebGL，3D 图可能不显示，但 2D 子图和对比讲解不受影响。
- 讲解接口会实时调用 GraphRAG 与 qwen-plus，生成时间约 20 秒以上；页面已显示加载状态。
- 第 2 部分记录的两个事实归属问题仍然存在，不影响页面运行，后续可在实验部分处理。

## 下一步

第 4 部分：实验测试题、对比结果整理、README、启动脚本与交付文档。等确认后再开始。
