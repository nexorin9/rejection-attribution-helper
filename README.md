# 医保拒付归因助手 (Rejection Attribution Helper)

## 一句话价值

将医保拒付代码「翻译」成具体医嘱+诊断的归因说明，解决医保办申诉无据可依的核心痛点。

## 目标岗位

- 医保办科员（每日处理拒付申诉，高频）
- 科室经管员（每周汇总）

## 触发场景

收到医保平台回传拒付记录后，需要快速定位引发拒付的医嘱和诊断，生成申诉材料草稿。

## 核心功能

1. **CSV 双通道解析**：医保结算回传 + HIS 医嘱 + 电子病历诊断
2. **拒付代码解析**：从 reject_code 提取政策条款引用
3. **医嘱-诊断关联引擎**：基于时间窗口匹配关联医嘱和诊断
4. **LLM 归因生成**：将拒付代码「翻译」成叙事性归因说明
5. **申诉材料生成**：Word/PDF/TXT 多格式申诉草稿
6. **归因台账导出**：CSV 格式供科室核对签字存档

## 技术栈

Python 3.10+：数据解析 + LLM 调用（OpenAI compatible）+ 文档生成（python-docx）

## 安装说明

```bash
pip install -r requirements.txt
```

## 快速开始

```bash
# 使用样例数据运行演示
python demo.py

# 或者使用 CLI
python -m src.cli attr \
  --settlement-csv data/sample/settlement_sample.csv \
  --his-orders-csv data/sample/his_orders_sample.csv \
  --emr-diagnosis-csv data/sample/emr_diagnosis_sample.csv \
  --output-dir output/ \
  --mock-llm
```

## MVP 验收故事

输入3条脱敏拒付记录（含 reject_code, amount, settle_date）+ 对应时间段 HIS 医嘱 CSV + 诊断 CSV → 输出归因路径说明（每条拒付对应哪条医嘱/哪个诊断）+ 申诉材料草稿（TXT/Word）+ 科室归因台账 CSV；医保办科员确认归因路径正确；全流程 < 5 分钟

## 目录结构

```
rejection-attribution-helper/
├── src/
│   ├── models.py                    # Pydantic 数据模型
│   ├── data_parser.py               # CSV 双通道解析器
│   ├── reject_code_parser.py         # 拒付代码解析器
│   ├── attribution_engine/
│   │   ├── query_engine.py          # 医嘱-诊断关联查询
│   │   ├── llm_attributor.py        # LLM 归因生成
│   │   └── result_processor.py      # 归因结果后处理
│   ├── appeal_draft_generator/
│   │   ├── word_generator.py        # Word 申诉材料生成
│   │   ├── pdf_generator.py         # PDF 申诉材料生成
│   │   └── txt_generator.py         # TXT 申诉草稿生成
│   ├── output_formatter/
│   │   ├── csv_formatter.py         # CSV 台账格式化
│   │   └── html_reporter.py         # HTML 报告生成
│   ├── human_review.py              # 人工复核流程
│   ├── audit_logger.py             # 审计日志
│   ├── performance.py              # 性能优化
│   ├── config/
│   │   └── field_mapping.py        # 字段映射配置
│   ├── mock/
│   │   └── mock_llm_server.py      # Mock LLM API
│   ├── cli.py                      # CLI 主入口
│   ├── exceptions.py                # 自定义异常
│   └── config.yaml                  # 配置文件
├── data/sample/                     # 脱敏样例数据
├── tests/                          # 单元测试
└── README.md
```

## 常见问题

**Q: 需要真实 API key 吗？**
A: 不需要，可以使用 `--mock-llm` 参数使用内置 Mock LLM API 进行测试。

**Q: 支持哪些医院的数据格式？**
A: 支持通过 `config.yaml` 配置字段映射，适应不同医院的字段命名习惯。

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |