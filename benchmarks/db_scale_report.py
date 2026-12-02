"""Markdown table: query median ms before vs after the 0004 indexes, per table size."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def table() -> str:
    b = json.load(open(os.path.join(ROOT, "results/db_scale/before_indexes/db_scale.json")))
    a = json.load(open(os.path.join(ROOT, "results/db_scale/after_indexes/db_scale.json")))
    sizes = [s["rows"] for s in a["sizes"]]
    bq = {s["rows"]: s["queries"] for s in b["sizes"]}
    aq = {s["rows"]: s["queries"] for s in a["sizes"]}
    names = list(aq[sizes[0]].keys())
    hdr = "| query | " + " | ".join(f"{n:,} before → after (ms)" for n in sizes) + " | plan after (largest) |"
    lines = [hdr, "|---|" + "---|" * (len(sizes) + 1)]
    for q in names:
        cells = []
        for n in sizes:
            bb = bq.get(n, {}).get(q, {}).get("exec_ms_median")
            aa = aq[n][q]["exec_ms_median"]
            cells.append(f"{bb:,.2f} → **{aa:,.2f}**" if bb is not None else f"— → **{aa:,.2f}**")
        plan = " / ".join(aq[sizes[-1]][q]["plan"][:3])
        lines.append(f"| {q} | " + " | ".join(cells) + f" | {plan} |")
    sz = {s["rows"]: s["table_mb"] for s in a["sizes"]}
    lines += ["", "Table sizes (MB, incl. indexes) after: " +
              "; ".join(f"{n:,}: " + ", ".join(f"{k} {v}" for k, v in sz[n].items()) for n in sizes),
              f"", f"before: commit `{b['git_commit'][:10]}` schema {b['schema_head']}; "
              f"after: commit `{a['git_commit'][:10]}` schema {a['schema_head']}"]
    return "\n".join(lines)


if __name__ == "__main__":
    print(table())
