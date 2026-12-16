"""Hourly token totals (context + generated) from the Azure LLM inference traces (2024, one week, UTC)."""
import os as _os; WORK = _os.environ.get("MWC_WORK", _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..")))
import pandas as pd
TR = WORK + "/data/traces"
for k in ["code", "conv"]:
    tot = None
    for ch in pd.read_csv(f"{TR}/AzureLLMInferenceTrace_{k}_1week.csv", chunksize=2_000_000):
        ts = pd.to_datetime(ch.TIMESTAMP, utc=True, format="ISO8601").dt.floor("h")
        s = (ch.ContextTokens + ch.GeneratedTokens).groupby(ts).sum()
        tot = s if tot is None else tot.add(s, fill_value=0)
    tot.rename_axis("ts").rename("tok").astype("int64").to_frame().to_csv(f"{TR}/AzureLLMInferenceTrace_{k}_1week_hourly_tokens.csv")
    print(k, len(tot))
