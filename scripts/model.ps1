$ErrorActionPreference='Stop'
$repo='BAAI/bge-small-en-v1.5'
$rev='5c38ec7c405ec4b44b94cc5a9bb96e735b38267a'
if ($rev -notmatch '^[a-f0-9]{40}$') {throw 'Invalid revision'}
$target=Join-Path $PSScriptRoot '../.local/bge'
New-Item -ItemType Directory -Force "$target/1_Pooling" | Out-Null
foreach ($file in 'config.json','modules.json','1_Pooling/config.json','sentence_bert_config.json','special_tokens_map.json','tokenizer.json','tokenizer_config.json','vocab.txt','model.safetensors') {
  curl.exe -fsSL --retry 2 "https://huggingface.co/$repo/resolve/$rev/$file" -o "$target/$file"
  if ($LASTEXITCODE) {throw "Download failed $file"}
}
$rev | Set-Content "$target/revision.txt"
Write-Output $rev
