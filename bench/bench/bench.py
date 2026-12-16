"""Benchmark llama-server configs: load time, prompt (pp) and generation (tg) speed, VRAM, RAM.
Usage: python -I bench.py <name> <prompt_tokens> <n_predict> -- <llama-server args...>
Appends one JSON line to results.jsonl next to this script."""
import json, os, subprocess, sys, time, urllib.request, glob, ctypes

HERE = os.path.dirname(os.path.abspath(__file__))
EXE = r"C:\LocalAI\llama-cuda\llama-server.exe"
PORT = 8090
URL = f"http://127.0.0.1:{PORT}"


def http(path, body=None, timeout=1800):
    req = urllib.request.Request(URL + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def vram_mib():
    out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                         capture_output=True, text=True).stdout
    return int(out.strip().splitlines()[0])


class MEMSTAT(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def ram_free_gib():
    m = MEMSTAT(); m.dwLength = ctypes.sizeof(m)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.ullAvailPhys / 2**30


def proc_mem_gib(pid):
    # WorkingSet (includes mmapped file pages touched) and PrivateBytes (real allocations)
    ps = f"$p=Get-Process -Id {pid}; '{{0}} {{1}}' -f $p.WorkingSet64,$p.PrivateMemorySize64"
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout.split()
    return int(out[0]) / 2**30, int(out[1]) / 2**30


def build_prompt():
    # Real-world mixed code/text, like what Claude Code sends (system prompt + files).
    import sysconfig
    lib = sysconfig.get_paths()["stdlib"]
    files = ["asyncio/base_events.py", "argparse.py", "json/decoder.py", "subprocess.py", "pathlib.py",
             "logging/__init__.py", "http/client.py", "typing.py", "dataclasses.py", "inspect.py"]
    import glob as _g
    files += sorted(os.path.relpath(x, lib) for x in _g.glob(os.path.join(lib, "*.py")) if os.path.getsize(x) > 30000)
    files = list(dict.fromkeys(files))
    text = ""
    for f in files:
        if len(text) > 700000: break
        with open(os.path.join(lib, f), encoding="utf-8") as fh:
            text += f"\n\n### File: {f}\n" + fh.read()
    return text


VRAM_LIMIT = 7800   # MiB of 8151: above this the driver starts spilling to shared (system) memory
RAM_MIN_GIB = float(os.environ.get("RAM_MIN_GIB", "1.5"))  # below this Windows pages hard


def watchdog(p, res, name, stop):
    import threading
    peak_v, min_r = 0, 99.0
    live = os.path.join(HERE, "live.txt")
    while not stop.is_set() and p.poll() is None:
        v, r = vram_mib(), ram_free_gib()
        peak_v, min_r = max(peak_v, v), min(min_r, r)
        res["peak_vram_mib"], res["min_ram_free_gib"] = peak_v, round(min_r, 2)
        with open(live, "w") as fh:
            fh.write(f"{name} t={time.strftime('%H:%M:%S')} vram={v} peak={peak_v} ram_free={r:.1f} min={min_r:.1f}\n")
        if v > VRAM_LIMIT or r < RAM_MIN_GIB:
            res["error"] = f"WATCHDOG KILL vram={v} ram_free={r:.1f}"
            p.kill(); return
        stop.wait(1)


def main():
    name, ptoks, npred = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    args = sys.argv[sys.argv.index("--") + 1:]
    log = os.path.join(HERE, f"{name}.log")
    free_before = ram_free_gib(); vram_before = vram_mib()
    t0 = time.time()
    p = subprocess.Popen([EXE, "--host", "127.0.0.1", "--port", str(PORT), "--log-file", log, *args],
                         stdout=subprocess.DEVNULL, stderr=open(os.path.join(HERE, f"{name}.err"), "w"))
    res = {"name": name, "args": " ".join(args), "ok": False}
    import threading
    stop = threading.Event()
    threading.Thread(target=watchdog, args=(p, res, name, stop), daemon=True).start()
    try:
        while True:
            if p.poll() is not None:
                res["error"] = f"exited {p.returncode}"; return
            try:
                if http("/health", timeout=2).get("status") == "ok": break
            except Exception:
                pass
            if time.time() - t0 > 600: res["error"] = "load timeout"; return
            time.sleep(1)
        res["load_s"] = round(time.time() - t0, 1)
        if ptoks == 0:
            ws, priv = proc_mem_gib(p.pid)
            res.update(ok=True, vram_mib=vram_mib(), vram_model_mib=vram_mib() - vram_before,
                       ws_gib=round(ws, 2), private_gib=round(priv, 2)); return
        # tokenize to exact length
        if os.environ.get("TASK") == "write":
            # novel generation: nothing to copy from the prompt
            prompt = ("<|im_start|>user\nWrite a complete, well-commented Python module implementing an LRU cache "
                      "with TTL expiry, thread safety, hit/miss statistics, and a decorator. Include unit tests."
                      "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n")
        elif os.environ.get("TASK") == "edit":
            # Claude-Code-like edit: re-emit a class with a small change (output overlaps input heavily)
            import sysconfig
            src = open(os.path.join(sysconfig.get_paths()["stdlib"], "argparse.py"), encoding="utf-8").read()
            cls = src[src.index("class HelpFormatter"):src.index("class RawDescriptionHelpFormatter")]
            prompt = ("<|im_start|>user\nHere is a Python class:\n```python\n" + cls + "```\n"
                      "Output the COMPLETE class again, unchanged, except rename every local variable named "
                      "`parts` to `pieces`. Output only the code.<|im_end|>\n<|im_start|>assistant\n"
                      "<think>\n\n</think>\n\n```python\n")
        else:
            toks = http("/tokenize", {"content": build_prompt()})["tokens"][:ptoks]
            prompt = http("/detokenize", {"tokens": toks})["content"]
            prompt += "\n\nSummarize in detail what the argparse file above does, section by section:\n"
        r = http("/completion", {"prompt": prompt, "n_predict": npred, "temperature": 0, "cache_prompt": False,
                                 "ignore_eos": os.environ.get("TASK") not in ("edit", "write")})
        t = r["timings"]
        res.update(ok=True, prompt_n=t["prompt_n"], pp_tps=round(t["prompt_per_second"], 1),
                   tg_n=t["predicted_n"], tg_tps=round(t["predicted_per_second"], 2),
                   vram_mib=vram_mib(), vram_model_mib=vram_mib() - vram_before)
        ws, priv = proc_mem_gib(p.pid)
        res.update(ws_gib=round(ws, 2), private_gib=round(priv, 2),
                   sys_free_before_gib=round(free_before, 2), sys_free_after_gib=round(ram_free_gib(), 2))
        # second short generation with a warm cache: pure tg speed
        r2 = http("/completion", {"prompt": prompt, "n_predict": npred, "temperature": 0, "cache_prompt": True,
                                  "ignore_eos": os.environ.get("TASK") not in ("edit", "write")})
        res["tg2_tps"] = round(r2["timings"]["predicted_per_second"], 2)
        res["sample"] = r["content"][:160]
    except Exception as e:
        res["error"] = repr(e)
    finally:
        stop.set(); p.kill(); p.wait()
        print(json.dumps(res))
        with open(os.path.join(HERE, "results.jsonl"), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(res) + "\n")


if __name__ == "__main__":
    main()
