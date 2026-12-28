# 实验汇总

- 题目数：10
- 参考要点总数：49
- 评判模型：{'qwen-max': 10}
- 评判 winner：{'baseline': 4, 'enhanced': 6, 'tie': 0}
- 按 overall 比较：{'baseline': 1, 'enhanced': 4, 'tie': 5}（非平局符号检验 p=0.375）

| 系统 | 覆盖率 | 错误数 | 字数 | Accuracy | Completeness | Groundedness | Naturalness | Overall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 0.746 | 0.30 | 472.1 | 4.70 | 4.20 | 4.40 | 4.80 | 4.50 |
| enhanced | 0.751 | 0.00 | 389.7 | 4.90 | 4.40 | 4.70 | 4.90 | 4.80 |

| 题目 | 基线覆盖 | 增强覆盖 | 基线综合 | 增强综合 | winner | overall 比较 |
|---|---:|---:|---:|---:|---|---|
| Q01 介绍一下佛香阁 | 1.00 | 1.00 | 5 | 5 | baseline | tie |
| Q02 长廊有什么特点？ | 1.00 | 1.00 | 4 | 5 | enhanced | enhanced |
| Q03 排云殿是做什么用的？ | 0.80 | 0.80 | 5 | 5 | baseline | tie |
| Q04 仁寿殿在颐和园历史上有什么作用？ | 0.50 | 0.50 | 3 | 4 | enhanced | enhanced |
| Q05 慈禧太后和颐和园有什么关系？ | 0.60 | 0.60 | 5 | 5 | baseline | tie |
| Q06 光绪皇帝与颐和园有什么关系？ | 0.60 | 0.60 | 4 | 5 | enhanced | enhanced |
| Q07 王国维在颐和园的什么位置投湖？ | 1.00 | 0.80 | 5 | 4 | baseline | baseline |
| Q08 耶律楚材和颐和园有什么关系？ | 0.75 | 0.75 | 5 | 5 | enhanced | tie |
| Q09 昆明湖和西堤有什么特点？ | 0.50 | 0.75 | 5 | 5 | enhanced | tie |
| Q10 颐和园经历了哪些重要的历史事件？ | 0.71 | 0.71 | 4 | 5 | enhanced | enhanced |
