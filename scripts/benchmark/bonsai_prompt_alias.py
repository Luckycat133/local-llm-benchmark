"""Format the custom Hadamard pack with its declared Qwen vision template."""
import os


class ImageAwareText(str):
    def __new__(cls, text, image_count):
        value = super().__new__(cls, text)
        value.image_count = image_count
        return value


def preserve_image_message(content, extract):
    if isinstance(content, ImageAwareText):
        return content
    if isinstance(content, list) and all(isinstance(p, dict) and p.get('type') in
            ('text', 'input_text', 'image_url', 'input_image', 'image') for p in content):
        count = sum(p.get('type') in ('image_url', 'input_image', 'image') for p in content)
        if count:
            return ImageAwareText(extract(content), count)
    return extract(content)


def positioned_image_messages(prompt, config, prompt_utils):
    messages = []
    for item in prompt:
        if not isinstance(item, dict):
            raise ValueError('image history requires explicit message roles')
        content = item.get('content', '')
        count = getattr(content, 'image_count', 0)
        if any(key in item for key in ('tool_calls', 'tool_call_id')) or item.get('role') == 'tool':
            if count:
                raise ValueError('unsupported image-bearing tool message')
            messages.append(prompt_utils._normalize_tool_call_arguments(item))
        else:
            formatted = prompt_utils.get_message_json(config['model_type'], str(content),
                item.get('role', 'user'), num_images=count, skip_image_token=count == 0)
            for key in ('reasoning_content', 'reasoning', 'name'):
                if key in item:
                    formatted[key] = item[key]
            messages.append(formatted)
    return messages

def normalize_config(config):
    if not isinstance(config, dict):
        config = vars(config)
    if config.get('model_type') == 'prism_hadamard_qwen35':
        if config.get('base_model_type', 'qwen3_5') != 'qwen3_5':
            raise ValueError('unsupported Bonsai base prompt schema')
        config = dict(config)
        config['model_type'] = 'qwen3_5'
    return config


def install():
    from mlx_vlm import prompt_utils
    original = prompt_utils.apply_chat_template
    fix_images = os.environ.get('APC_IMAGE_EMBED_HASH_FIX') == '1'
    if fix_images:
        extract = prompt_utils.extract_text_from_content
        prompt_utils.extract_text_from_content = lambda content: preserve_image_message(content, extract)
    def apply(processor, config, *args, **kwargs):
        config = normalize_config(config)
        prompt = args[0] if args else kwargs.get('prompt')
        if fix_images and config['model_type'] in ('qwen3_5', 'qwen3_5_moe') and isinstance(prompt, list):
            count = sum(getattr(p.get('content'), 'image_count', 0) for p in prompt if isinstance(p, dict))
            if count:
                if count != kwargs.get('num_images', 0) or kwargs.get('num_audios', 0):
                    raise ValueError('image message metadata mismatch or mixed audio; refusing unsafe formatting')
                messages = positioned_image_messages(prompt, config, prompt_utils)
                if kwargs.get('return_messages', False):
                    return messages
                options = {k: v for k, v in kwargs.items() if k not in ('prompt', 'num_images', 'num_audios', 'return_messages', 'add_generation_prompt')}
                return prompt_utils.get_chat_template(processor, messages, kwargs.get('add_generation_prompt', True), **options)
        return original(processor, config, *args, **kwargs)
    prompt_utils.apply_chat_template = apply
