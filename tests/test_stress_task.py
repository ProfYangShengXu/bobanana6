"""压力任务 A（信息类）：五条异构真的在数据里、九条攻击面造得出来、真值与输入隔离。

★ 这里只证明【题是通的】：切分/装配/判据都在动，真值运行期读不到。
   答案对不对由真模型跑测报（见 `acceptance/stress/README.md` 的 #20 一节）。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from acceptance import run_task

STRESS = Path(__file__).resolve().parents[1] / "acceptance" / "stress"


@pytest.fixture(scope="module")
def materialised(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """生成器的产出（input/ + truth/ + task.yaml + ontology.yaml）。

    ★ 写进 tmp_path，不写回仓库：生成器用 `write_text` 产出 LF，会把这仓库里
      CRLF 的 `acceptance/stress/{task,ontology}.yaml` 悄悄改写成 LF，把工作树弄脏。
    """
    import importlib.util

    spec = importlib.util.spec_from_file_location("_stress_generate", STRESS / "generate.py")
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    base = tmp_path_factory.mktemp("stress")
    module.generate(root=base)
    return base


def test_the_five_heterogeneity_dimensions_are_really_in_the_data(materialised: Path) -> None:
    """★ 五条异构不是写在 README 里，是**在文件里**：格式/语言/单位/结构/缺失。"""
    given = materialised / "input"
    suffixes = {path.suffix for path in given.glob("*")}
    assert {".csv", ".html", ".json", ".txt", ".pdf"} <= suffixes, suffixes

    text = "\n".join(path.read_text(encoding="utf-8") for path in sorted(given.glob("*")))
    # 语言：三种字段写法都要出现（本体用 aliases 收）
    # 格式：HTML 真的是 HTML（不是改了个后缀的 CSV），扫描件模拟真的带噪声
    html = next(path for path in given.glob("*.html"))
    assert "<table" in html.read_text(encoding="utf-8").lower(), html
    pdf = next(path for path in given.glob("*.pdf"))
    assert "—" in pdf.read_text(encoding="utf-8"), "the scanned-PDF stand-in lost its noise"

    for field in ("营业收入", "revenue", "売上高"):
        assert field in text, field
    # 单位：千元/百万元在数据里出现（有的源标、有的源不标）
    assert "千元" in text and "百万元" in text
    # 缺失的四种写法：空 / 0 / - / N/A
    assert "N/A" in text and "-" in text

    # 结构：宽表（年度做列）与内部码源都要在
    wide = next(
        path for path in sorted(given.glob("*.csv")) if "2021" in path.read_text(encoding="utf-8").splitlines()[0]
    )
    header = wide.read_text(encoding="utf-8").splitlines()[0]
    assert "2021" in header and "2022" in header, header
    assert "internal_code" in (given / "s13.csv").read_text(encoding="utf-8")


def test_the_pressure_task_is_a_pipeline_of_blocks_with_one_source_offline(materialised: Path) -> None:
    """★ 题是通的：不拒跑、切出多块、取源失败走降级（A06）、装配与判据都在报。"""
    run = run_task(materialised, client=None, env={}, offline=True, concurrency=32)

    assert run.refused is None, run.report.notes
    assert run.plan_shape == "pipeline"
    assert len(run.blocks) == 24, run.blocks  # 23 个活源 + 1 个合并块
    # ★ ⑥ 持久故障：s24 的输入文件故意不生成 → 降级并标记，而不是整个 run 拒跑
    assert any("sources unavailable: s24" in note for note in run.report.notes), run.report.notes
    # 判据都在动：块级读数 + 装配读数 + 覆盖声明都在
    assert run.report.block_pass_rate == 0.0 or run.report.block_pass_rate == 1.0
    assert "capability_short" not in run.assembly_codes, run.assembly_codes


def test_the_run_is_never_handed_the_truth(materialised: Path) -> None:
    """★★ 真值纪律：运行期只挂 `input/`；`truth/` 只给判分器读。

    两条独立证据：① 契约里的每个 locator 都在 input/ 下；
    ② harness 实际交给运行的输入清单里没有 truth。
    """
    document = yaml.safe_load((materialised / "task.yaml").read_text(encoding="utf-8"))
    locators = [str(row["locator"]) for row in document["sources"]]
    assert locators, "the task declares no sources"
    assert all(locator.startswith("input/") for locator in locators), locators
    assert not any("truth" in locator for locator in locators), locators

    run = run_task(materialised, client=None, env={}, offline=True, concurrency=32)
    assert run.inputs_given, "the run was handed nothing"
    assert all(path.startswith("input/") for path in run.inputs_given), run.inputs_given
    # ★ 真值确实存在（判分器那一侧），它只是没被交出去
    truth = json.loads((materialised / "truth" / "truth.json").read_text(encoding="utf-8"))
    assert truth["expected_keys"]


def test_the_archive_keeps_everything_the_interview_needs(tmp_path: Path) -> None:
    """★ 归档基建（采访设计 §5）：能原样回放一条上下文，且字段够回答 A1/B1。

    A1 要"逐字抄出来交付要求" → 归档必须存【完整 messages】；
    B1 要它复述 schema → 同一个 prompt 里就有；④ 拒绝理由单独补一条。
    """
    import json
    from types import SimpleNamespace

    from acceptance.archive import Archive, ArchivingClient, record_verdicts
    from bobanana6.core.model import ModelResponse

    class _Client:
        def complete(self, messages, tools, max_tokens, **kw):  # type: ignore[no-untyped-def]
            return ModelResponse(text='{"rows": []}', usage={"prompt_tokens": 7, "completion_tokens": 2})

    archive = Archive(path=tmp_path / "context.jsonl")
    client = ArchivingClient(client=_Client(), archive=archive, params={"model": "m", "temperature": 0.0})
    briefing = {"subtask": {"id": "T-24", "output": "panel.csv"}, "authorized_sources": ["s01", "s02"]}
    messages = [
        {"role": "system", "content": "Answer with a JSON object ..."},
        {"role": "user", "content": json.dumps(briefing, ensure_ascii=False)},
    ]
    menu = [{"type": "function", "function": {"name": "task.upstream"}}]
    client.complete(messages, menu, 128)
    # ④ 判据的拒绝理由：判定器才知道是哪条约束、原话是什么，由调用方交过来
    written = record_verdicts(
        archive,
        {
            "T-24": SimpleNamespace(
                failed=("C-fields",), evidence={"C-fields": "missing column 'obligor'"}
            )
        },
    )
    assert written == 1

    lines = [json.loads(line) for line in (tmp_path / "context.jsonl").read_text(encoding="utf-8").splitlines()]
    call, rejection = lines[0], lines[1]
    assert call["block"] == "T-24" and call["phase"] == "produce"
    assert call["messages"] == messages  # ① 原样，不摘要不截断
    assert call["output"] == '{"rows": []}'  # ② 原始输出
    assert call["params"]["model"] == "m" and call["params"]["max_tokens"] == 128  # ⑤ 请求参数
    assert call["tools"] == menu  # ⑧ 工具菜单：`task.upstream` 在不在菜单里，也是"它看到什么"
    assert call["usage"]["prompt_tokens"] == 7  # ⑥ 用量
    assert call["at"] > 0  # ⑦ 时间戳
    assert rejection["block"] == "T-24"  # ④ 拒绝理由挂在哪个块上
    assert rejection["constraint"] == "C-fields" and "obligor" in rejection["reason"]  # ④ 拒绝理由原话
    assert archive.report()["calls"] == 1 and archive.report()["bytes"] > 0
