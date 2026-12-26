# Faultline · three replicas, one missing write

[Open Faultline · 在线体验](https://loaff123.github.io/faultline/)

**English** · An isolated, single-partition replication lab. Click Replay, then GET. N2 confirms parcel = north at tick 31. A later read returns an empty value. Select Fixed to keep the same external schedule. The write now has no definitive reply, so this read is consistent. Move the live isolation slider across tick 30 to see why a majority matters. Choose stale read or repeated CAS for two more counterexamples.

Arrows show a selection of protocol messages, with the term and available log index on hover or keyboard focus. Inspect messages includes delivered heartbeats and successful acknowledgements. The cursor filters the timeline. History and verdict show the entire run. Space toggles replay, arrows step and R resets when focus is outside a control. Process log opens recorded events from a separate native experiment. The live slider runs a smaller, one-entry model with fixed elections. It does not drive the native cluster. Save evidence exports the selected reduced incident or process trace. The repository includes original traces too.

## Rebuild

Linux, CPython 3.12.16, standard library only. Install no project packages. Run from the repository root with assertions enabled. Core tests require no network. Process and browser checks need loopback TCP. Open dist/faultline/index.html directly after building, or test the project path at http://127.0.0.1:8080/faultline/ using the final command below. Stop with Ctrl+C.

```bash
python3 incidents.py
python3 verify.py && python3 protocol_test.py && python3 suite.py && python3 native.py
python3 build.py
bash tests/reproduce.sh
python3 -m http.server 8080 --bind 127.0.0.1 --directory dist
```

- The first command checks both variants, original and reduced schedules and all final single deletions. Generate the records anew with `python3 incidents.py --discover`. Recheck pinned outputs with `sha256sum -c deps/incidents.sha256`. Each experiments/{early,stale,retry}.json contains inputs, logs, client histories, trigger information, reduction attempts and verdicts.
- Full runs use 4 worker processes. Resume intact local shards with `python3 suite.py --full --resume`. Use a clean full run for independent verification. Build creates dist/Faultline-Preview.zip with index.html at its root.
- Optional `bash tests/reproduce.sh --browser` adds the environment-specific Linux fixture in tests/qt.sh. It expects system PyQt5 with QtDesigner and QtTest, Slicer 5.12.4's Qt WebEngine 5.15.2 and its designer widget. No Qt binaries are bundled. Runs at 1310×1024 and 390×844 on software Chromium 83 plus an uninstrumented smoke test. Mobile results are viewport checks. Browser tests include all 90 live model settings, keyboard message inspection and checking the saved Blob. Read NOTICE.txt for rights.

## Architecture and measured results

```mermaid
flowchart TD
  A[Seed and external actions] --> S[Virtual queue]
  S --> F[Test-only fault adapter]
  F --> R[Raft transition]
  P[Loopback proxy] --> N[Three disk-backed processes]
  N --> R
  R --> S
  R --> N
  S --> H[Client histories]
  P --> H
  H --> C[Independent checker]
  C --> U[Recorded evidence viewer]
  M[Live one-entry simulation] --> U
```

See [frozen contract](SEMANTICS.md) and [test design and sources](AUDIT.md). Timers are inputs to a pure transition. Term, vote and log are durable. The process harness persists before exposing output and synchronizes files and directories. The simulation stores the same durable fields in memory. A timeout remains pending. Virtual history stamps are tick × 10000 plus event order. Healing at tick 92 provides a reliable suffix, including automatic recovery. The final probe at tick 164 targets the highest-term active leader. Campaigns assume 3 nodes and finite logs, with no membership changes, transactions or snapshot installation.

| Variant | Seeds | Legal | Violations | Timeouts / unknown | Pending attempts |
|---|---|---:|---:|---:|---:|
| Fixed | 920000–929999 | 10000 | 0 | 0 / 0 | 26859 |
| Reply before majority | 920000–920099 | 62 | 38 | 0 / 0 | 221 |
| Isolated local read | 920100–920199 | 89 | 11 | 0 / 0 | 204 |
| Retry CAS under a fresh ID | 920200–920299 | 73 | 27 | 0 / 0 | 269 |

Each defect shares external inputs and budgets with the corresponding fixed subset. The three subsets differ, so detection rates are not directly comparable. The fixed campaign processed 3,288,005 events. The test-only adapter in src/sim.py is absent from the native process path. Seeds 920000, 920102 and 920200 reduce to 4, 5 and 3 external actions. Each is irreducible under one deletion with its witness predicate. No global minimum claim. The checker agreed with a separate oracle on 15,310 small histories. Six tampered verdicts or traces were detected by audit_test.py. Twenty loopback trials rotated the leader in one crash pattern and reaped all children. This tests process exit with durable files. Physical power loss is outside the experiment. Successful finite testing gives no proof of safety.

## 中文

点击重放，再选 GET。N2 在时刻 31 确认写入，后来的读取却返回空值。切换修复版后，少数派无法确认写入，未决不等于失败。拖动隔离滑块越过时刻 30 查看多数派作用。空格暂停，方向键单步，R 重置。切换过期读取和重复条件更新可看另两条事故。泳道过滤到当前时刻，历史与检查结论显示整段记录。进程记录来自真实回环运行。滑块运行单日志简化模型，协议回放使用已记录的虚拟日程。

在 Linux 项目根目录运行，使用 Python 3.12.16 标准库。下列命令依次复核事故、快速验证、完整验证及构建静态包。打开 dist/faultline/index.html 即可体验。

```bash
python3 incidents.py
python3 verify.py && python3 protocol_test.py && python3 suite.py && python3 native.py
bash tests/reproduce.sh
python3 build.py
```

中断后可用 `python3 suite.py --full --resume` 复用完整分片。浏览器夹具及版本见上文，运行 `bash tests/reproduce.sh --browser`。模拟日程与三进程故障试验分别计数。修复版一万个日程未发现违规，仍有 26,859 次未决尝试。三类注错各跑一百个配对日程。缩减结果只保证在指定判据下逐项不可删除。单分区、固定三节点、有限日志，不包含真实掉电和形式证明。原始记录与缩减证据见 experiments，授权范围见 NOTICE.txt。
