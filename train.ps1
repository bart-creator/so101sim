# Train ACT on a recorded dataset without the panel (the panel does the same with live controls).
# Usage: powershell -ExecutionPolicy Bypass -File train.ps1 -Dataset so101_pickplace [-Steps 20000] [-Batch 16] [-Name run1]
param([string]$Dataset = "so101_pickplace", [int]$Steps = 20000, [int]$Batch = 16, [string]$Name = "act_run1")
$env:PYTHONUTF8 = 1
$root = $PSScriptRoot
lerobot-train `
  --dataset.repo_id=local/so101_sim_pickplace `
  --dataset.root="$root\datasets\$Dataset" `
  --dataset.video_backend=pyav `
  --policy.type=act --policy.device=cuda --policy.push_to_hub=false `
  --batch_size=$Batch --steps=$Steps --save_freq=2000 --log_freq=100 `
  --num_workers=0 `
  --output_dir="$root\outputs\$Name" --job_name=$Name
