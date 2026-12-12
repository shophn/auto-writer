#!/usr/bin/env bash
set -euo pipefail
case "${QWEN_SIZE:-1.7}" in
  1.7)
    revision=90862c4b9d2787eaed51d12237eafdfe7c5f6077
    model=Qwen3-1.7B
    quant=Q8_0
    digest=061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a ;;
  4)
    revision=bc640142c66e1fdd12af0bd68f40445458f3869b
    model=Qwen3-4B
    quant=Q4_K_M
    digest=7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5 ;;
  *) exit 2 ;;
esac
mkdir -p runtime
fetch() {
  local file="$1" sha="$2" url="$3"
  if ! echo "$sha  $file" | sha256sum --check --status 2>/dev/null; then
    curl --proto '=https' -fsSL --retry 2 --max-time 360 "$url" -o "$file.tmp"
    echo "$sha  $file.tmp" | sha256sum --check --status
    mv "$file.tmp" "$file"
  fi
}
fetch runtime/llama.tar.gz 368227edcc229be5f9bed16a2223d79b5e41d0ac2e19bcf5825e82291c060e55 \
  https://github.com/ggml-org/llama.cpp/releases/download/b12110/llama-b12110-bin-ubuntu-x64.tar.gz
fetch runtime/model.gguf "$digest" "https://huggingface.co/Qwen/$model-GGUF/resolve/$revision/$model-$quant.gguf"
if [[ $# == 0 ]]; then exit 0; fi
tar -xzf runtime/llama.tar.gz -C runtime
server="$(find runtime -type f -name llama-server -print -quit)"
test -n "$server"
env -u WP_LAB_USER -u WP_LAB_APP_PASSWORD LD_LIBRARY_PATH="$(dirname "$server")" \
  "$server" -m runtime/model.gguf --host 127.0.0.1 --port 8080 -ngl 0 -t 4 -c 8192 -np 1 > runtime/server.log 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for i in {1..90}; do
  kill -0 "$pid"
  if curl -fsS http://127.0.0.1:8080/health >/dev/null 2>&1; then
    "$@"
    exit 0
  fi
  sleep 2
done
exit 1
