"""Monte Carlo sensitivity study, SIMULATED rewards only; never reads/writes app logs.
Known Bernoulli reward scenarios, not measured customer preferences.
"""
import argparse,csv,json,random,statistics,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from bandit_policy import VARIANTS,select
SCOPE={'component_a':'simulated-router','component_b':'simulated-prompt'}
SCENARIOS={'concise_best':(.8,.6,.5),'empathetic_best':(.5,.8,.6),'steps_best':(.5,.6,.8),'equal':(.65,.65,.65)}

def simulate(trials=200,horizon=100,seed=20261130):
    rows=[]
    for si,(name,probs) in enumerate(SCENARIOS.items()):
        for ep in (0,.1,.25):
            rewards=[];regrets=[];baseline=[];last_best=[];exploration=[];paired=[]
            for i in range(trials):
                # Common random numbers for fixed baseline and each epsilon choice.
                r=random.Random(seed+si*100000+i); draws=[r.random() for _ in range(horizon)]; policy_rng=random.Random(seed+si*100000+i+999999)
                records=[]; reward=base=regret=explored=0
                for t,u in enumerate(draws):
                    d=select(records,SCOPE,enabled=True,epsilon=ep,rng=policy_rng,source='simulation');v=d['selected'];j=VARIANTS.index(v);win=u<probs[j]
                    reward+=win;base+=u<probs[0];regret+=max(probs)-probs[j];explored+=d['strategy']=='explore'
                    records.append({'id':str(t),'versions':dict(SCOPE,prompt_variant=v),'outputs':{'component_b':{'mode':'gemini_agent'}},'feedback':1 if win else -1})
                final=select(records,SCOPE,enabled=False,source='simulation')['greedy'];rewards.append(reward/horizon);baseline.append(base/horizon);regrets.append(regret);last_best.append(probs[VARIANTS.index(final)]==max(probs));exploration.append(explored/horizon);paired.append((reward-base)/horizon)
            rows.append({'scenario':name,'hypothetical_concise_reward':probs[0],'hypothetical_empathetic_reward':probs[1],'hypothetical_steps_reward':probs[2],'epsilon':ep,'trials':trials,'requests_per_trial':horizon,'mean_simulated_reward':round(statistics.mean(rewards),5),'mean_fixed_concise_reward':round(statistics.mean(baseline),5),'mean_paired_reward_difference':round(statistics.mean(paired),5),'mean_expected_cumulative_regret':round(statistics.mean(regrets),5),'fraction_final_greedy_optimal':round(statistics.mean(last_best),5),'mean_exploration_fraction':round(statistics.mean(exploration),5)})
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--trials',type=int,default=200);p.add_argument('--horizon',type=int,default=100);p.add_argument('--out',type=Path,default=ROOT/'eval'/'audit'/'bandit_simulation.csv');a=p.parse_args()
    if not 1<=a.trials<=1000 or not 1<=a.horizon<=500:p.error('trials 1–1000; horizon 1–500')
    rows=simulate(a.trials,a.horizon);a.out.parent.mkdir(parents=True,exist_ok=True)
    with a.out.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    print('SIMULATION ONLY. No actual user feedback.');print(json.dumps(rows,indent=2))
if __name__=='__main__':main()
