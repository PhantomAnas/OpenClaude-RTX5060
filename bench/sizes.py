import sys, re, gguf, collections
tot = collections.Counter(); types = collections.defaultdict(set)
for path in sys.argv[1:]:
    r = gguf.GGUFReader(path)
    for t in r.tensors:
        n = t.name
        if "_exps" in n: g = "routed experts (ffn_*_exps)"
        elif "_shexp" in n: g = "shared expert"
        elif n.startswith("ple") or ".ple" in n or "ngram" in n: g = "PLE/ngram embeddings: " + re.sub(r"\d+", "#", n)
        elif "token_embd" in n: g = "token_embd"
        elif n.startswith("output"): g = "output head"
        elif any(x in n for x in ("attn","ssm","indexer")): g = "attention/ssm"
        else: g = "other: " + re.sub(r"\d+", "#", n)
        tot[g] += int(t.n_bytes); types[g].add(t.tensor_type.name)
s = sum(tot.values())
for g, b in tot.most_common(): print(f"{b/2**30:7.2f} GiB  {g}  {sorted(types[g])}")
print(f"{s/2**30:7.2f} GiB total")
