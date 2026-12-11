# gpt-consult 一轮咨询：九步一张图

> 先本地想 → 打整包 → 发给 GPT → 逐部分取文/归档/复算 → 缺料补料、缺段再要（r 不封顶）→ 齐了才交付
>
> Typora 直接打开本文件即渲染；源码在 `03_simple.mmd`。

```mermaid
%%{init: {"theme":"neutral","themeVariables":{"primaryColor":"#ffffff","primaryTextColor":"#000000","primaryBorderColor":"#000000","lineColor":"#000000","secondaryColor":"#ffffff","tertiaryColor":"#ffffff","fontSize":"16px"},"flowchart":{"wrappingWidth":320,"htmlLabels":false,"curve":"basis","nodeSpacing":40,"rankSpacing":50}}}%%
flowchart TD
  A["① 先本地自己想办法<br/>读源码·跑实验·量数字"]
  B["② 打成完整附件包<br/>问题单+材料+上下文"]
  C["③ 整包发给 GPT"]
  D["④ GPT 第 r 次思考<br/>只写其中一部分"]
  E["⑤ 逐部分取文 + 三闸"]
  F["⑥ 归档 + 本地复算"]
  G{"⑦ 还缺什么？"}
  H["⑧ 补料 + 重压包"]
  I(["⑨ 完整方案"])
  A --> B
  B --> C
  C --> D
  D --> E
  E --> F
  F --> G
  G -->|"缺材料"| H
  H -.->|"整包重发，r ← r+1"| C
  G -->|"缺下一部分"| C
  G -->|"都齐了"| I
  classDef mono fill:#ffffff,stroke:#000000,stroke-width:2px,color:#000000;
  class A,B,C,D,E,F,H,I mono;
  class G mono;
  linkStyle 0,1,2,3,4,5,6,7,8,9 stroke:#000000,stroke-width:1.6px;
```
