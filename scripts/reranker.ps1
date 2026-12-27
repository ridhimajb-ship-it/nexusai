$ErrorActionPreference='Stop'
$repo='cross-encoder/ms-marco-MiniLM-L-6-v2'
$rev='233902d25c440f23af6f7d6e94d2946bac0bee0a'
$target=Join-Path $PSScriptRoot '../.local/reranker'
New-Item -ItemType Directory -Force $target | Out-Null
foreach ($file in 'config.json','special_tokens_map.json','tokenizer.json','tokenizer_config.json','vocab.txt','model.safetensors') {
  curl.exe -fsSL --retry 2 "https://huggingface.co/$repo/resolve/$rev/$file" -o "$target/$file"
  if ($LASTEXITCODE) {throw "Download failed $file"}
}
$rev | Set-Content "$target/revision.txt"
