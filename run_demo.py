"""One-command offline end-to-end demo. All QNM values are synthetic."""
from pathlib import Path
import argparse,json
from dnc.dataset import generate_synthetic_dataset
from dnc.classifier import train_dnc
from dqs.train import train as train_dqs
from dqs.evaluate import evaluate
from integration.pipeline import run_pipeline

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--retrain-dqs",action="store_true",
        help="Run a short 25x35 DQS demo training cycle instead of using the included checkpoint")
    args=parser.parse_args()
    Path("datasets").mkdir(exist_ok=True)
    df=generate_synthetic_dataset("datasets/synthetic_dnc_flows.csv",rows_per_class=80,seed=42)
    scores,_=train_dnc(df)
    print("DNC metrics (synthetic dataset):\n",scores.to_string(index=False))
    model=Path("models/dqs/dqs_agent.pt")
    if args.retrain_dqs or not model.exists():
        train_dqs(episodes=25,steps=35)
    else:
        print(f"Using included DQS checkpoint: {model}")
    comparison=evaluate(episodes=4,steps=35)
    flows=df.head(20).to_dict(orient="records")
    decisions=run_pipeline(flows)
    summary={"mode":"offline simulation","synthetic_flows":len(df),"integrated_decisions":len(decisions),
        "dnc_top_demo_model":str(scores.iloc[0]["model"]),
        "note":"Not live network measurements and not a reproduction of the paper's reported results."}
    Path("results").mkdir(exist_ok=True)
    Path("results/demo_summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2))
if __name__=="__main__": main()
