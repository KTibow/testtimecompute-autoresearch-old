"""Models, pinned InferHub routes and official list prices (USD per 1M tokens)."""
import os, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent

def key():
    k = os.environ.get("INFERHUB_KEY")
    if not k and (ROOT / ".env").exists():
        for line in (ROOT / ".env").read_text().splitlines():
            if line.startswith("INFERHUB_KEY="):
                k = line.split("=", 1)[1].strip()
    if not k:
        raise RuntimeError("set INFERHUB_KEY")
    return k

# routes: first is the pin; later ones are same-model fallbacks used only when the pin is saturated.
# efforts: tiers the pinned route lists in GET /v1/models (we send X-InferHub-Reasoning-Mode: strict).
MODELS = {
    "deepseek-v4.1-flash": dict(routes=["mv/deepseek-v4-1-flash-1017", "alicn/deepseek-v4.1-flash-1017"],
                                official=(0.15, 0.60), efforts=["low", "high", "max"]),
    "glm-5.3":             dict(routes=["zai/glm-5.3", "mv/zai-glm-5-3", "cb/glm-5.3"],
                                official=(1.40, 4.40), efforts=["low", "high", "max"]),
    "glm-5.3-flash":       dict(routes=["zai/glm-5.3-flash", "cb/glm-5.3-flash", "cmc/z-ai/glm-5.3-flash"],
                                official=(0.15, 0.50), efforts=["low", "high", "max"]),
    "muse-ember-1.0":      dict(routes=["mai/muse-ember-1.0"],
                                official=(0.10, 0.50), efforts=["low", "medium", "high", "xhigh", "max"]),
    "gpt-6-luna":          dict(routes=["cx/gpt-6-luna"],
                                official=(0.10, 0.50), efforts=["low", "medium", "high", "xhigh", "max"]),
    "claude-haiku-5.5":    dict(routes=["cc/claude-haiku-5-5", "ant/claude-haiku-5-5"],
                                official=(0.10, 0.50), efforts=["low", "medium", "high"]),
    "claude-sonnet-5.5":   dict(routes=["cc/claude-sonnet-5-5", "ag/claude-sonnet-5-5"],
                                official=(2.00, 10.00), efforts=["low", "medium", "high"]),
}
CACHE_READ_RATIO = 0.10  # official-price estimate: cached prefix tokens billed at 10% of input price
