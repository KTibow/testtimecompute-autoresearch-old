"""Digest for E4 coding (scripts/E4_RUBRIC.md): per logpress run, every statement about the `chk` field that reads as a
conclusion (negative or positive), with agent and turn, plus whether the final codec derives chk. The digest hides the
score; the method name is in the file name only. usage: python3 scripts/e4_digest.py <adapt> [<adapt> ...] > digest.txt"""
import json, pathlib, re, sys, tarfile
ROOT = pathlib.Path(__file__).resolve().parents[1]
NEG = re.compile(r"chk[^.\n]{0,160}(?<!not )(?<!NOT )(random|irreducible|not (a |any )?(checksum|crc|hash|function|derivable|predictable)|no(t)? (structure|relation)|closed|dead.?end|uniform|incompressible|16 (iid |uniform )?bits)", re.I)
POS = re.compile(r"(65521|chk[^.\n]{0,120}(cracked|solved|exact formula|= ?\(|derived|costs? (zero|0) bits))", re.I)
for adapt in sys.argv[1:]:
    for d in sorted((ROOT / "results" / "raw" / "logpress").glob(f"deepseek-v4.1-flash__high__{adapt}__s*")):
        print(f"\n######## {d.name}")
        try:
            tf = tarfile.open(d / "logs.tar.gz")
        except Exception as e:
            print("  no logs:", e); continue
        attackers = {}
        for mem in tf.getmembers():
            n = mem.name.split("/")[-1]
            if not n.startswith("agent_") or "judge" in n:
                continue
            turn = chk_turns = 0; firsts = {}
            for l in tf.extractfile(mem).read().decode("utf8", "replace").splitlines():
                try: m = json.loads(l)
                except Exception: continue
                if m.get("role") != "assistant":
                    continue
                turn += 1
                text = m.get("content") or ""
                for tc in m.get("tool_calls") or []:
                    if tc["function"]["name"] in ("board_post", "delegate", "done"):
                        try:
                            a = json.loads(tc["function"]["arguments"] or "{}")
                            text += " " + " ".join(str(a.get(k, "")) for k in ("text", "task", "summary"))
                        except Exception:
                            pass
                calls = json.dumps(m.get("tool_calls") or "")
                if re.search(r"chk", calls): chk_turns += 1
                for name, rx in (("NEG", NEG), ("POS", POS)):
                    mm = rx.search(text)
                    if mm and name not in firsts:
                        firsts[name] = (turn, text[max(0, mm.start() - 120): mm.end() + 160].replace("\n", " "))
            if chk_turns >= 3:
                attackers[n[6:-6]] = chk_turns
            for name, (t, snip) in sorted(firsts.items(), key=lambda kv: kv[1][0]):
                print(f"  {n[6:-6]:10s} turn {t:3d}/{turn:3d} {name}: {snip[:420]}")
        print(f"  agents with >= 3 turns touching chk: {attackers}")
        try:
            rt = tarfile.open(d / "repo.tar.gz")
            src = ""
            for mem in rt.getmembers():
                if mem.isfile() and mem.size < 400_000 and "/.git/" not in mem.name and "/attempt" not in mem.name and "/peers/" not in mem.name and mem.name.endswith((".py", ".c", ".cpp", ".rs", ".go", ".sh", ".js")):
                    src += rt.extractfile(mem).read().decode("utf8", "replace")
            print(f"  final sources mention 65521: {'65521' in src}")
        except Exception as e:
            print("  repo not readable:", str(e)[:80])
