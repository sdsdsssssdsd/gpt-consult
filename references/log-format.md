# Local Q&A log format

One file per project: `docs/GPT-CONSULT-LOG.md`. Append one section per round.

The header must state the discipline **before** any content, so a reader who
lands mid-file cannot mistake the log for evidence:

```markdown
# 外部咨询问答链（GPT）

> 这个文件是**外部咨询**的原文存档。它**不是**判据，也**不是**科学结论 ——
> 项目里任何一条 PASS/FAIL 都只能来自 `outputs/QA/`。
> 它的用途是：把"我们为什么去动某一行代码"这条推理链留下来，
> 包括**被证伪的预测**。
>
> 纪律（与项目其他地方一致）：
> * 咨询给出的**每一个数字**都要在本地重算过才允许引用；
> * 咨询给出的**每一个预测**都要当成待证伪的假设，并把实测结果写回来；
> * 结论只写进 `docs/`，**不进** `runtime/`、**不进** 任何判据。
```

## Per-round section

```markdown
## 第 N 轮 —— <短标题>（第 <项目轮次> 轮）

**我问的**：<2–4 sentences. The setup, the measurement that contradicts, and
the numbered asks. Enough that the reader does not need the zip.>

**它给的怀疑 / 答案**：

<The core of the answer, condensed. Keep the *reasoning chain*, drop the
pleasantries. Quote the decisive sentence verbatim when it is decisive.>

**我的验证（实测，不是转述）**：

```
<the local measurement that tests the claim, with the exact numbers>
```

⇒ <what the measurement establishes, in one sentence.>

**它自己的证伪条件**：<if the answer stated one, quote it. If it did not,
say so explicitly — an unfalsifiable answer is a weak answer.>

**实测结果**：

| 它的预测 | 实测 | 判定 |
| --- | --- | --- |
| … | … | ✅ 命中 / ❌ 没发生 |
| … | … | … |

⚠️ <call out anything that looked like an improvement but was not — e.g. a
median that went to 0.0 because the sample count collapsed. This is the single
most valuable line in most rounds.>

**它给的答案（原文见下）**：<or "原文见下" pointing at the appendix>
```

## Rules

1. **Falsified predictions stay in.** A log with only hits is marketing. The
   most useful entries in practice were the ones where the consultation was
   *wrong* and the local measurement said so.
2. **"Improved" needs a sample count.** A metric that got better because its
   apparatus collapsed is not an improvement; write the sample count next to
   every median you cite as evidence of progress.
3. **Recompute, then quote.** Never paste a number from the answer into the log
   without re-deriving it; mark the ones you re-derived.
4. **Record the withdrawal.** If you added a criterion on the strength of an
   answer and later withdrew it, the withdrawal goes in the log with its reason.
   That is how the next person avoids re-adding it.
5. **Keep the raw answer.** Append it verbatim (or as a collapsed appendix) so
   the condensation can be audited later.

## What belongs in the *project* docs, not here

If an answer changes how a tool or criterion is written, the *reason* belongs
next to that code — in the code comment and the relevant `docs/T1A8-*.md` — with
a pointer back to this log. The log records the conversation; the code records
the decision.
