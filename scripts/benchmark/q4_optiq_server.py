#!/usr/bin/env python3
"""Keep OptiQ AR, MTP and vision prefill at the explicitly agreed 256."""
import importlib.metadata
import inspect
import copy
import json
import os
from contextvars import ContextVar

REQUEST_SAMPLING = ContextVar('optiq_http_sampling', default=None)
REQUEST_CACHE = ContextVar('optiq_http_prefix', default=None)


def install_server_sampling(server_module):
    """mlx-lm 0.31.3 passes a sampler callable, not temp/top-p kwargs."""
    original = server_module.ResponseGenerator._serve_single
    original_tokenize = server_module.ResponseGenerator._tokenize
    def tokenize(self, tokenizer, request, args):
        result = original_tokenize(self, tokenizer, request, args)
        context = REQUEST_CACHE.get()
        if context is not None:
            context['prompt'] = list(result[0])
        return result
    server_module.ResponseGenerator._tokenize = tokenize
    def serve(self, request):
        args = request[2].sampling
        values = {name: getattr(args, name) for name in
                  ('top_p', 'top_k', 'min_p')}
        values['temp'] = args.temperature
        token = REQUEST_SAMPLING.set(values)
        cache_token = REQUEST_CACHE.set({'generator': self})
        try:
            return original(self, request)
        finally:
            REQUEST_CACHE.reset(cache_token)
            REQUEST_SAMPLING.reset(token)
    server_module.ResponseGenerator._serve_single = serve


def install_vision_prefill(engine_class, evaluate, step=256):
    """Chunk already-merged Qwen embeddings without recomputing vision tokens."""
    original = engine_class._forward
    def forward(self, ids, cache, *, input_embeddings=None, per_layer_inputs=None):
        if input_embeddings is None:
            return original(self, ids, cache)
        if per_layer_inputs is not None or input_embeddings.shape[0] != 1:
            raise ValueError('Q4 vision chunk adapter only supports batch-one Qwen embeddings')
        n = input_embeddings.shape[1]
        print(f'[benchmark] vision language prefill_step={step} tokens={n}', flush=True)
        hidden = logits = None
        for offset in range(0, n, step):
            hidden, logits = original(self, ids[:, offset:offset + step], cache,
                input_embeddings=input_embeddings[:, offset:offset + step])
            evaluate(logits)
        return hidden, logits
    engine_class._forward = forward


def install_vision_thinking(engine_class):
    original = engine_class._vlm_prefill_inputs
    def inputs(self, prompt, images, *, messages=None, enable_thinking=True):
        if not enable_thinking:
            raise ValueError('Q4 integration requires thinking enabled')
        return original(self, prompt, images, messages=messages, enable_thinking=True)
    engine_class._vlm_prefill_inputs = inputs


def install_engine_prefill(engine_class, step=256, evaluate=None, clear_cache=None):
    original = engine_class._prefill_chunked
    def bounded(self, ids, cache):
        if evaluate is None:
            return original(self, ids, cache, step=step)
        hidden = logits = None
        for offset in range(0, len(ids), step):
            hidden, logits = original(self, ids[offset:offset + step], cache, step=step)
            # GDN's updated recurrent state need not be a dependency of logits.
            # Materialize all cache states at each chunk, as mlx-lm does,
            # instead of retaining a lazy graph across the complete prompt.
            evaluate(hidden, logits, [entry.state for entry in cache])
            clear_cache()
        return hidden, logits
    def prefill(self, prompt_ids, cache, step_override=None, **kwargs):
        supplied = kwargs.pop('step', step_override)
        if kwargs or supplied not in (None, step):
            raise ValueError('unexpected OptiQ prefill override')
        print(f'[benchmark] OptiQ engine prefill_step={step} tokens={len(prompt_ids)}', flush=True)
        context = REQUEST_CACHE.get()
        # GDN state cannot trim an assistant cache back to the user prefix.
        # Keep an actual evaluated prefix snapshot, leaving two tokens for
        # the next request's nonempty prefill (same policy as mlx-lm batching).
        if context is not None and 'prompt' in context and len(prompt_ids) > 2:
            bounded(self, prompt_ids[:-2], cache)
            generator = context['generator']
            generator.prompt_cache.insert_cache(generator.model_provider.model_key,
                context['prompt'][:-2], copy.deepcopy(cache), cache_type='user')
            print(f"[benchmark] MTP user prefix stored tokens={len(context['prompt']) - 2}", flush=True)
            return bounded(self, prompt_ids[-2:], cache)
        return bounded(self, prompt_ids, cache)
    engine_class._prefill_chunked = prefill


def install_engine_sampling(engine_module):
    """Use the request sampler for first/AR/bonus tokens in streaming paths.

    OptiQ 0.5.19 already truncates draft/verify distributions, but its shared
    simple-token helper omits top-p/top-k/min-p. Scope the adapter to each
    generator advancement, never to the caller while it consumes an event.
    """
    settings = ContextVar('optiq_request_sampler', default=None)
    original_token = engine_module._logits_to_token
    original_stream = engine_module.OptiqEngine.generate_stream
    signature = inspect.signature(original_stream)

    def sample(logits, temp):
        limits = settings.get()
        if limits is None:
            return original_token(logits, temp)
        top_p, top_k, min_p = limits
        return engine_module._sample_with_dist(
            logits, temp, top_p=top_p, top_k=top_k, min_p=min_p)[0]

    def stream(self, *args, **kwargs):
        bound = signature.bind(self, *args, **kwargs)
        bound.apply_defaults()
        http_sampling = REQUEST_SAMPLING.get()
        if http_sampling is not None:
            bound.arguments['temperature'] = http_sampling['temp']
            for name in ('top_p', 'top_k', 'min_p'):
                bound.arguments[name] = http_sampling[name]
            print(f'[benchmark] engine sampler={http_sampling}', flush=True)
        limits = tuple(bound.arguments[name] for name in ('top_p', 'top_k', 'min_p'))
        iterator = original_stream(*bound.args, **bound.kwargs)
        accepted = generated = 0
        try:
            while True:
                token = settings.set(limits)
                try:
                    event = next(iterator)
                except StopIteration:
                    return
                finally:
                    settings.reset(token)
                generated += 1
                accepted += bool(event.get('from_draft'))
                yield event
        finally:
            iterator.close()
            stats = getattr(self, '_last_stats', None)
            if stats is not None and getattr(stats, 'mode', '') == 'MTP':
                print('[benchmark] mtp_actual=' + json.dumps({
                    'generated': generated, 'accepted_emitted': accepted,
                    'drafts_attempted': stats.drafts_attempted,
                    'cycles': stats.speculation_cycles}), flush=True)

    engine_module._logits_to_token = sample
    engine_module.OptiqEngine.generate_stream = stream


def install_engine_mtp_commit(engine_class, *, allow_unsafe_exec: bool = False):
    """OptiQ 0.5.19: commit_captured_prefix already trims KV once.

    Opt-in only: exec-based AST/source rewriting of third-party engine internals
    is disabled by default unless ``allow_unsafe_exec=True`` or
    ``OPTIQ_ALLOW_UNSAFE_MTP_EXEC=1`` is explicitly set.
    """
    env_opt_in = os.environ.get('OPTIQ_ALLOW_UNSAFE_MTP_EXEC') == '1'
    if not (allow_unsafe_exec or env_opt_in):
        print(
            '[benchmark] skipping unsafe MTP commit exec patch '
            '(set OPTIQ_ALLOW_UNSAFE_MTP_EXEC=1 to opt in)',
            flush=True,
        )
        return
    import ast
    import importlib.metadata
    import textwrap
    if importlib.metadata.version('mlx-optiq') != '0.5.19':
        raise RuntimeError('Re-audit speculative commit for this OptiQ version')
    original = getattr(engine_class, '_mtp_loop_iter', None)
    if not callable(original):
        raise RuntimeError('OptiqEngine._mtp_loop_iter is missing or not callable')
    if getattr(original, '_benchmark_single_kv_trim', False):
        return
    source = textwrap.dedent(inspect.getsource(original))
    duplicate = ('                for c in cache:\n'
                 '                    if hasattr(c, "trim"):\n'
                 '                        c.trim(n_drop)\n')
    if source.count(duplicate) != 1:
        raise RuntimeError('Unreviewed MTP commit implementation; refusing patch')
    patched = source.replace(duplicate, '                # Prefix commit already trims trimmable KV caches.\n')
    tree = ast.parse(patched, filename='<benchmark-single-mtp-kv-trim>')
    func_defs = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == original.__name__]
    if len(func_defs) != 1:
        raise RuntimeError('Patched MTP commit contract validation failed')
    namespace = dict(original.__globals__)
    exec(compile(tree, '<benchmark-single-mtp-kv-trim>', 'exec'), namespace)
    from types import FunctionType
    compiled = namespace[original.__name__]
    # Keep the live module globals: the sampling adapter is installed later.
    fixed = FunctionType(compiled.__code__, original.__globals__, original.__name__,
                         compiled.__defaults__, compiled.__closure__)
    fixed.__kwdefaults__ = compiled.__kwdefaults__
    fixed._benchmark_single_kv_trim = True
    engine_class._mtp_loop_iter = fixed


def install_engine_decode_state(engine_class, evaluate, clear_cache):
    """Bound lazy recurrent-state graphs in AR and speculative commit paths."""
    def wrap(original):
        def stream(self, cache, *args, **kwargs):
            iterator = original(self, cache, *args, **kwargs)
            try:
                for event in iterator:
                    evaluate([entry.state for entry in cache])
                    clear_cache()
                    yield event
            finally:
                iterator.close()
        return stream
    for name in ('_ar_loop_iter', '_mtp_loop_iter'):
        setattr(engine_class, name, wrap(getattr(engine_class, name)))


def main():
    if importlib.metadata.version('mlx-optiq') != '0.5.19':
        raise RuntimeError('OptiQ wrapper requires reviewed 0.5.19')
    from optiq.runtime import engine
    import mlx.core as mx
    import mlx_lm.server as server_module
    if os.environ.get('LONG_KV_VECTOR_ATTENTION') == '1':
        from long_kv_vector_attention import install_text
        install_text()
    install_server_sampling(server_module)
    install_engine_prefill(engine.OptiqEngine, evaluate=mx.eval, clear_cache=mx.clear_cache)
    install_engine_mtp_commit(engine.OptiqEngine)
    install_engine_decode_state(engine.OptiqEngine, mx.eval, mx.clear_cache)
    install_vision_prefill(engine.OptiqEngine, mx.eval)
    install_vision_thinking(engine.OptiqEngine)
    install_engine_sampling(engine)
    from optiq.cli import cli
    cli()


if __name__ == '__main__':
    main()
