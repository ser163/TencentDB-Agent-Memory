#!/usr/bin/env python3
"""
apply-patches.py — 给 memory-tencentdb Gateway 源码打"本地 embedding"补丁。

用法:
    python3 apply-patches.py [--plugin /path/to/tdai-memory-openclaw-plugin] [--revert]

幂等: 已打过的补丁再次运行会跳过（检测到新代码即认为已应用）。
--revert 可回滚（用内置的原始片段替换回来）。

补丁内容（3 处）:
  1. src/config.ts                — 放行 embedding.provider="local"（原来被硬编码禁用），维度默认 768
  2. src/core/store/store-pool.ts — sqlite store 接线本地 embedding + startWarmup
  3. src/core/store/factory.ts    — 同上（createStoreBundle 路径）
"""
import sys, os, argparse

def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()

def write(p, s):
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)

# (文件, 旧片段, 新片段)
PATCHES = [
    # 1) config.ts — allow provider="local"
    (
        "src/config.ts",
        '''  } else if (embeddingProviderRaw === "local") {
    // Local embedding is not exposed to users; treat as disabled at entry level.
    // Internal LocalEmbeddingService code is preserved but not reachable from config.
    embeddingProvider = "none";
    embeddingEnabled = false;
    embeddingConfigError =
      "Local embedding provider is not available in user config. " +
      "Please configure a remote embedding provider (e.g. openai, deepseek). Embedding has been disabled.";
  } else if (embeddingProviderRaw === "qclaw") {''',
        '''  } else if (embeddingProviderRaw === "local") {
    // Local embedding via node-llama-cpp (embeddinggemma-300m GGUF, offline).
    // `model` (local GGUF path) + `modelCacheDir` drive LocalEmbeddingService.
    embeddingProvider = "local";
    embeddingEnabled = bool(embeddingGroup, "enabled") ?? true;
  } else if (embeddingProviderRaw === "qclaw") {''',
    ),
    # 1b) config.ts — dims 768 for local
    (
        "src/config.ts",
        '''  const defaultDimensions =
    embeddingProvider === "none" ? 0 :
    embeddingDimensionsRaw ?? 0;''',
        '''  const defaultDimensions =
    embeddingProvider === "none" ? 0 :
    embeddingProvider === "local" ? 768 :
    embeddingDimensionsRaw ?? 0;''',
    ),
    # 2) store-pool.ts
    (
        "src/core/store/store-pool.ts",
        '''    let embeddingService: EmbeddingService | undefined;
    const embCfg = this.memoryCfg.embedding;
    if (embCfg.enabled && embCfg.provider !== "local" && embCfg.provider !== "none" && embCfg.apiKey) {
      embeddingService = createEmbeddingService({
        provider: embCfg.provider,
        baseUrl: embCfg.baseUrl,
        apiKey: embCfg.apiKey,
        model: embCfg.model,
        dimensions: embCfg.dimensions,
        maxInputChars: embCfg.maxInputChars,
      }, this.logger as StoreLogger);
    }

    const dims = embCfg.dimensions ?? 0;''',
        '''    let embeddingService: EmbeddingService | undefined;
    const embCfg = this.memoryCfg.embedding;
    const localEmbedding = embCfg.enabled && embCfg.provider === "local";
    if (embCfg.enabled && embCfg.provider !== "none" && (localEmbedding || embCfg.apiKey)) {
      embeddingService = createEmbeddingService({
        provider: embCfg.provider,
        baseUrl: embCfg.baseUrl,
        apiKey: embCfg.apiKey,
        model: embCfg.model,
        dimensions: embCfg.dimensions,
        maxInputChars: embCfg.maxInputChars,
        ...(localEmbedding ? { modelPath: embCfg.model || undefined, modelCacheDir: embCfg.modelCacheDir } : {}),
      }, this.logger as StoreLogger);
      if (localEmbedding) embeddingService.startWarmup();
    }

    const dims = localEmbedding ? 768 : (embCfg.dimensions ?? 0);''',
    ),
    # 3) factory.ts
    (
        "src/core/store/factory.ts",
        '''      let embeddingService: EmbeddingService | undefined;
      if (config.embedding.enabled && config.embedding.provider !== "local" && config.embedding.apiKey) {
        embeddingService = createEmbeddingService({
          provider: config.embedding.provider,
          baseUrl: config.embedding.baseUrl,
          apiKey: config.embedding.apiKey,
          model: config.embedding.model,
          dimensions: config.embedding.dimensions,
          sendDimensions: config.embedding.sendDimensions,
          maxInputChars: config.embedding.maxInputChars,
        }, logger);
      }

      // dimensions from config (0 when provider="none" → vec0 deferred)
      const dims = config.embedding.dimensions;''',
        '''      let embeddingService: EmbeddingService | undefined;
      const localEmbedding = config.embedding.enabled && config.embedding.provider === "local";
      if (config.embedding.enabled && config.embedding.provider !== "none" && (localEmbedding || config.embedding.apiKey)) {
        embeddingService = createEmbeddingService({
          provider: config.embedding.provider,
          baseUrl: config.embedding.baseUrl,
          apiKey: config.embedding.apiKey,
          model: config.embedding.model,
          dimensions: config.embedding.dimensions,
          sendDimensions: config.embedding.sendDimensions,
          maxInputChars: config.embedding.maxInputChars,
          ...(localEmbedding ? { modelPath: config.embedding.model || undefined, modelCacheDir: config.embedding.modelCacheDir } : {}),
        }, logger);
        if (localEmbedding) embeddingService.startWarmup();
      }

      // dimensions from config (0 when provider="none" → vec0 deferred)
      const dims = localEmbedding ? 768 : config.embedding.dimensions;''',
    ),
]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plugin", default=os.path.expanduser("~/.memory-tencentdb/tdai-memory-openclaw-plugin"))
    ap.add_argument("--revert", action="store_true")
    args = ap.parse_args()

    root = os.path.abspath(args.plugin)
    if not os.path.isdir(root):
        sys.exit(f"plugin dir not found: {root}")

    applied, skipped, failed = 0, 0, 0
    for rel, old, new in PATCHES:
        p = os.path.join(root, rel)
        if not os.path.isfile(p):
            print(f"[skip] {rel}: file missing"); failed += 1; continue
        s = read(p)
        if args.revert:
            if new in s:
                s = s.replace(new, old, 1); write(p, s)
                print(f"[revert] {rel}"); applied += 1
            elif old in s:
                print(f"[skip] {rel}: already reverted"); skipped += 1
            else:
                print(f"[fail] {rel}: neither state found"); failed += 1
        else:
            if old in s:
                s = s.replace(old, new, 1); write(p, s)
                print(f"[apply] {rel}"); applied += 1
            elif new in s:
                print(f"[skip] {rel}: already applied"); skipped += 1
            else:
                print(f"[fail] {rel}: pattern not found (plugin version differs?)"); failed += 1

    print(f"\ndone: applied={applied} skipped={skipped} failed={failed}")
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
