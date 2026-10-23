"""Offline regression cases; original template snapshot from local /api/show.

No network or inference at test execution. Source model digest:
e4e69ea8b05ba852a8ca41b050274fa0552a5c648f1c53825c3820b94bfb3d22.
"""
import io
import os
import struct
import tempfile
import unittest
from pathlib import Path

from jinja2 import Environment, TemplateError
from scripts.benchmark.qwen_ollama_cache_template import patch_template, locate_template, patch_copy


def render(template, messages, **kwargs):
    env = Environment(keep_trailing_newline=True)
    def fail(message):
        raise TemplateError(message)
    env.globals['raise_exception'] = fail
    return env.from_string(template).render(messages=messages, **kwargs)


def string(value):
    data = value.encode('utf-8')
    return struct.pack('<Q', len(data)) + data


def gguf(template):
    entries = [
        string('general.alignment') + struct.pack('<II', 4, 32),
        string('tokenizer.test_strings') + struct.pack('<IIQ', 9, 8, 2) + string('a') + string('b'),
        string('test.array') + struct.pack('<IIQ', 9, 4, 2) + struct.pack('<II', 1, 2),
        string('tokenizer.chat_template') + struct.pack('<I', 8) + string(template),
        string('test.after') + struct.pack('<I', 8) + string('unchanged'),
    ]
    return b'GGUF' + struct.pack('<IQQ', 3, 0, len(entries)) + b''.join(entries) + b'TENSOR SENTINEL' * 10


class TemplateTests(unittest.TestCase):
    def test_length_and_guard(self):
        patched = patch_template(ORIGINAL)
        self.assertEqual(len(ORIGINAL.encode()), 8952)
        self.assertEqual(len(patched.encode()), 8952)
        self.assertIn('CROUTER_QWEN_SYSTEM_ORDER_V1', patched)
        self.assertNotIn('CROUTER_QWEN_SYSTEM_ORDER_V1', render(patched, [dict(role='user', content='Hi')]))
        with self.assertRaises(ValueError):
            patch_template(patched)
        with self.assertRaises(ValueError):
            patch_template('not a Qwen template')

    def test_system_role_and_append_prefix(self):
        first = [dict(role='system', content='Initial policy'), dict(role='user', content='Hi'),
                 dict(role='assistant', content='Hello', reasoning_content='Brief thought')]
        later = first + [dict(role='system', content='New policy'), dict(role='user', content='Continue')]
        with self.assertRaisesRegex(TemplateError, 'System message must'):
            render(ORIGINAL, later)
        patched = patch_template(ORIGINAL)
        before = render(patched, first)
        after = render(patched, later)
        self.assertTrue(after.startswith(before))
        self.assertIn('<|im_start|>system\nNew policy<|im_end|>\n', after)
        self.assertEqual(after.count('<|im_start|>system\n'), 2)

    def test_original_valid_scenarios_unchanged(self):
        base = [dict(role='system', content='规则'), dict(role='user', content='Hello')]
        tools = [dict(type='function', function=dict(name='lookup', parameters=dict(type='object')))]
        tool_roundtrip = base + [dict(role='assistant', content='', reasoning_content='Need data',
                                     tool_calls=[dict(function=dict(name='lookup', arguments=dict(x=1)))]),
                                 dict(role='tool', content='Result'), dict(role='user', content='Explain')]
        vision = [dict(role='system', content='Look'), dict(role='user', content=[
            dict(type='text', text='Describe'), dict(type='image'), dict(type='video')])]
        patched = patch_template(ORIGINAL)
        for messages in (base, tool_roundtrip, vision):
            for think in (True, False):
                for effort in ('low', 'medium', 'xhigh'):
                    for gen in (True, False):
                        for tools_value in ([], tools):
                            options = dict(enable_thinking=think, reasoning_effort=effort,
                                           add_generation_prompt=gen, tools=tools_value)
                            with self.subTest(messages=messages, options=options):
                                self.assertEqual(render(ORIGINAL, messages, **options),
                                                 render(patched, messages, **options))

    def test_system_image_rejected(self):
        patched = patch_template(ORIGINAL)
        for content in ([dict(type='image')], [dict(type='video')]):
            for messages in ([dict(role='system', content=content), dict(role='user', content='Hi')],
                             [dict(role='user', content='Hi'), dict(role='system', content=content)]):
                with self.assertRaisesRegex(TemplateError, 'System message cannot contain'):
                    render(patched, messages)

    def test_preserve_thinking_and_whitespace(self):
        messages = [dict(role='system', content='  policy\n  unchanged  '),
                    dict(role='user', content='First'),
                    dict(role='assistant', content='  Answer\n details  ', reasoning_content='thought'),
                    dict(role='user', content='Later')]
        for preserve in (True, False):
            self.assertEqual(render(ORIGINAL, messages, preserve_thinking=preserve),
                             render(patch_template(ORIGINAL), messages, preserve_thinking=preserve))

    def test_unicode_byte_padding(self):
        original = ORIGINAL.replace('No messages provided.', '没有消息。')
        self.assertEqual(len(patch_template(original).encode()), len(original.encode()))


class GGUFTests(unittest.TestCase):
    def test_inspect(self):
        data = gguf(ORIGINAL)
        location = locate_template(io.BytesIO(data))
        self.assertEqual(location.value, ORIGINAL)
        self.assertEqual(data[location.offset:location.offset + location.length], ORIGINAL.encode())
        for bad in (b'', data[:30], b'BAD!' + data[4:]):
            with self.assertRaises(ValueError):
                locate_template(io.BytesIO(bad))

    def test_patch_independent_copy_only(self):
        with tempfile.TemporaryDirectory() as folder:
            src, dst = Path(folder) / 'source.gguf', Path(folder) / 'copy.gguf'
            data = gguf(ORIGINAL)
            src.write_bytes(data)
            dst.write_bytes(data)
            location = patch_copy(src, dst)
            changed = dst.read_bytes()
            self.assertEqual(src.read_bytes(), data)
            self.assertEqual(len(changed), len(data))
            self.assertEqual(changed[:location.offset], data[:location.offset])
            end = location.offset + location.length
            self.assertEqual(changed[end:], data[end:])
            self.assertEqual(locate_template(io.BytesIO(changed)).value, patch_template(ORIGINAL))
            with self.assertRaises(ValueError):
                patch_copy(src, src)
            with self.assertRaises(ValueError):
                patch_copy(src, dst)  # already differs
            hard = Path(folder) / 'hardlink.gguf'
            os.link(src, hard)
            with self.assertRaises(ValueError):
                patch_copy(src, hard)
            symlink = Path(folder) / 'symlink.gguf'
            symlink.symlink_to(src)
            with self.assertRaises((ValueError, OSError)):
                patch_copy(src, symlink)

    def test_duplicate_and_non_string_template_rejected(self):
        entry = string('tokenizer.chat_template') + struct.pack('<I', 8) + string(ORIGINAL)
        duplicate = b'GGUF' + struct.pack('<IQQ', 3, 0, 2) + entry + entry
        wrong_type = b'GGUF' + struct.pack('<IQQ', 3, 0, 1) + string('tokenizer.chat_template') + struct.pack('<II', 4, 123)
        for data in (duplicate, wrong_type):
            with self.assertRaises(ValueError):
                locate_template(io.BytesIO(data))

    def test_managed_blob_destination_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder) / 'source.gguf'
            dst = Path(folder) / 'models' / 'blobs' / 'sha256-fixture'
            dst.parent.mkdir(parents=True)
            src.write_bytes(gguf(ORIGINAL))
            dst.write_bytes(src.read_bytes())
            with self.assertRaisesRegex(ValueError, 'Ollama model blob'):
                patch_copy(src, dst)
            self.assertEqual(src.read_bytes(), dst.read_bytes())

ORIGINAL = '{%- set image_count = namespace(value=0) %}\n{%- set video_count = namespace(value=0) %}\n{%- macro render_content(content, do_vision_count, is_system_content=false) %}\n    {%- if content is string %}\n        {{- content }}\n    {%- elif content is iterable and content is not mapping %}\n        {%- for item in content %}\n            {%- if \'image\' in item or \'image_url\' in item or item.type == \'image\' %}\n                {%- if is_system_content %}\n                    {{- raise_exception(\'System message cannot contain images.\') }}\n                {%- endif %}\n                {%- if do_vision_count %}\n                    {%- set image_count.value = image_count.value + 1 %}\n                {%- endif %}\n                {%- if add_vision_id %}\n                    {{- \'Picture \' ~ image_count.value ~ \': \' }}\n                {%- endif %}\n                {{- \'<|vision_start|><|image_pad|><|vision_end|>\' }}\n            {%- elif \'video\' in item or item.type == \'video\' %}\n                {%- if is_system_content %}\n                    {{- raise_exception(\'System message cannot contain videos.\') }}\n                {%- endif %}\n                {%- if do_vision_count %}\n                    {%- set video_count.value = video_count.value + 1 %}\n                {%- endif %}\n                {%- if add_vision_id %}\n                    {{- \'Video \' ~ video_count.value ~ \': \' }}\n                {%- endif %}\n                {{- \'<|vision_start|><|video_pad|><|vision_end|>\' }}\n            {%- elif \'text\' in item %}\n                {{- item.text }}\n            {%- else %}\n                {{- raise_exception(\'Unexpected item type in content.\') }}\n            {%- endif %}\n        {%- endfor %}\n    {%- elif content is none or content is undefined %}\n        {{- \'\' }}\n    {%- else %}\n        {{- raise_exception(\'Unexpected content type.\') }}\n    {%- endif %}\n{%- endmacro %}\n{%- if not messages %}\n    {{- raise_exception(\'No messages provided.\') }}\n{%- endif %}\n{%- set reasoning_instructions = \'\' %}\n{%- if enable_thinking is undefined or enable_thinking is true %}\n    {%- set resolved_reasoning_effort = reasoning_effort|default(\'xhigh\') %}\n    {%- if resolved_reasoning_effort not in (\'xhigh\', \'medium\', \'low\') %}\n        {{- raise_exception(\'Unexpected reasoning effort \' ~ reasoning_effort ~ \'. Supported types are xhigh (default), medium, and low.\') }}\n    {%- endif %}\n    {%- if resolved_reasoning_effort == \'xhigh\' %}\n        {%- set reasoning_instructions = \'Reasoning effort is set to xhigh. Please think carefully through the task, validate key assumptions, consider plausible alternatives, and prioritize correctness, consistency, and clarity in the final answer.\' %}\n    {%- elif resolved_reasoning_effort == \'low\' %}\n        {%- set reasoning_instructions = \'Reasoning effort is set to low. Keep your thinking brief and focused, moving directly to the conclusion without unnecessary elaboration.\' %}\n    {%- endif %}\n{%- endif %}\n{%- if tools and tools is iterable and tools is not mapping %}\n    {{- \'<|im_start|>system\\n\' }}\n    {%- if reasoning_instructions %}\n        {{- reasoning_instructions + \'\\n\\n\' }}\n    {%- endif %}\n    {{- "# Tools\\n\\nYou have access to the following functions:\\n\\n<tools>" }}\n    {%- for tool in tools %}\n        {{- "\\n" }}\n        {{- tool | tojson }}\n    {%- endfor %}\n    {{- "\\n</tools>" }}\n    {{- \'\\n\\nIf you choose to call a function ONLY reply in the following format with NO suffix:\\n\\n<tool_call>\\n<function=example_function_name>\\n<parameter=example_parameter_1>\\nvalue_1\\n</parameter>\\n<parameter=example_parameter_2>\\nThis is the value for the second parameter\\nthat can span\\nmultiple lines\\n</parameter>\\n</function>\\n</tool_call>\\n\\n<IMPORTANT>\\nReminder:\\n- Function calls MUST follow the specified format: an inner <function=...></function> block must be nested within <tool_call></tool_call> XML tags\\n- Required parameters MUST be specified\\n- You may provide optional reasoning for your function call in natural language BEFORE the function call, but NOT after\\n- If there is no function call available, answer the question like normal with your current knowledge and do not tell the user about function calls\\n</IMPORTANT>\' }}\n    {%- if messages[0].role == \'system\' %}\n        {%- set content = render_content(messages[0].content, false, true)|trim %}\n        {%- if content %}\n            {{- \'\\n\\n\' + content }}\n        {%- endif %}\n    {%- endif %}\n    {{- \'<|im_end|>\\n\' }}\n{%- else %}\n    {%- if messages[0].role == \'system\' %}\n        {%- set content = render_content(messages[0].content, false, true)|trim %}\n        {%- if content %}\n            {{- \'<|im_start|>system\\n\' + (reasoning_instructions + \'\\n\\n\' if reasoning_instructions else \'\')  + content + \'<|im_end|>\\n\' }}\n        {%- elif reasoning_instructions %}\n            {{- \'<|im_start|>system\\n\' + reasoning_instructions + \'<|im_end|>\\n\' }}\n        {%- endif %}\n    {%- elif reasoning_instructions %}\n        {{- \'<|im_start|>system\\n\' + reasoning_instructions + \'<|im_end|>\\n\' }}\n    {%- endif %}\n{%- endif %}\n{%- set ns = namespace(multi_step_tool=true, last_query_index=messages|length - 1) %}\n{%- for message in messages[::-1] %}\n    {%- set index = (messages|length - 1) - loop.index0 %}\n    {%- if ns.multi_step_tool and message.role == "user" %}\n        {%- set content = render_content(message.content, false)|trim %}\n        {%- if not(content.startswith(\'<tool_response>\') and content.endswith(\'</tool_response>\')) %}\n            {%- set ns.multi_step_tool = false %}\n            {%- set ns.last_query_index = index %}\n        {%- endif %}\n    {%- endif %}\n{%- endfor %}\n{%- if ns.multi_step_tool %}\n    {{- raise_exception(\'No user query found in messages.\') }}\n{%- endif %}\n{%- for message in messages %}\n    {%- set content = render_content(message.content, true)|trim %}\n    {%- if message.role == "system" %}\n        {%- if not loop.first %}\n            {{- raise_exception(\'System message must be at the beginning.\') }}\n        {%- endif %}\n    {%- elif message.role == "user" %}\n        {{- \'<|im_start|>\' + message.role + \'\\n\' + content + \'<|im_end|>\' + \'\\n\' }}\n    {%- elif message.role == "assistant" %}\n        {%- set reasoning_content = \'\' %}\n        {%- if message.reasoning_content is string %}\n            {%- set reasoning_content = message.reasoning_content %}\n        {%- endif %}\n        {%- set reasoning_content = reasoning_content|trim %}\n        {%- if preserve_thinking is undefined or preserve_thinking is true or loop.index0 > ns.last_query_index %}\n            {{- \'<|im_start|>\' + message.role + \'\\n<think>\\n\' + reasoning_content + \'\\n</think>\\n\\n\' + content }}\n        {%- else %}\n            {{- \'<|im_start|>\' + message.role + \'\\n\' + content }}\n        {%- endif %}\n        {%- if message.tool_calls and message.tool_calls is iterable and message.tool_calls is not mapping %}\n            {%- for tool_call in message.tool_calls %}\n                {%- if tool_call.function is defined %}\n                    {%- set tool_call = tool_call.function %}\n                {%- endif %}\n                {%- if loop.first %}\n                    {%- if content|trim %}\n                        {{- \'\\n\\n<tool_call>\\n<function=\' + tool_call.name + \'>\\n\' }}\n                    {%- else %}\n                        {{- \'<tool_call>\\n<function=\' + tool_call.name + \'>\\n\' }}\n                    {%- endif %}\n                {%- else %}\n                    {{- \'\\n<tool_call>\\n<function=\' + tool_call.name + \'>\\n\' }}\n                {%- endif %}\n                {%- if tool_call.arguments is defined and tool_call.arguments != \'\' %}\n                    {%- for args_name, args_value in tool_call.arguments|items %}\n                        {{- \'<parameter=\' + args_name + \'>\\n\' }}\n                        {%- set args_value = args_value | string if args_value is string else args_value | tojson | safe %}\n                        {{- args_value }}\n                        {{- \'\\n</parameter>\\n\' }}\n                    {%- endfor %}\n                {%- endif %}\n                {{- \'</function>\\n</tool_call>\' }}\n            {%- endfor %}\n        {%- endif %}\n        {{- \'<|im_end|>\\n\' }}\n    {%- elif message.role == "tool" %}\n        {%- if loop.previtem and loop.previtem.role != "tool" %}\n            {{- \'<|im_start|>user\' }}\n        {%- endif %}\n        {{- \'\\n<tool_response>\\n\' }}\n        {{- content }}\n        {{- \'\\n</tool_response>\' }}\n        {%- if not loop.last and loop.nextitem.role != "tool" %}\n            {{- \'<|im_end|>\\n\' }}\n        {%- elif loop.last %}\n            {{- \'<|im_end|>\\n\' }}\n        {%- endif %}\n    {%- else %}\n        {{- raise_exception(\'Unexpected message role.\') }}\n    {%- endif %}\n{%- endfor %}\n{%- if add_generation_prompt %}\n    {{- \'<|im_start|>assistant\\n\' }}\n    {%- if enable_thinking is defined and enable_thinking is false %}\n        {{- \'<think>\\n\\n</think>\\n\\n\' }}\n    {%- else %}\n        {{- \'<think>\\n\' }}\n    {%- endif %}\n{%- endif %}'


if __name__ == '__main__':
    unittest.main()
