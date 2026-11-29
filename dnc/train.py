import argparse
from dnc.dataset import load_dataset, generate_synthetic_dataset
from dnc.classifier import train_dnc
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--data",default="datasets/synthetic_dnc_flows.csv")
    p.add_argument("--generate-synthetic",action="store_true")
    args=p.parse_args()
    df=generate_synthetic_dataset(args.data) if args.generate_synthetic else load_dataset(args.data)
    scores,_=train_dnc(df)
    print(scores.to_string(index=False))
if __name__=="__main__": main()
