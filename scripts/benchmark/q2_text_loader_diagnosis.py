#!/usr/bin/env python3
"""Same approved Q2 weights, independent MLX-LM text loader diagnostics."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import signal
import subprocess
import time
import urllib.error
import urllib.request

from q2_short_diagnosis import CASES, ROOT, score
from bonsai_speed import digest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', required=True)
    args = parser.parse_args()
    run = ROOT/'runs'/args.run_id
    run.mkdir(exist_ok=False)
    (run/'raw').mkdir()
    state = {'status':'preflight','pid':os.getpid(),'completed':[], 'scope':'Q2 short loader diagnostics, not formal speed'}
    def save(name,obj):
        p=run/name
        tmp=p.with_suffix(p.suffix+'.tmp')
        tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2))
        tmp.replace(p)
    def interrupted(signum,frame):
        raise KeyboardInterrupt(f'signal {signum}')
    signal.signal(signal.SIGTERM,interrupted)
    resource=None
    save('state.json',state)
    try:
        lines=subprocess.check_output(['ps','-axo','pid,command'],text=True).splitlines()
        for line in lines:
            if any(m in line for m in ['q2_short_diagnosis.py','q4_optiq_speed.py','bonsai_speed.py',
                                      'bonsai_agent_server.py','q4_optiq_server.py','mlx_vlm.server','ollama runner','llama-server']):
                raise RuntimeError('Another model benchmark active: '+line)
        try:
            with urllib.request.urlopen('http://127.0.0.1:11434/api/ps',timeout=3) as response:
                assert not json.load(response).get('models'), 'Ollama loaded models'
        except urllib.error.URLError as exc:
            state['ollama_preflight']=repr(exc)
        profiles=json.loads((ROOT/'configs/agent_model_profiles.json').read_text())
        profile=profiles['models']['q2']
        pack=Path(profile['model_path'])
        os.environ['MLX_MAX_OPS_PER_BUFFER']='1'
        os.environ['MLX_MAX_MB_PER_BUFFER']='1'
        os.environ.pop('THINKING_BUDGET',None)
        import mlx.core as mx
        from mlx_lm import load, stream_generate
        from mlx_lm.sample_utils import make_sampler
        from mlx_four_point_eval import ResourceSampler
        config={'revision':profile['revision'],'quantization':profile['quantization'],
                'backend':'mlx-lm 0.31.3 independent text loader, no artifact changes',
                'prefill_step_size':256,'metal_max_ops_per_buffer':1,'metal_max_mb_per_buffer':1,
                'thinking_budget':None,'mtp':False,'extra_kv_quantization':None,
                'sampler':profiles['common']['sampler'],'seed':380027,
                'output_policy':'262144 minus actual prompt; natural EOS',
                'adaptive_policy':'Skip thinking arithmetic if both short thinking tasks already fail; no repeated long-loop diagnostic',
                'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
        save('config.snapshot.json',config)
        state['status']='loading'
        save('state.json',state)
        model,tokenizer=load(str(pack))
        previous=json.loads((ROOT/'runs/q2-short-diagnosis-followup-20261002-1310-q2/environment.json').read_text())
        weights={p.name:digest(p) for p in sorted(pack.glob('model*.safetensors'))}
        assert weights==previous['weight_sha256'], 'Exact weight digest changed'
        quant=[{'name':n,'bits':m.bits,'group_size':m.group_size} for n,m in model.named_modules() if hasattr(m,'bits')]
        assert quant and all(r['bits']==2 and r['group_size']==32 for r in quant)
        save('environment.json',{'weight_sha256':weights,'quantized_modules':quant,
             'versions':{p:importlib.metadata.version(p) for p in ['mlx','mlx-lm','transformers']},
             'effective_chat_template':tokenizer.chat_template,'eos_token_ids':list(tokenizer.eos_token_ids)})
        def request(case,thinking,seed=380027,greedy=False):
            nonlocal resource
            name,question,expected=case
            case_id=f'{name}-thinking{int(thinking)}-seed{seed}'+('-greedy' if greedy else '')
            prompt=tokenizer.apply_chat_template([{'role':'user','content':question}],tokenize=False,
                    add_generation_prompt=True,enable_thinking=thinking,reasoning_effort='xhigh')
            reference=ROOT/'runs'/('q2-short-diagnosis-20261002-1302-q2' if thinking else 'q2-short-diagnosis-followup-20261002-1310-q2')/'raw'/f'{name}-thinking{int(thinking)}.prompt.txt'
            assert prompt==reference.read_text(), 'Rendered template changed'
            (run/'raw'/f'{case_id}.prompt.txt').write_text(prompt)
            state.update(status='running',current_case=case_id)
            save('state.json',state)
            mx.random.seed(seed)
            mx.clear_cache()
            resource=ResourceSampler(run/'raw'/f'{case_id}.resources.jsonl',os.getpid(),5,90,lambda:None).start()
            begin=time.monotonic()
            text=''
            final=None
            sampler=make_sampler(temp=0 if greedy else 1,top_p=.95,top_k=20,min_p=0)
            with (run/'raw'/f'{case_id}.tokens.jsonl').open('x') as handle:
                for item in stream_generate(model,tokenizer,prompt,max_tokens=262144-len(tokenizer.encode(prompt)),
                                           sampler=sampler,prefill_step_size=256):
                    text+=item.text
                    final=item
                    handle.write(json.dumps({'token':item.token,'text':item.text,'generation_tokens':item.generation_tokens,
                          'finish_reason':item.finish_reason,'elapsed_seconds':time.monotonic()-begin})+'\n')
                    handle.flush()
                    if resource.safety_event.is_set():
                        raise RuntimeError(resource.reason)
            (run/'raw'/f'{case_id}.response.txt').write_text(text)
            row={'case':case_id,'thinking':thinking,'seed':seed,'greedy_diagnostic':greedy,
                 'actual_prompt_tokens':final.prompt_tokens,'actual_output_tokens':final.generation_tokens,
                 'finish_reason':final.finish_reason,'score':score(name,text,expected),
                 'wall_seconds':time.monotonic()-begin,'resources':resource.stop()}
            resource=None
            with (run/'results.jsonl').open('a') as handle:
                handle.write(json.dumps(row,ensure_ascii=False)+'\n')
            state['completed'].append(case_id)
            save('state.json',state)
            print(case_id, row['actual_output_tokens'],row['finish_reason'],row['score'],flush=True)
            assert final.finish_reason=='stop','Non-natural terminal'
            return row['score']['pass']
        # Quick OFF diagnosis first, avoiding the already observed long thinking loop.
        for case in CASES:
            request(case,False)
        thinking_ok=[request(case,True) for case in CASES[:2]]
        if any(thinking_ok):
            request(CASES[2],True)
        else:
            save('skipped.json',{'case':'arithmetic-thinking1','reason':'Both short thinking cases reproduced failure; avoid re-running known long loop'})
        for seed in [380028,380029]:
            request(CASES[1],True,seed)
        request(CASES[1],False,greedy=True)
        request(CASES[2],False,greedy=True)
        state.update(status='complete',current_case=None)
    except BaseException as exc:
        state.update(status='interrupted' if isinstance(exc,KeyboardInterrupt) else 'needs_diagnosis',error=repr(exc))
        raise
    finally:
        if resource:
            resource.stop()
        state['worker_finished']=True
        save('state.json',state)


if __name__=='__main__':
    main()
