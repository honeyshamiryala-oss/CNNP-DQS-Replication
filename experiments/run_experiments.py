import argparse, json
from dqs.train import train
from dqs.evaluate import evaluate
def main():
    p=argparse.ArgumentParser(); p.add_argument("--episodes",type=int,default=250); p.add_argument("--steps",type=int,default=250)
    a=p.parse_args()
    train(a.episodes,a.steps)
    rows=evaluate(episodes=5,steps=a.steps)
    print(json.dumps(rows,indent=2))
if __name__=="__main__": main()
