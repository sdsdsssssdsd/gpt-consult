# `QUESTION.md` template

Copy this skeleton, fill every section, delete nothing. The sections marked
**(required)** are the ones whose absence produces a useless answer.

---

```markdown
# 咨询问题：<一句话，把问题本身写完>

## 0. 环境（固定，不是变量）        <!-- required -->

<version strings, OS, exact command line, tick rate, any flag that is part of
the setup. If a value is a variable in your experiments, say so here and then
hold it fixed.>

## 1. 背景：我们要判的是什么        <!-- required -->

<The contract/requirement this serves, quoted from the file that declares it,
with the file path. Include the *declaring* code, not a paraphrase — the reader
needs to see the intent, not your summary of it.>

## 2. 我已经排除的（实测，不是推理）  <!-- required -->

### 2.1 <hypothesis you killed>
<the ONE variable you changed, the two numbers, and the conclusion.>

### 2.2 <next hypothesis you killed>
…

*A consultation without this section returns your own discarded guesses.*

## 3. 实测数据 —— 我卡住的地方       <!-- required -->

<a table. Columns: run id, parameters, every quantity in question, and n.
If a quantity is constant/varying across samples, show min/max/first/last —
that shape is often the whole clue.>

| run | params | q1 | q2 | q2_min | q2_max | q2_first | q2_last | n |
|---|---|---|---|---|---|---|---|---|
| … | … | … | … | … | … | … | … | 120 |

### 我卡住的 N 点

**(a)** <the anomaly, stated as a contradiction, with the numbers>.
**(b)** …
**(c)** …

<If you added a criterion on top of the suspicious quantity and then withdrew
it, say so and say why. That is evidence of discipline, and it tells the reader
exactly how uncertain you are.>

## 4. 我想问的                        <!-- required -->

1. <question — one sentence, answerable>
2. …
3. …

*Numbered, and each one answerable without reading your mind.*

## 5. <optional second, related question>

<Same shape: setup, table, numbered asks. Keeping related-but-distinct
questions in one package is fine; mixing unrelated ones is not.>

## 6. 附上的文件                      <!-- required -->

```
QUESTION.md                      本文件
src/…                            产生上面每个量的代码
contract/…                       定义阈值/意图的文件
raw/…                            原始测量（说明**去掉了什么**）
```

⚠️ 我自己重算过每一个我引用的数字；请也把结论标注成"需要在本地复核的假设"。
```

---

## Why each required section exists

| section | what it prevents |
| --- | --- |
| 0 环境 | "works on my machine" answers; unstated version drift |
| 1 背景 | the reader inventing a requirement you don't have |
| 2 已排除 | getting your own dead hypotheses handed back as insight |
| 3 数据 | opinions instead of arithmetic; a table forces n and spread |
| 4 问题 | a wall of prose answered partially |
| 6 附件 | "please share the code/data" round-trips |

## Two habits that pay off

**Show the shape, not just the centre.** The decisive clue in the worked
example was not any single value — it was that one quantity was *bit-identical
across 120 samples in four separate runs*, while another varied. A table of
medians alone would have hidden it. Print `min/max/first/last/n` for anything
suspicious.

**Say what you stripped when slimming raw data.** "`raw/*.slim.json` keeps only
`report.diagnostics`, `report.streaming`, `report.world`" lets the reader know
whether the missing part could have mattered.
