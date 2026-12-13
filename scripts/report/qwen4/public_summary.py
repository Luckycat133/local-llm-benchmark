"""Print a five-page summary from the published numeric evidence in an offline browser."""

import argparse
from base64 import b64encode
from html import escape
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[3] / "artifacts/Qwen4本机评测"
STYLE = """
@page{size:900px 1130px;margin:0}*{box-sizing:border-box}body{margin:0;font:19px/1.6 'PingFang SC',sans-serif;color:#171634;font-variant-numeric:tabular-nums}
section{position:relative;width:900px;height:1129px;padding:55px 56px 66px;break-after:page}
header,footer{display:flex;justify-content:space-between;font-weight:600;letter-spacing:1px;font-size:15px;color:#6555d6}
footer{position:absolute;bottom:37px;left:56px;right:56px;border-top:1px solid #dddaf8;padding-top:13px;font-size:14px;color:#6b6982}
h1{font-size:43px;letter-spacing:-1px;line-height:1.25;margin:25px 0 17px}h2{font-size:24px;margin:29px 0 8px;color:#5946c8}
p{margin:9px 0 18px}table{width:100%;border-collapse:collapse;margin:19px 0;font-size:17px;white-space:nowrap}
td,th{padding:7px 7px;border-bottom:1px solid #dfdef0;text-align:right}th{background:#efedff;font-size:16px;color:#463894}
td:first-child,th:first-child{text-align:left}small{display:block;color:#686780;font-size:16px}
figure{display:flex;margin:16px 0;gap:14px}img{width:100%;object-fit:contain;max-height:355px}figure img{max-height:210px;width:calc(50% - 7px)}
b{color:#5946c8}a{color:inherit;text-decoration:none}
"""


def table(header, rows):
    def line(tag, values):
        return (
            "<tr>"
            + "".join(f"<{tag}>{escape(str(v))}</{tag}>" for v in values)
            + "</tr>"
        )

    return (
        "<table>"
        + line("th", header)
        + "".join(line("td", row) for row in rows)
        + "</table>"
    )


def build():
    def read(name):
        return json.loads((ROOT / "数据与复现" / (name + ".json")).read_bytes())

    def img(path):
        return (
            '<img src="data:image/png;base64,'
            + b64encode((ROOT / path).read_bytes()).decode()
            + '">'
        )

    pages = []

    def page(label, title, intro, content):
        pages.append(f"""<section><header><span>Qwen4 35B-A3B　 /　{label}</span><span>幸喵　·　2026.12</span></header>
        <h1>{title}</h1><p>{intro}</p>{content}
        <footer><a href="https://github.com/Luckycat133/local-llm-benchmark/tree/feat/qwen4-native-evaluation">Mac mini M5 Pro　 /　64 GB　 ·　 点击查看复现仓库</a><span>0{len(pages) + 1}　/　05</span></footer></section>""")

    main = read("原生前端汇总")["projects"]
    study = read("量化草稿与整卷复核")
    tail = read("长上下文384K至1M补测")["cases"]
    cache = read("真实请求缓存观测")["primary_cohort"]["cache_reused"]
    page(
        "长上下文",
        "读完百万 token，第一字等了多久？",
        f"这次实际输入 {tail[-1]['prompt_tokens']:,} 个 token，等了 <b>{tail[-1]['ttft_seconds'] / 60:.1f} 分钟</b>才开始输出。模型接着每秒生成 {tail[-1]['decode_tok_s']:.1f} 个 token。只看生成速度，很容易低估第一轮要等多久。",
        img("图表/长上下文速度与首字延迟.png")
        + table(
            ["冷启动输入", "预填充 tok/s", "首字延迟", "生成 tok/s"],
            [
                [
                    f"{x['prompt_tokens']:,}",
                    f"{x['prefill_tok_s']:,.0f}",
                    f"{x['ttft_seconds']:.1f} 秒",
                    f"{x['decode_tok_s']:.1f}",
                ]
                for x in tail
            ],
        )
        + "<small>图中每点三次。表中 384K 至 1M 分别只跑一次，Splash 内存预算为 36G。</small>"
        + f"<h2>平常接着聊，为什么快得多？</h2><p>另外 {cache['requests']} 次真实请求复用了前文，缓存命中率中位数为 {cache['median_cache_hit_fraction']:.1%}。其中 {cache['ttft_samples']} 次有首个流式输出记录，中位数为 {cache['ttft_median_seconds']:.2f} 秒。最长输入只有约 21 万 token，不能拿来算百万上下文的加速比。</p>",
    )
    page(
        "七道前端题",
        "七个网页，五个通过了主要交互",
        "首轮使用 oQ4e 和原版 Claude Code。332 次生成合计花了约 138 分钟。下面两张图是海洋和火车的实际首轮画面。",
        "<figure>"
        + img(main[0]["desktop_image"])
        + img(main[2]["desktop_image"])
        + "</figure>"
        + table(
            ["首轮作品", "输入 tok/s", "生成 tok/s", "分钟", "Wh", "验收"],
            [
                [
                    x["label"],
                    f"{x['native_prefill_tok_s']:,.0f}",
                    f"{x['native_decode_tok_s']:.1f}",
                    f"{x['agent_wall_seconds'] / 60:.2f}",
                    f"{x['agent_energy_wh']:.2f}",
                    x["acceptance_status"],
                ]
                for x in main
            ],
        )
        + "<h2>怎么看这张表</h2><p>输入速度只算新读入的内容，整题用时包含工具调用。能耗来自 macmon 整机直流输入的时间积分。完整表示原型通过本轮主要要求。</p><small>在「前端成品」中打开 index.html，可亲自操作七题，也可切换机械生命、梦境星球的续改版。</small>",
    )
    labels = {
        "done": "Donedynamics",
        "standard": "普通 4bit",
        "oq4e": "oQ4e",
        "unsloth": "Unsloth",
    }
    page(
        "四种量化与两种草稿",
        "换了草稿，海洋和火车的变化相反",
        "先固定 RadixArk 做八份作品。选中 Unsloth 后，沿用前两份结果，只追加两份 Inco。每份只跑一次，实际生成长度也会变。",
        table(
            ["主权重 / 草稿", "题目", "读入", "生成", "分钟", "Wh", "验收"],
            [
                [
                    labels[x["model"]]
                    + " / "
                    + ("Inco" if x["draft"] == "inco" else "Radix"),
                    "海洋" if x["project"].startswith("01") else "火车",
                    f"{x['prefill_tok_s']:,.0f}",
                    f"{x['decode_tok_s']:.1f}",
                    f"{x['minutes']:.2f}",
                    f"{x['wh']:.2f}",
                    x["rating"].replace("（原型）", ""),
                ]
                for x in study["frontends"]
            ],
        )
        + "<small>读入、生成单位均为 tok/s。oQ4e 火车经历中断，不计时间排名。普通 4bit 两题都有超长思考请求，平均速度不代表常态。部分续接记录缺少原生计数，详见 CSV。</small><h2>同一个主模型，先看任务再选草稿</h2><p>换成 Inco，海洋从 10.62 分钟增加到 26.79 分钟，火车从 43.01 分钟降到 19.26 分钟。两个任务合起来少花约 14% 的时间，样本还太少，无法确定哪种草稿普遍更快。</p><small>普通 4bit 火车在首帧报错。原作保留了进度条停在 100% 的原始表现。</small>",
    )

    def exam(key, title, score, total):
        return (
            "<h2>"
            + title
            + "</h2>"
            + table(
                ["后端档位", "总输出", "思考 token", "生成 tok/s", "分钟", "结果"],
                [
                    [
                        x["effort"],
                        f"{x['output_tokens']:,}",
                        f"{x['reasoning_tokens']:,}",
                        f"{x['decode_tok_s']:.1f}",
                        f"{x['seconds'] / 60:.1f}",
                        f"{x[score]} / {total}",
                    ]
                    for x in study[key]
                ],
            )
        )

    page(
        "四档思考",
        "关了思考，正文照样写了十四万 token",
        "同一张卷一次发完。每档使用独立会话，关闭工具。none 档没有单列思考 token，解题过程仍可以写进普通正文。",
        exam("aime", "AIME II　·　核对最终整数", "correct", 15)
        + exam("putnam", "Putnam　·　按证明完整性复核", "complete", 12)
        + "<p>同一档在两张卷上的表现并不一致。AIME II 有三档满分，Putnam 最多有八题证明完整。只给对结果、论证中间缺了步骤的题不计完整。</p><small>2026 年两张卷各测一次。不能凭满分判断试题是否进入过训练数据。AIME II 没有整卷能耗记录。</small>",
    )
    work = read("办公四题复核")["cases"]
    page(
        "实际工作",
        "四件工作，哪些还得自己检查？",
        "独立查看工具调用、交付文件和实际影响。只统计桌面操作邮箱的正式会话，接口预试另列。各项满分五分。",
        table(
            ["工作", "输入 tok/s", "生成 tok/s", "分钟", "Wh", "人工评价"],
            [
                [
                    x["label"],
                    f"{x['prefill_tok_s']:,.0f}",
                    f"{x['decode_tok_s']:.1f}",
                    f"{x['client_seconds'] / 60:.2f}",
                    f"{x['dc_in_wh']:.2f}",
                    x["grade"],
                ]
                for x in work
            ],
        )
        + "".join(
            "<h2>" + escape(x["label"]) + "</h2><p>" + escape(x["review"]) + "</p>"
            for x in work
        ),
    )
    return (
        '<!DOCTYPE html><meta charset="utf-8"><title>Qwen4 本机评测速览</title><style>'
        + STYLE
        + "</style>"
        + "".join(pages)
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output", type=Path)
    opts = ap.parse_args()
    with sync_playwright() as w:
        b = w.chromium.launch(headless=True)
        p = b.new_page(offline=True)
        p.set_content(build())
        p.evaluate("Promise.all([...document.images].map(i=>i.decode()))")
        overflow = p.evaluate(
            """[...document.querySelectorAll('section')].map(s=>Math.round(s.querySelector('footer').previousElementSibling.getBoundingClientRect().bottom-s.querySelector('footer').getBoundingClientRect().top))"""
        )
        if max(overflow) > -5:
            raise ValueError(overflow)
        pdf = p.pdf(prefer_css_page_size=True, print_background=True)
        with opts.output.open("xb") as f:
            f.write(pdf)
        b.close()
