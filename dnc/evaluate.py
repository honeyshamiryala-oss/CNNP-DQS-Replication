import argparse, joblib
from pathlib import Path
from dnc.dataset import load_dataset
from dnc.classifier import predict_flow
from sklearn.metrics import classification_report
from common.schema import FEATURES

def main():
    p=argparse.ArgumentParser(description="Evaluate a trained DNC model on an independent labelled CSV.")
    p.add_argument("--data",required=True,help="Independent held-out CSV with the seven features and cos_id")
    p.add_argument("--model",default="models/dnc/paa_dnn_meta.joblib")
    p.add_argument("--out",default="results/dnc/independent_evaluation_report.txt")
    a=p.parse_args()
    df=load_dataset(a.data); joblib.load(a.model)
    preds=[predict_flow(a.model,{k:r[k] for k in FEATURES})["cos_id"] for _,r in df.iterrows()]
    report=classification_report(df.cos_id,preds,labels=list(range(10)),zero_division=0)
    print(report)
    out=Path(a.out); out.parent.mkdir(parents=True,exist_ok=True); out.write_text(report,encoding="utf-8")
    print(f"Saved independent evaluation report: {out}")
if __name__=="__main__": main()
