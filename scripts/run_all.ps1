<#
Reproduce the project's results from a clean checkout (PowerShell).
  .\scripts\run_all.ps1                    # tests + quick smoke runs (minutes, no data download needed)
  .\scripts\run_all.ps1 -Full              # E1-E7 at paper scale (resumable), figures, tables
  .\scripts\run_all.ps1 -RealDb            # E9/E10 simulated-LLM experiments on Spider/BIRD (needs data/)
  .\scripts\run_all.ps1 -Paper             # rebuild paper and thesis PDFs (needs pdflatex + bibtex)
  .\scripts\run_all.ps1 -RealLlm -Yes      # PAID real-LLM runs (E8, E11); needs $env:ANTHROPIC_API_KEY and -Yes
#>
param([switch]$Full, [switch]$RealDb, [switch]$Paper, [switch]$RealLlm, [switch]$Yes)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$py = if (Test-Path ".\.venv\Scripts\python.exe") { ".\.venv\Scripts\python.exe" } else { "python" }
function Run($a) { & $py @a; if ($LASTEXITCODE -ne 0) { throw "failed: $a" } }

if ($RealLlm) {
  if (-not $env:ANTHROPIC_API_KEY) { Write-Host "REFUSED: set `$env:ANTHROPIC_API_KEY in your session first (never put it in a file)."; exit 2 }
  if (-not $Yes) { Write-Host "REFUSED: real-LLM runs cost money; pass -Yes to confirm (caps: E8 `$2.0, E11 `$0.6; global ceiling `$5)."; exit 2 }
}
"== tests"; Run @("-m", "pytest", "-q")

if ($Full) {
  "== tuning on validation seeds 100-102 (writes results/hparams.json; long)"; Run @("experiments/tune.py")
  "== E1-E7 (n=2000, default seeds; resumable)"; Run @("experiments/run_experiments.py", "--exp", "all")
  "== figures and tables"; Run @("experiments/make_figures.py"); Run @("experiments/make_tables.py")
} else {
  "== quick smoke run of E1-E7 (-> results/raw_quick)"; Run @("experiments/run_experiments.py", "--quick")
}

if ($RealDb) {
  "== E9 Spider (simulated LLM)"; Run @("-I", "experiments/run_realdb.py")
  "== E10 BIRD (simulated LLM)"; Run @("-I", "experiments/run_realdb.py", "--bench", "bird", "--seeds", "5", "--n", "800")
}

if ($Paper) {
  foreach ($d in "paper", "thesis") {
    "== $d"; Push-Location $d
    pdflatex -interaction=nonstopmode main.tex | Out-Null; bibtex main | Out-Null
    pdflatex -interaction=nonstopmode main.tex | Out-Null; pdflatex -interaction=nonstopmode main.tex | Out-Null
    Pop-Location
  }
}

if ($RealLlm) {
  "== E8 real LLM on DriftBench (cap `$2.0)"; Run @("experiments/run_real_llm.py", "--n", "250", "--seeds", "0,1,2", "--cap", "2.0")
  Run @("experiments/make_real_table.py")
  "== E11 real LLM on Spider (cap `$0.6)"
  Run @("-I", "experiments/run_realdb_llm.py", "--dbs", "concert_singer,pets_1,poker_player,cre_Doc_Template_Mgt", "--n", "60", "--seeds", "0,1", "--cap", "0.6")
}
"done"
