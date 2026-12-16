import sys, gguf
for path in sys.argv[1:]:
    r = gguf.GGUFReader(path)
    print("==", path)
    for k, f in r.fields.items():
        if k.startswith("tokenizer.ggml.") and k not in ("tokenizer.ggml.model","tokenizer.ggml.pre"): continue
        if "chat_template" in k: print(k, "(len", len(bytes(f.parts[-1])), ")"); continue
        try: v = f.contents()
        except Exception: v = "?"
        if isinstance(v, list) and len(v) > 12: v = str(v[:12]) + "..."
        print(k, "=", v)
    print("tensors:", len(r.tensors))
