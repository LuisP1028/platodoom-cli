from __future__ import annotations

import copy
import json
import math
import os
import re
import struct
import threading
import uuid
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, Union

# ---------------------------------------------------------------------------
# Authoritative Empirical Chat Templates & Metadata Snapshots (FR-3.1, FR-3.3)
# ---------------------------------------------------------------------------

QWEN35_CHAT_TEMPLATE_JINJA: str = (
    "{%- set image_count = namespace(value=0) %}\n"
    "{%- set video_count = namespace(value=0) %}\n"
    "{%- macro render_content(content, do_vision_count, is_system_content=false) %}\n"
    "    {%- if content is string %}\n"
    "        {{- content }}\n"
    "    {%- elif content is iterable and content is not mapping %}\n"
    "        {%- for item in content %}\n"
    "            {%- if 'image' in item or 'image_url' in item or item.type == 'image' %}\n"
    "                {%- if is_system_content %}\n"
    "                    {{- raise_exception('System message cannot contain images.') }}\n"
    "                {%- endif %}\n"
    "                {%- if do_vision_count %}\n"
    "                    {%- set image_count.value = image_count.value + 1 %}\n"
    "                {%- endif %}\n"
    "                {%- if add_vision_id %}\n"
    "                    {{- 'Picture ' ~ image_count.value ~ ': ' }}\n"
    "                {%- endif %}\n"
    "                {{- '<|vision_start|><|image_pad|><|vision_end|>' }}\n"
    "            {%- elif 'video' in item or item.type == 'video' %}\n"
    "                {%- if is_system_content %}\n"
    "                    {{- raise_exception('System message cannot contain videos.') }}\n"
    "                {%- endif %}\n"
    "                {%- if do_vision_count %}\n"
    "                    {%- set video_count.value = video_count.value + 1 %}\n"
    "                {%- endif %}\n"
    "                {%- if add_vision_id %}\n"
    "                    {{- 'Video ' ~ video_count.value ~ ': ' }}\n"
    "                {%- endif %}\n"
    "                {{- '<|vision_start|><|video_pad|><|vision_end|>' }}\n"
    "            {%- elif 'text' in item %}\n"
    "                {{- item.text }}\n"
    "            {%- else %}\n"
    "                {{- raise_exception('Unexpected item type in content.') }}\n"
    "            {%- endif %}\n"
    "        {%- endfor %}\n"
    "    {%- elif content is none or content is undefined %}\n"
    "        {{- '' }}\n"
    "    {%- else %}\n"
    "        {{- raise_exception('Unexpected content type.') }}\n"
    "    {%- endif %}\n"
    "{%- endmacro %}\n"
    "{%- if not messages %}\n"
    "    {{- raise_exception('No messages provided.') }}\n"
    "{%- endif %}\n"
    "{%- if tools and tools is iterable and tools is not mapping %}\n"
    "    {{- '<|im_start|>system\\n' }}\n"
    "    {{- \"# Tools\\n\\nYou have access to the following functions:\\n\\n<tools>\" }}\n"
    "    {%- for tool in tools %}\n"
    "        {{- \"\\n\" }}\n"
    "        {{- tool | tojson }}\n"
    "    {%- endfor %}\n"
    "    {{- \"\\n</tools>\" }}\n"
    "    {{- '\\n\\nIf you choose to call a function ONLY reply in the following format with NO suffix:\\n\\n<tool_call>\\n<function=example_function_name>\\n<parameter=example_parameter_1>\\nvalue_1\\n</parameter>\\n<parameter=example_parameter_2>\\nThis is the value for the second parameter\\nthat can span\\nmultiple lines\\n</parameter>\\n</function>\\n</tool_call>\\n\\n<IMPORTANT>\\nReminder:\\n- Function calls MUST follow the specified format: an inner <function=...></function> block must be nested within <tool_call></tool_call> XML tags\\n- Required parameters MUST be specified\\n- You may provide optional reasoning for your function call in natural language BEFORE the function call, but NOT after\\n- If there is no function call available, answer the question like normal with your current knowledge and do not tell the user about function calls\\n</IMPORTANT>' }}\n"
    "    {%- if messages[0].role == 'system' %}\n"
    "        {%- set content = render_content(messages[0].content, false, true)|trim %}\n"
    "        {%- if content %}\n"
    "            {{- '\\n\\n' + content }}\n"
    "        {%- endif %}\n"
    "    {%- endif %}\n"
    "    {{- '<|im_end|>\\n' }}\n"
    "{%- else %}\n"
    "    {%- if messages[0].role == 'system' %}\n"
    "        {%- set content = render_content(messages[0].content, false, true)|trim %}\n"
    "        {{- '<|im_start|>system\\n' + content + '<|im_end|>\\n' }}\n"
    "    {%- endif %}\n"
    "{%- endif %}\n"
    "{%- set ns = namespace(multi_step_tool=true, last_query_index=messages|length - 1) %}\n"
    "{%- for message in messages[::-1] %}\n"
    "    {%- set index = (messages|length - 1) - loop.index0 %}\n"
    "    {%- if ns.multi_step_tool and message.role == \"user\" %}\n"
    "        {%- set content = render_content(message.content, false)|trim %}\n"
    "        {%- if not(content.startswith('<tool_response>') and content.endswith('</tool_response>')) %}\n"
    "            {%- set ns.multi_step_tool = false %}\n"
    "            {%- set ns.last_query_index = index %}\n"
    "        {%- endif %}\n"
    "    {%- endif %}\n"
    "{%- endfor %}\n"
    "{%- if ns.multi_step_tool %}\n"
    "    {{- raise_exception('No user query found in messages.') }}\n"
    "{%- endif %}\n"
    "{%- for message in messages %}\n"
    "    {%- set content = render_content(message.content, true)|trim %}\n"
    "    {%- if message.role == \"system\" %}\n"
    "        {%- if not loop.first %}\n"
    "            {{- raise_exception('System message must be at the beginning.') }}\n"
    "        {%- endif %}\n"
    "    {%- elif message.role == \"user\" %}\n"
    "        {{- '<|im_start|>' + message.role + '\\n' + content + '<|im_end|>' + '\\n' }}\n"
    "    {%- elif message.role == \"assistant\" %}\n"
    "        {%- set reasoning_content = '' %}\n"
    "        {%- if message.reasoning_content is string %}\n"
    "            {%- set reasoning_content = message.reasoning_content %}\n"
    "        {%- else %}\n"
    "            {%- if '</think>' in content %}\n"
    "                {%- set reasoning_content = content.split('</think>')[0].rstrip('\\n').split('<think>')[-1].lstrip('\\n') %}\n"
    "                {%- set content = content.split('</think>')[-1].lstrip('\\n') %}\n"
    "            {%- endif %}\n"
    "        {%- endif %}\n"
    "        {%- set reasoning_content = reasoning_content|trim %}\n"
    "        {%- if loop.index0 > ns.last_query_index %}\n"
    "            {{- '<|im_start|>' + message.role + '\\n<think>\\n' + reasoning_content + '\\n</think>\\n\\n' + content }}\n"
    "        {%- else %}\n"
    "            {{- '<|im_start|>' + message.role + '\\n' + content }}\n"
    "        {%- endif %}\n"
    "        {%- if message.tool_calls and message.tool_calls is iterable and message.tool_calls is not mapping %}\n"
    "            {%- for tool_call in message.tool_calls %}\n"
    "                {%- if tool_call.function is defined %}\n"
    "                    {%- set tool_call = tool_call.function %}\n"
    "                {%- endif %}\n"
    "                {%- if loop.first %}\n"
    "                    {%- if content|trim %}\n"
    "                        {{- '\\n\\n<tool_call>\\n<function=' + tool_call.name + '>\\n' }}\n"
    "                    {%- else %}\n"
    "                        {{- '<tool_call>\\n<function=' + tool_call.name + '>\\n' }}\n"
    "                    {%- endif %}\n"
    "                {%- else %}\n"
    "                    {{- '\\n<tool_call>\\n<function=' + tool_call.name + '>\\n' }}\n"
    "                {%- endif %}\n"
    "                {%- if tool_call.arguments is defined %}\n"
    "                    {%- for args_name, args_value in tool_call.arguments|items %}\n"
    "                        {{- '<parameter=' + args_name + '>\\n' }}\n"
    "                        {%- set args_value = args_value | tojson | safe if args_value is mapping or (args_value is sequence and args_value is not string) else args_value | string %}\n"
    "                        {{- args_value }}\n"
    "                        {{- '\\n</parameter>\\n' }}\n"
    "                    {%- endfor %}\n"
    "                {%- endif %}\n"
    "                {{- '</function>\\n</tool_call>' }}\n"
    "            {%- endfor %}\n"
    "        {%- endif %}\n"
    "        {{- '<|im_end|>\\n' }}\n"
    "    {%- elif message.role == \"tool\" %}\n"
    "        {%- if loop.previtem and loop.previtem.role != \"tool\" %}\n"
    "            {{- '<|im_start|>user' }}\n"
    "        {%- endif %}\n"
    "        {{- '\\n<tool_response>\\n' }}\n"
    "        {{- content }}\n"
    "        {{- '\\n</tool_response>' }}\n"
    "        {%- if not loop.last and loop.nextitem.role != \"tool\" %}\n"
    "            {{- '<|im_end|>\\n' }}\n"
    "        {%- elif loop.last %}\n"
    "            {{- '<|im_end|>\\n' }}\n"
    "        {%- endif %}\n"
    "    {%- else %}\n"
    "        {{- raise_exception('Unexpected message role.') }}\n"
    "    {%- endif %}\n"
    "{%- endfor %}\n"
    "{%- if add_generation_prompt %}\n"
    "    {{- '<|im_start|>assistant\\n' }}\n"
    "    {%- if enable_thinking is defined and enable_thinking is false %}\n"
    "        {{- '<think>\\n\\n</think>\\n\\n' }}\n"
    "    {%- else %}\n"
    "        {{- '<think>\\n' }}\n"
    "    {%- endif %}\n"
    "{%- endif %}\n"
)

DEEPSEEK_R1_DISTILL_CHAT_TEMPLATE_JINJA: str = (
    "{% if not add_generation_prompt is defined %}{% set add_generation_prompt = false %}{% endif %}"
    "{% set ns = namespace(is_first=false, is_tool=false, is_output_first=true, system_prompt='') %}"
    "{%- for message in messages %}{%- if message['role'] == 'system' %}{% set ns.system_prompt = message['content'] %}{%- endif %}{%- endfor %}"
    "{{bos_token}}{{ns.system_prompt}}"
    "{%- for message in messages %}"
    "{%- if message['role'] == 'user' %}{%- set ns.is_tool = false -%}{{'<｜User｜>' + message['content']}}{%- endif %}"
    "{%- if message['role'] == 'assistant' and message['content'] is none %}{%- set ns.is_tool = false -%}"
    "{%- for tool in message['tool_calls']%}"
    "{%- if not ns.is_first %}{{'<｜Assistant｜><｜tool▁calls▁begin｜><｜tool▁call▁begin｜>' + tool['type'] + '<｜tool▁sep｜>' + tool['function']['name'] + '\\n' + '```json' + '\\n' + tool['function']['arguments'] + '\\n' + '```' + '<｜tool▁call▁end｜>'}}{%- set ns.is_first = true -%}"
    "{%- else %}{{'\\n' + '<｜tool▁call▁begin｜>' + tool['type'] + '<｜tool▁sep｜>' + tool['function']['name'] + '\\n' + '```json' + '\\n' + tool['function']['arguments'] + '\\n' + '```' + '<｜tool▁call▁end｜>'}}{{'<｜tool▁calls▁end｜><｜end▁of▁sentence｜>'}}{%- endif %}"
    "{%- endfor %}{%- endif %}"
    "{%- if message['role'] == 'assistant' and message['content'] is not none %}"
    "{%- if ns.is_tool %}{{'<｜tool▁outputs▁end｜>' + message['content'] + '<｜end▁of▁sentence｜>'}}{%- set ns.is_tool = false -%}"
    "{%- else %}{% set content = message['content'] %}{% if '</think>' in content %}{% set content = content.split('</think>')[-1] %}{% endif %}{{'<｜Assistant｜>' + content + '<｜end▁of▁sentence｜>'}}{%- endif %}"
    "{%- endif %}"
    "{%- if message['role'] == 'tool' %}{%- set ns.is_tool = true -%}"
    "{%- if ns.is_output_first %}{{'<｜tool▁outputs▁begin｜><｜tool▁output▁begin｜>' + message['content'] + '<｜tool▁output▁end｜>'}}{%- set ns.is_output_first = false %}"
    "{%- else %}{{'\\n<｜tool▁output▁begin｜>' + message['content'] + '<｜tool▁output▁end｜>'}}{%- endif %}"
    "{%- endif %}"
    "{%- endfor -%}"
    "{% if ns.is_tool %}{{'<｜tool▁outputs▁end｜>'}}{% endif %}"
    "{% if add_generation_prompt and not ns.is_tool %}{{'<｜Assistant｜><think>\\n'}}{% endif %}"
)

DEEPSEEK_V2_LITE_CHAT_TEMPLATE_JINJA: str = (
    "{% if not add_generation_prompt is defined %}{% set add_generation_prompt = false %}{% endif %}"
    "{{ bos_token }}"
    "{% for message in messages %}"
    "{% if message['role'] == 'system' %}{{ message['content'] + '\\n\\n' }}"
    "{% elif message['role'] == 'user' %}{{ 'User: ' + message['content'] + '\\n\\n' }}"
    "{% elif message['role'] == 'assistant' %}{{ 'Assistant:' + message['content'] + eos_token }}"
    "{% endif %}"
    "{% endfor %}"
    "{% if add_generation_prompt %}{{ 'Assistant:' }}{% endif %}"
)

# ---------------------------------------------------------------------------
# Authoritative 8-Tier Hardware, 14-Model Priority Catalog & Stack Presets
# (Spec 857, Spec 859, Spec 862, Spec 865)
# ---------------------------------------------------------------------------

PRIMARY_MENU_MODELS: Tuple[str, ...] = (
    "qwen3.8-27b",
    "qwen-9b",
    "r1-14b",
    "qwen-27b",
    "qwen-35b-moe",
    "r1-32b",
)

PRIORITY_TEXT_MODELS: Tuple[str, ...] = (
    "qwen3.8-27b",
    "qwen-9b",
    "r1-14b",
    "qwen-27b",
    "qwen-35b-moe",
    "r1-32b",
    "qwen-30b-moe",
    "qwen-coder-30b-moe",
    "qwen-14b",
    "qwen-8b",
    "qwen-4b",
    "qwen-122b-moe",
    "r1-7b",
    "deepseek-v2-lite",
    "qwen4-35b-official",
    "qwen4-cyberfrost-35b",
    "qwen4-obliteratus-35b",
)

QWEN4_MODEL_ALIASES: Tuple[str, ...] = (
    "qwen4-35b-official",
    "qwen4-cyberfrost-35b",
    "qwen4-obliteratus-35b",
)

VISION_CAPABLE_MODEL_ALIASES: Tuple[str, ...] = (
    "qwen-9b",
    "qwen-27b",
    "qwen-27b-36",
    "qwen3.8-27b",
    "qwen-27b-38",
    "qwen-35b-moe",
    "qwen-122b-moe",
    "qwen4-35b-official",
    "qwen4-cyberfrost-35b",
    "qwen4-obliteratus-35b",
)

QWEN4_VLLM_VENV_DIR: str = "/opt/vllm-qwen4-venv"
QWEN4_VLLM_BIN: str = "/opt/vllm-qwen4-venv/bin/vllm"
QWEN4_VLLM_WHEEL_INDEX_URL: str = "https://wheels.vllm.ai/nightly"
# Verified live upstream Qwen4-capable vLLM wheel (commit 54d590dfea08569e5b366ac52fa78aea37015697, HTTP 200)
QWEN4_VLLM_WHEEL_SPEC: str = (
    "https://wheels.vllm.ai/54d590dfea08569e5b366ac52fa78aea37015697/"
    "vllm-0.35.0rc1.dev448%2Bg54d590dfe-cp38-abi3-manylinux_2_28_x86_64.whl"
)
QWEN4_RUNTIME_PACKAGES: Tuple[str, ...] = (
    "transformers>=5.25.0,<5.26.0",
    "tiktoken",
    "ninja",
    "pillow",
    "hf_transfer",
    "fastsafetensors",
)

VLLM_STANDARD_RUNTIME: Dict[str, Any] = {
    "venv_dir": "/opt/vllm-venv",
    "vllm_bin": "/opt/vllm-venv/bin/vllm",
    "vllm_spec": "vllm==0.33.0",
}

LLAMA_CPP_RUNTIME: Dict[str, Any] = {
    "install_dir": "/opt/llama-cpp",
    "server_bin": "/opt/llama-cpp/bin/llama-server",
    "min_release_tag": "b5420",
    "qwen4_pr_ref": "ggml-org/llama.cpp#33626",
}

VALID_ENGINE_PREFERENCES: Tuple[str, ...] = (
    "auto",
    "vllm",
    "llama.cpp",
)

ALL_HARDWARE_TIERS: Tuple[str, ...] = (
    "G4",
    "H100",
    "A100-80GB",
    "A100",
    "v6e-1",
    "L4",
    "T4",
    "v5e-1",
)

PRECISION_TIERS: Tuple[str, ...] = (
    "BF16",
    "FP8",
    "NVFP4",
    "Q4",
    "MXFP4_ONLINE",
    "FP8_ONLINE",
)

# Authoritative 8-tier Colab hardware capacities strictly in binary GiB (1 GiB = 1024^3 B).
# `vram_gb` and `system_ram_gb` mirror `usable_vram_gib` and `usable_host_ram_gib` for backward caller compatibility.
GPU_TIER_SPECS: Dict[str, Dict[str, Any]] = {
    "v5e-1": {
        "tier": "v5e-1",
        "display_label": "Cloud TPU v5e-1 (16GB HBM)",
        "accelerator_type": "TPU",
        "memory_type": "HBM",
        "nominal_vram_gb": 16.0,
        "usable_vram_gib": 16.0,
        "usable_host_ram_gib": 47.0,
        "vram_gb": 16.0,
        "system_ram_gb": 47.0,
        "colab_accelerator": "TPU",
        "colab_gpu_type": None,
        "colab_tpu_type": "v5e-1",
        "compute_capability": None,
        "rank": 1,
    },
    "T4": {
        "tier": "T4",
        "display_label": "T4 (16GB VRAM)",
        "accelerator_type": "GPU",
        "memory_type": "VRAM",
        "nominal_vram_gb": 16.0,
        "usable_vram_gib": 15.0,
        "usable_host_ram_gib": 25.5,
        "vram_gb": 15.0,
        "system_ram_gb": 25.5,
        "colab_accelerator": "GPU",
        "colab_gpu_type": "T4",
        "colab_tpu_type": None,
        "compute_capability": "sm_75",
        "rank": 2,
    },
    "L4": {
        "tier": "L4",
        "display_label": "L4 (24GB VRAM · High-RAM)",
        "accelerator_type": "GPU",
        "memory_type": "VRAM",
        "nominal_vram_gb": 24.0,
        "usable_vram_gib": 22.5,
        "usable_host_ram_gib": 53.0,
        "vram_gb": 22.5,
        "system_ram_gb": 53.0,
        "colab_accelerator": "GPU",
        "colab_gpu_type": "L4",
        "colab_tpu_type": None,
        "compute_capability": "sm_89",
        "rank": 3,
    },
    "v6e-1": {
        "tier": "v6e-1",
        "display_label": "Cloud TPU v6e-1 (32GB HBM)",
        "accelerator_type": "TPU",
        "memory_type": "HBM",
        "nominal_vram_gb": 32.0,
        "usable_vram_gib": 32.0,
        "usable_host_ram_gib": 64.0,
        "vram_gb": 32.0,
        "system_ram_gb": 64.0,
        "colab_accelerator": "TPU",
        "colab_gpu_type": None,
        "colab_tpu_type": "v6e-1",
        "compute_capability": None,
        "rank": 4,
    },
    "A100": {
        "tier": "A100",
        "display_label": "A100-40GB High-RAM",
        "accelerator_type": "GPU",
        "memory_type": "VRAM",
        "nominal_vram_gb": 40.0,
        "usable_vram_gib": 39.5,
        "usable_host_ram_gib": 77.8,
        "vram_gb": 39.5,
        "system_ram_gb": 77.8,
        "colab_accelerator": "GPU",
        "colab_gpu_type": "A100",
        "colab_tpu_type": None,
        "compute_capability": "sm_80",
        "rank": 5,
    },
    "A100-80GB": {
        "tier": "A100-80GB",
        "display_label": "A100-80GB High-RAM",
        "accelerator_type": "GPU",
        "memory_type": "VRAM",
        "nominal_vram_gb": 80.0,
        "usable_vram_gib": 79.25,
        "usable_host_ram_gib": 155.5,
        "vram_gb": 79.25,
        "system_ram_gb": 155.5,
        "colab_accelerator": "GPU",
        "colab_gpu_type": "A100",
        "colab_tpu_type": None,
        "compute_capability": "sm_80",
        "rank": 6,
    },
    "H100": {
        "tier": "H100",
        "display_label": "H100 (80GB HBM3 · High-RAM)",
        "accelerator_type": "GPU",
        "memory_type": "VRAM",
        "nominal_vram_gb": 80.0,
        "usable_vram_gib": 79.25,
        "usable_host_ram_gib": 155.5,
        "vram_gb": 79.25,
        "system_ram_gb": 155.5,
        "colab_accelerator": "GPU",
        "colab_gpu_type": "H100",
        "colab_tpu_type": None,
        "compute_capability": "sm_90",
        "rank": 7,
    },
    "G4": {
        "tier": "G4",
        "display_label": "G4 Blackwell (96GB VRAM · High-RAM)",
        "accelerator_type": "GPU",
        "memory_type": "VRAM",
        "nominal_vram_gb": 96.0,
        "usable_vram_gib": 95.0,
        "usable_host_ram_gib": 180.0,
        "vram_gb": 95.0,
        "system_ram_gb": 180.0,
        "colab_accelerator": "GPU",
        "colab_gpu_type": "G4",
        "colab_tpu_type": None,
        "compute_capability": "sm_120",
        "rank": 8,
    },
}

_HARDWARE_TIER_ALIASES: Dict[str, str] = {
    "v5e-1": "v5e-1",
    "v5e": "v5e-1",
    "tpu-v5e": "v5e-1",
    "tpu-v5e-1": "v5e-1",
    "v5litepod-1": "v5e-1",
    "t4": "T4",
    "t4-16gb": "T4",
    "l4": "L4",
    "l4-24gb": "L4",
    "v6e-1": "v6e-1",
    "v6e": "v6e-1",
    "trillium": "v6e-1",
    "tpu-v6e": "v6e-1",
    "tpu-v6e-1": "v6e-1",
    "a100": "A100",
    "a100-40": "A100",
    "a100_40": "A100",
    "a100-40gb": "A100",
    "a100_40gb": "A100",
    "a100-sxm4-40gb": "A100",
    "a100-80": "A100-80GB",
    "a100_80": "A100-80GB",
    "a100-80gb": "A100-80GB",
    "a100_80gb": "A100-80GB",
    "a100-sxm4-80gb": "A100-80GB",
    "h100": "H100",
    "h100-80gb": "H100",
    "h100_80gb": "H100",
    "g4": "G4",
    "g4-96gb": "G4",
    "rtx-pro-6000": "G4",
    "blackwell-96gb": "G4",
}

_PRECISION_CODE_ALIASES: Dict[str, str] = {
    "bf16": "BF16",
    "bfloat16": "BF16",
    "fp16": "BF16",
    "float16": "BF16",
    "16bit": "BF16",
    "fp8": "FP8",
    "float8": "FP8",
    "fp8_online": "FP8_ONLINE",
    "fp8_per_block": "FP8_ONLINE",
    "nvfp4": "NVFP4",
    "fp4": "NVFP4",
    "w4a4": "NVFP4",
    "modelopt": "NVFP4",
    "modelopt_fp4": "NVFP4",
    "mxfp4": "MXFP4_ONLINE",
    "mxfp4_online": "MXFP4_ONLINE",
    "q4": "Q4",
    "q4_k_m": "Q4",
    "int4": "Q4",
    "4bit": "Q4",
    "awq": "Q4",
    "awq_4bit": "Q4",
    "gptq": "Q4",
    "gptq_4bit": "Q4",
    "compressed-tensors": "Q4",
    "compressed_tensors": "Q4",
    "q8": "Q8",
    "q8_0": "Q8",
    "int8": "Q8",
    "8bit": "Q8",
}


def normalize_engine_preference(raw_engine: Optional[str]) -> str:
    """Normalizes serving engine preferences ('auto', 'vllm', 'llama.cpp', 'gguf') cleanly.

    Raises ValueError immediately on unrecognized engine identifiers (Fail-Fast per RULE[user_global]).
    """
    cleaned = str(raw_engine or "").strip().lower()
    if not cleaned or cleaned == "auto":
        return "auto"
    if cleaned == "vllm":
        return "vllm"
    if cleaned in ("llama.cpp", "llama_cpp", "llamacpp", "llama-cpp", "gguf"):
        return "llama.cpp"
    raise ValueError(
        f"Unsupported serving engine '{raw_engine}'. Valid options: {list(VALID_ENGINE_PREFERENCES)} (or 'gguf')."
    )


def normalize_hardware_tier(raw_tier: Optional[str], *, allow_auto: bool = True) -> str:
    """Normalizes any user/config hardware tier label into one of the 8 canonical Colab tiers or 'auto'.

    Raises ValueError immediately on unrecognized tier strings (Fail-Fast per RULE[user_global]).
    """
    cleaned = str(raw_tier or "").strip()
    if not cleaned or cleaned.lower() == "auto":
        if allow_auto:
            return "auto"
        raise ValueError(
            f"Hardware tier cannot be 'auto' or empty in this context. "
            f"Valid tiers: {list(ALL_HARDWARE_TIERS)}"
        )
    if cleaned in GPU_TIER_SPECS:
        return cleaned
    mapped = _HARDWARE_TIER_ALIASES.get(cleaned.lower())
    if mapped is not None:
        return mapped
    valid_list = [*ALL_HARDWARE_TIERS, *(["auto"] if allow_auto else [])]
    raise ValueError(
        f"Unsupported Colab hardware tier '{raw_tier}'. Valid tiers: {valid_list}"
    )


def normalize_precision_code(raw_precision: Optional[str]) -> str:
    """Normalizes precision labels ('BF16', 'bfloat16', 'FP8', 'NVFP4', 'MXFP4_ONLINE', 'FP8_ONLINE', 'Q4', 'awq_4bit', etc.)
    into canonical uppercase codes.
    """
    cleaned = str(raw_precision or "").strip()
    if not cleaned:
        raise ValueError(f"Precision cannot be empty. Valid precisions: {list(PRECISION_TIERS)}")
    upper = cleaned.upper()
    if upper in PRECISION_TIERS:
        return upper
    mapped = _PRECISION_CODE_ALIASES.get(cleaned.lower())
    if mapped is not None:
        return mapped
    raise ValueError(
        f"Unsupported precision '{raw_precision}'. Valid precisions: {list(PRECISION_TIERS)}"
    )


def get_hardware_tier_specs() -> Dict[str, Dict[str, Any]]:
    """Returns a deep copy of the authoritative 8-tier Colab GPU/TPU capacity matrix."""
    return {tier: copy.deepcopy(GPU_TIER_SPECS[tier]) for tier in ALL_HARDWARE_TIERS}


def reconcile_physical_gpu_tier(
    raw_tier: Optional[str],
    *,
    vram_total_gib: Optional[float] = None,
    compute_capability: Optional[Union[str, Sequence[int]]] = None,
    accelerator_name: Optional[str] = None,
) -> Tuple[str, float]:
    """Reconciles a raw or generic GPU tier label against measured physical VRAM, compute capability,
    and accelerator name.

    Never allows a generic Colab notebook label like `"A100"` to overwrite a measured ~79.25 GiB
    physical `"A100-80GB"` (or `"H100"` / `"G4"`). Returns `(canonical_tier, resolved_vram_gib)`.
    """
    norm_raw: Optional[str] = None
    if raw_tier is not None and str(raw_tier).strip():
        try:
            cand = normalize_hardware_tier(str(raw_tier).strip(), allow_auto=True)
            if cand != "auto" and cand in GPU_TIER_SPECS:
                norm_raw = cand
        except ValueError:
            norm_raw = None

    vram_val: Optional[float] = None
    if vram_total_gib is not None:
        try:
            fv = float(vram_total_gib)
            if fv > 0.0 and fv == fv:
                vram_val = fv
        except (TypeError, ValueError):
            vram_val = None

    cc = _parse_compute_capability(compute_capability)
    name_up = str(accelerator_name or "").upper()
    is_tpu = (
        norm_raw in ("v5e-1", "v6e-1")
        or "TPU" in name_up
        or "V5E" in name_up
        or "V6E" in name_up
        or "TRILLIUM" in name_up
    )

    if vram_val is not None:
        if is_tpu:
            tier = "v6e-1" if vram_val >= 24.0 else "v5e-1"
        elif (
            vram_val >= 88.0
            or (cc is not None and cc >= (12, 0))
            or (("BLACKWELL" in name_up or "RTX PRO 6000" in name_up) and vram_val >= 85.0)
        ):
            tier = "G4"
        elif vram_val >= 70.0:
            if (
                (cc is not None and cc >= (9, 0))
                or "H100" in name_up
                or (norm_raw == "H100" and (cc is None or cc >= (9, 0)) and "A100" not in name_up)
            ):
                tier = "H100"
            else:
                tier = "A100-80GB"
        elif vram_val >= 34.0:
            tier = "A100"
        elif vram_val >= 20.0:
            tier = "L4"
        else:
            tier = "T4"
        return tier, round(vram_val, 2)

    # No measured VRAM available: refine generic raw_tier using accelerator_name / compute_capability if present
    if is_tpu:
        if "V6E" in name_up or "TRILLIUM" in name_up:
            tier = "v6e-1"
        elif "V5E" in name_up:
            tier = "v5e-1"
        else:
            tier = norm_raw or "v5e-1"
    elif (cc is not None and cc >= (12, 0)) or "BLACKWELL" in name_up or "RTX PRO 6000" in name_up:
        tier = "G4"
    elif (cc is not None and cc >= (9, 0)) or "H100" in name_up:
        tier = "H100"
    elif "A100" in name_up and "80GB" in name_up:
        tier = "A100-80GB"
    elif "A100" in name_up and "40GB" in name_up:
        tier = "A100"
    elif norm_raw is not None:
        tier = norm_raw
    elif "A100" in name_up:
        tier = "A100"
    elif "L4" in name_up or (cc is not None and cc == (8, 9)):
        tier = "L4"
    else:
        tier = "T4"

    return tier, float(GPU_TIER_SPECS[tier]["usable_vram_gib"])


def format_gpu_tier_label(
    gpu_tier: Optional[str],
    *,
    vram_total_gib: Optional[float] = None,
    compute_capability: Optional[Union[str, Sequence[int]]] = None,
    accelerator_name: Optional[str] = None,
) -> str:
    """Single canonical UI display label for physical GPU/TPU tiers across banner, notice, /status, and prompt."""
    canonical_tier, _ = reconcile_physical_gpu_tier(
        gpu_tier,
        vram_total_gib=vram_total_gib,
        compute_capability=compute_capability,
        accelerator_name=accelerator_name,
    )
    spec = GPU_TIER_SPECS.get(canonical_tier)
    if isinstance(spec, Mapping) and spec.get("display_label"):
        return str(spec["display_label"])
    return canonical_tier


def _declare_precision_variants(
    *,
    base_repo: str,
    bf16_gib: float,
    q4_repo: Optional[str] = None,
    q4_method: str = "compressed-tensors",
    q4_gib: Optional[float] = None,
    q4_disk_gib: Optional[float] = None,
    fp8_repo: Optional[str] = None,
    fp8_gib: Optional[float] = None,
) -> Dict[str, Dict[str, Any]]:
    """Declares ONLY real published safetensors checkpoints in binary GiB (zero synthetic bnb/Q8/Q6/Q5 fabrication)."""
    variants: Dict[str, Dict[str, Any]] = {}
    bf16_val = round(float(bf16_gib), 2)
    variants["BF16"] = {
        "precision": "BF16",
        "hf_repo_id": base_repo,
        "quant_method": "bfloat16",
        "online_quantization": None,
        "online_quantization_config": None,
        "gpu_weights_gib": bf16_val,
        "weights_gb": bf16_val,
        "ple_host_ram_gib": 0.0,
        "vision_weights_gib": 0.0,
        "mtp_weights_gib": 0.0,
        "disk_gib": bf16_val,
        "has_mtp": False,
        "bits": 16,
    }
    if fp8_repo and fp8_gib is not None:
        fp8_val = round(float(fp8_gib), 2)
        variants["FP8"] = {
            "precision": "FP8",
            "hf_repo_id": fp8_repo,
            "quant_method": "fp8",
            "online_quantization": None,
            "online_quantization_config": None,
            "gpu_weights_gib": fp8_val,
            "weights_gb": fp8_val,
            "ple_host_ram_gib": 0.0,
            "vision_weights_gib": 0.0,
            "mtp_weights_gib": 0.0,
            "disk_gib": fp8_val,
            "has_mtp": False,
            "bits": 8,
        }
    if q4_repo and q4_gib is not None:
        q4_val = round(float(q4_gib), 2)
        q4_disk = round(float(q4_disk_gib if q4_disk_gib is not None else q4_val), 2)
        variants["Q4"] = {
            "precision": "Q4",
            "hf_repo_id": q4_repo,
            "quant_method": q4_method,
            "online_quantization": None,
            "online_quantization_config": None,
            "gpu_weights_gib": q4_val,
            "weights_gb": q4_val,
            "ple_host_ram_gib": 0.0,
            "vision_weights_gib": 0.0,
            "mtp_weights_gib": 0.0,
            "disk_gib": q4_disk,
            "has_mtp": False,
            "bits": 4,
        }
    return variants


def _compute_supported_hardware_tiers(
    variants: Dict[str, Dict[str, Any]],
    gguf_artifacts: Optional[Sequence[Mapping[str, Any]]] = None,
    *,
    cuda_only: bool = False,
) -> List[str]:
    """Coarse declarative tier list: tiers where at least one published vLLM variant or GGUF artifact fits physically."""
    supported: List[str] = []
    for tier in ALL_HARDWARE_TIERS:
        ts = GPU_TIER_SPECS[tier]
        if cuda_only and ts["accelerator_type"] != "GPU":
            continue
        vram = float(ts["usable_vram_gib"])
        ram = float(ts["usable_host_ram_gib"])
        vllm_fits = False
        for var in variants.values():
            allowed = var.get("allowed_gpus")
            if isinstance(allowed, (list, tuple)) and allowed and tier not in allowed:
                continue
            gpu_w = float(var.get("gpu_weights_gib", var.get("weights_gb", 0.0)))
            ple_ram = float(var.get("ple_host_ram_gib", 0.0) or 0.0)
            if gpu_w <= vram - 1.5 + 1e-6 and (ple_ram == 0.0 or ple_ram + 4.0 <= ram + 1e-6):
                vllm_fits = True
                break
        gguf_fits = False
        if not vllm_fits and gguf_artifacts and ts["accelerator_type"] == "GPU":
            for art in gguf_artifacts:
                est_tot = float(art.get("estimated_total_gib") or art.get("disk_gib") or 0.0)
                if est_tot > 0.0 and est_tot <= (vram + ram - 6.0) + 1e-6:
                    gguf_fits = True
                    break
        if vllm_fits or gguf_fits:
            supported.append(tier)
    return supported


_GGUF_QWEN_27B: List[Dict[str, Any]] = [
    {
        "variant": "Q4_K_M",
        "hf_repo_id": "unsloth/Qwen3.5-27B-GGUF",
        "filename": "Qwen3.5-27B-Q4_K_M.gguf",
        "pattern": "*Q4_K_M*.gguf",
        "mmproj_filename": "mmproj-F16.gguf",
        "disk_gib": 15.59,
        "estimated_total_gib": 16.45,
    },
]
_GGUF_QWEN38_27B: List[Dict[str, Any]] = [
    {
        "variant": "Q4_K_M",
        "hf_repo_id": "unsloth/Qwen3.8-27B-GGUF",
        "filename": "Qwen3.8-27B-UD-Q4_K_M.gguf",
        "pattern": "*Q4_K_M*.gguf",
        "mmproj_filename": "mmproj-F16.gguf",
        "disk_gib": 15.43,
        "estimated_total_gib": 16.29,
    },
    {
        "variant": "Q8_0",
        "hf_repo_id": "unsloth/Qwen3.8-27B-GGUF",
        "filename": "Qwen3.8-27B-Q8_0.gguf",
        "pattern": "*Q8_0*.gguf",
        "mmproj_filename": "mmproj-F16.gguf",
        "disk_gib": 27.05,
        "estimated_total_gib": 27.92,
    },
]
_GGUF_QWEN_35B_MOE: List[Dict[str, Any]] = [
    {
        "variant": "Q4_K_M",
        "hf_repo_id": "unsloth/Qwen3.5-35B-A3B-GGUF",
        "filename": "Qwen3.5-35B-A3B-Q4_K_M.gguf",
        "pattern": "*Q4_K_M*.gguf",
        "mmproj_filename": "mmproj-F16.gguf",
        "disk_gib": 20.50,
        "estimated_total_gib": 21.34,
    },
]
_GGUF_R1_32B: List[Dict[str, Any]] = [
    {
        "variant": "Q4_K_M",
        "hf_repo_id": "bartowski/DeepSeek-R1-Distill-Qwen-32B-GGUF",
        "filename": "DeepSeek-R1-Distill-Qwen-32B-Q4_K_M.gguf",
        "pattern": "*Q4_K_M*.gguf",
        "mmproj_filename": None,
        "disk_gib": 18.49,
        "estimated_total_gib": 18.49,
    },
]
_GGUF_QWEN_122B_MOE: List[Dict[str, Any]] = [
    {
        "variant": "Q4_K_M",
        "hf_repo_id": "unsloth/Qwen3.5-122B-A10B-GGUF",
        "filename": None,
        "pattern": "Q4_K_M/*Q4_K_M*.gguf",
        "mmproj_filename": "mmproj-F16.gguf",
        "disk_gib": 71.28,
        "estimated_total_gib": 72.13,
    },
    {
        "variant": "Q8_0",
        "hf_repo_id": "unsloth/Qwen3.5-122B-A10B-GGUF",
        "filename": None,
        "pattern": "Q8_0/*Q8_0*.gguf",
        "mmproj_filename": "mmproj-F16.gguf",
        "disk_gib": 120.95,
        "estimated_total_gib": 121.80,
    },
]


_VARIANTS_QWEN_9B = _declare_precision_variants(
    base_repo="Qwen/Qwen3.5-9B",
    bf16_gib=16.8,
    q4_repo="cyankiwi/Qwen3.5-9B-AWQ-4bit",
    q4_method="compressed-tensors",
    q4_gib=4.7,
)
_VARIANTS_R1_14B = _declare_precision_variants(
    base_repo="deepseek-ai/DeepSeek-R1-Distill-Qwen-14B",
    bf16_gib=27.6,
    q4_repo="casperhansen/deepseek-r1-distill-qwen-14b-awq",
    q4_method="awq",
    q4_gib=7.6,
)
_VARIANTS_QWEN_27B = _declare_precision_variants(
    base_repo="Qwen/Qwen3.5-27B",
    bf16_gib=50.3,
    fp8_repo="Qwen/Qwen3.5-27B-FP8",
    fp8_gib=25.6,
    q4_repo="cyankiwi/Qwen3.5-27B-AWQ-4bit",
    q4_method="compressed-tensors",
    q4_gib=17.5,
)
_VARIANTS_QWEN38_27B = _declare_precision_variants(
    base_repo="Qwen/Qwen3.8-27B",
    bf16_gib=50.3,
    fp8_repo="Qwen/Qwen3.8-27B-FP8",
    fp8_gib=25.6,
    q4_repo="cyankiwi/Qwen3.8-27B-AWQ-INT4",
    q4_method="compressed-tensors",
    q4_gib=17.9,
)
_VARIANTS_QWEN_35B_MOE = _declare_precision_variants(
    base_repo="Qwen/Qwen3.5-35B-A3B",
    bf16_gib=65.2,
    fp8_repo="Qwen/Qwen3.5-35B-A3B-FP8",
    fp8_gib=33.1,
    q4_repo="Qwen/Qwen3.5-35B-A3B-GPTQ-Int4",
    q4_method="gptq",
    q4_gib=17.7,
)
_VARIANTS_R1_32B = _declare_precision_variants(
    base_repo="deepseek-ai/DeepSeek-R1-Distill-Qwen-32B",
    bf16_gib=61.0,
    q4_repo="casperhansen/deepseek-r1-distill-qwen-32b-awq",
    q4_method="awq",
    q4_gib=16.8,
)
_VARIANTS_QWEN_30B_MOE = _declare_precision_variants(
    base_repo="Qwen/Qwen3-30B-A3B",
    bf16_gib=56.8,
    fp8_repo="Qwen/Qwen3-30B-A3B-FP8",
    fp8_gib=28.9,
    q4_repo="Qwen/Qwen3-30B-A3B-GPTQ-Int4",
    q4_method="gptq",
    q4_gib=15.6,
)
_VARIANTS_QWEN_CODER_30B_MOE = _declare_precision_variants(
    base_repo="Qwen/Qwen3-Coder-30B-A3B-Instruct",
    bf16_gib=56.8,
    fp8_repo="Qwen/Qwen3-Coder-30B-A3B-Instruct-FP8",
    fp8_gib=28.9,
    q4_repo="cyankiwi/Qwen3-Coder-30B-A3B-Instruct-AWQ-4bit",
    q4_method="compressed-tensors",
    q4_gib=15.6,
)
_VARIANTS_QWEN_14B = _declare_precision_variants(
    base_repo="Qwen/Qwen3-14B",
    bf16_gib=27.6,
    fp8_repo="Qwen/Qwen3-14B-FP8",
    fp8_gib=14.1,
    q4_repo="Qwen/Qwen3-14B-AWQ",
    q4_method="awq",
    q4_gib=7.6,
)
_VARIANTS_QWEN_8B = _declare_precision_variants(
    base_repo="Qwen/Qwen3-8B",
    bf16_gib=15.3,
    fp8_repo="Qwen/Qwen3-8B-FP8",
    fp8_gib=7.8,
    q4_repo="Qwen/Qwen3-8B-AWQ",
    q4_method="awq",
    q4_gib=4.4,
)
_VARIANTS_QWEN_4B = _declare_precision_variants(
    base_repo="Qwen/Qwen3-4B",
    bf16_gib=7.5,
    fp8_repo="Qwen/Qwen3-4B-FP8",
    fp8_gib=3.8,
    q4_repo="Qwen/Qwen3-4B-AWQ",
    q4_method="awq",
    q4_gib=2.2,
)
_VARIANTS_QWEN_122B_MOE = _declare_precision_variants(
    base_repo="Qwen/Qwen3.5-122B-A10B",
    bf16_gib=227.2,
    fp8_repo="Qwen/Qwen3.5-122B-A10B-FP8",
    fp8_gib=115.5,
    q4_repo="Qwen/Qwen3.5-122B-A10B-GPTQ-Int4",
    q4_method="gptq",
    q4_gib=67.65,
    q4_disk_gib=73.45,
)
_VARIANTS_R1_7B = _declare_precision_variants(
    base_repo="deepseek-ai/DeepSeek-R1-Distill-Qwen-7B",
    bf16_gib=14.2,
    q4_repo="casperhansen/deepseek-r1-distill-qwen-7b-awq",
    q4_method="awq",
    q4_gib=4.1,
)
_VARIANTS_DEEPSEEK_V2_LITE = _declare_precision_variants(
    base_repo="deepseek-ai/DeepSeek-V2-Lite-Chat",
    bf16_gib=29.3,
    q4_repo="TechxGenus/DeepSeek-V2-Lite-Chat-AWQ",
    q4_method="awq",
    q4_gib=8.2,
)

# Byte-verified Qwen4 checkpoints (binary GiB from safetensors headers; docs/qwen4_a100_feasibility_research.md)
_VARIANTS_QWEN4_OFFICIAL: Dict[str, Dict[str, Any]] = {
    "FP8": {
        "precision": "FP8",
        "hf_repo_id": "Qwen/Qwen4-35B-A3B-FP8",
        "quant_method": "fp8",
        "online_quantization": None,
        "online_quantization_config": None,
        "gpu_weights_gib": 35.27,
        "weights_gb": 35.27,
        "ple_host_ram_gib": 19.07,
        "vision_weights_gib": 0.83,
        "mtp_weights_gib": 0.85,
        "disk_gib": 56.03,
        "has_mtp": True,
        "bits": 8,
        "allowed_gpus": ["G4", "H100", "A100-80GB"],
    },
    "BF16": {
        "precision": "BF16",
        "hf_repo_id": "Qwen/Qwen4-35B-A3B",
        "quant_method": "bfloat16",
        "online_quantization": None,
        "online_quantization_config": None,
        "gpu_weights_gib": 65.26,
        "weights_gb": 65.26,
        "ple_host_ram_gib": 38.15,
        "vision_weights_gib": 0.83,
        "mtp_weights_gib": 1.60,
        "disk_gib": 105.84,
        "has_mtp": True,
        "bits": 16,
        "allowed_gpus": ["G4"],
    },
}

_VARIANTS_QWEN4_CYBERFROST: Dict[str, Dict[str, Any]] = {
    "FP8": {
        "precision": "FP8",
        "hf_repo_id": "Blackfrost-AI/Cyber-Frost-35B-FP8",
        "quant_method": "fp8",
        "online_quantization": None,
        "online_quantization_config": None,
        "gpu_weights_gib": 35.27,
        "weights_gb": 35.27,
        "ple_host_ram_gib": 19.07,
        "vision_weights_gib": 0.83,
        "mtp_weights_gib": 1.60,
        "disk_gib": 56.78,
        "has_mtp": True,
        "bits": 8,
        "allowed_gpus": ["G4", "H100", "A100-80GB"],
    },
    "NVFP4": {
        "precision": "NVFP4",
        "hf_repo_id": "Blackfrost-AI/Cyber-Frost-35B-NVFP4",
        "quant_method": "nvfp4",
        "online_quantization": None,
        "online_quantization_config": None,
        "gpu_weights_gib": 22.14,
        "weights_gb": 22.14,
        "ple_host_ram_gib": 19.07,
        "vision_weights_gib": 0.83,
        "mtp_weights_gib": 1.60,
        "disk_gib": 43.66,
        "has_mtp": True,
        "bits": 4,
        "allowed_gpus": ["G4", "H100", "A100-80GB", "A100"],
    },
    "BF16": {
        "precision": "BF16",
        "hf_repo_id": "Blackfrost-AI/Cyber-Frost-35B",
        "quant_method": "bfloat16",
        "online_quantization": None,
        "online_quantization_config": None,
        "gpu_weights_gib": 65.26,
        "weights_gb": 65.26,
        "ple_host_ram_gib": 38.15,
        "vision_weights_gib": 0.83,
        "mtp_weights_gib": 1.60,
        "disk_gib": 105.84,
        "has_mtp": True,
        "bits": 16,
        "allowed_gpus": ["G4", "H100", "A100-80GB"],
    },
}

_GGUF_QWEN4_CYBERFROST: List[Dict[str, Any]] = [
    {
        "variant": "Q4_K_M",
        "hf_repo_id": "freakyskittle/Cyber-Frost-35B-GGUF",
        "filename": "Q4_K_M/Cyber-Frost-35B-Q4_K_M.gguf",
        "pattern": "Q4_K_M/*Q4_K_M*.gguf",
        "mmproj_filename": "mmproj-Cyber-Frost-35B-F16.gguf",
        "disk_gib": 31.20,
        "estimated_total_gib": 32.04,
    },
    {
        "variant": "Q8_0",
        "hf_repo_id": "freakyskittle/Cyber-Frost-35B-GGUF",
        "filename": None,
        "pattern": "Q8_0/*Q8_0*.gguf",
        "mmproj_filename": "mmproj-Cyber-Frost-35B-F16.gguf",
        "disk_gib": 55.86,
        "estimated_total_gib": 56.70,
    },
]

_VARIANTS_QWEN4_OBLITERATUS: Dict[str, Dict[str, Any]] = {
    "BF16": {
        "precision": "BF16",
        "hf_repo_id": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
        "quant_method": "bfloat16",
        "online_quantization": None,
        "online_quantization_config": None,
        "gpu_weights_gib": 65.26,
        "weights_gb": 65.26,
        "ple_host_ram_gib": 38.15,
        "vision_weights_gib": 0.83,
        "mtp_weights_gib": 1.60,
        "disk_gib": 105.84,
        "has_mtp": True,
        "bits": 16,
        "allowed_gpus": ["G4", "H100", "A100-80GB"],
    },
    "MXFP4_ONLINE": {
        "precision": "MXFP4_ONLINE",
        "hf_repo_id": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
        "quant_method": "mxfp4",
        "online_quantization": "mxfp4",
        "online_quantization_config": {
            "linear": {"activation": None, "weight": None},
            "moe": {"weight": "mxfp4", "activation": None},
        },
        "gpu_weights_gib": 21.20,
        "weights_gb": 21.20,
        "ple_host_ram_gib": 38.15,
        "vision_weights_gib": 0.83,
        "mtp_weights_gib": 1.60,
        "disk_gib": 105.84,
        "has_mtp": True,
        "bits": 4,
        "allowed_gpus": ["G4", "H100", "A100-80GB", "A100"],
    },
}

_GGUF_QWEN4_OBLITERATUS: List[Dict[str, Any]] = [
    {
        "variant": "Q4_K_M",
        "hf_repo_id": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF",
        "filename": None,
        "pattern": "*Q4_K_M*.gguf",
        "mmproj_filename": None,
        "disk_gib": 30.64,
        "estimated_total_gib": 30.64,
    },
    {
        "variant": "Q4_K_M_BUNDLED",
        "hf_repo_id": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
        "filename": None,
        "pattern": "gguf/*Q4_K_M*.gguf",
        "mmproj_filename": None,
        "disk_gib": 33.08,
        "estimated_total_gib": 33.08,
    },
    {
        "variant": "Q8_0_BUNDLED",
        "hf_repo_id": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
        "filename": None,
        "pattern": "gguf/*Q8_0*.gguf",
        "mmproj_filename": None,
        "disk_gib": 55.02,
        "estimated_total_gib": 55.02,
    },
]

BUILTIN_MODEL_CATALOG: Dict[str, Dict[str, Any]] = {
    "qwen-9b": {
        "alias": "qwen-9b",
        "family": "qwen",
        "total_params_b": 9.0,
        "active_params_b": 9.0,
        "is_moe": False,
        "source": "hf_hub",
        "hf_repo_id": "Qwen/Qwen3.5-9B",
        "fallback_hf_repo_id": "Qwen/Qwen3.5-9B",
        "quantized_hf_repo_id": "cyankiwi/Qwen3.5-9B-AWQ-4bit",
        "quantized_repo_ids": {
            "awq_4bit": "cyankiwi/Qwen3.5-9B-AWQ-4bit",
            "compressed-tensors": "cyankiwi/Qwen3.5-9B-AWQ-4bit",
            "gptq_4bit": "mssfj/Qwen3.5-9B-GPTQ-INT4",
            "quanttrio_awq_4bit": "QuantTrio/Qwen3.5-9B-AWQ",
            "bfloat16": "Qwen/Qwen3.5-9B",
            "Q4": "cyankiwi/Qwen3.5-9B-AWQ-4bit",
            "BF16": "Qwen/Qwen3.5-9B",
        },
        "precision_variants": _VARIANTS_QWEN_9B,
        "gguf_artifacts": [],
        "supported_hardware_tiers": _compute_supported_hardware_tiers(_VARIANTS_QWEN_9B),
        "architecture": "Qwen3_5ForConditionalGeneration",
        "model_type": "qwen3_5",
        "template_family": "qwen3_chatml",
        "preferred_gpu": "T4",
        "min_gpu_tier": "T4",
        "recommended_gpu_tier": "T4",
        "supported_gpus": _compute_supported_hardware_tiers(_VARIANTS_QWEN_9B),
        "compatible_gpus": _compute_supported_hardware_tiers(_VARIANTS_QWEN_9B),
        "compatible_gpu_tiers": ["T4", "L4", "A100"],
        "weights_gb": 4.7,
        "gpu_weights_gib": 4.7,
        "stop_token_ids": [248046, 248044],
        "default_precision_by_gpu": {
            "v5e-1": "Q4",
            "T4": "Q4",
            "L4": "BF16",
            "v6e-1": "BF16",
            "A100": "BF16",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "precision_by_gpu": {
            "v5e-1": "Q4",
            "T4": "Q4",
            "L4": "BF16",
            "v6e-1": "BF16",
            "A100": "BF16",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "native_max_position_embeddings": 262144,
        "max_model_len": 16384,
        "max_output_tokens": 8192,
        "storage_uri": None,
        "description": "Fast default reasoning & coding model (Qwen3.5-9B, 4.7 GiB Q4 on T4/v5e-1 or 16.8 GiB BF16 on L4/A100+).",
    },
    "r1-14b": {
        "alias": "r1-14b",
        "family": "deepseek",
        "total_params_b": 14.8,
        "active_params_b": 14.8,
        "is_moe": False,
        "source": "hf_hub",
        "hf_repo_id": "deepseek-ai/DeepSeek-R1-Distill-Qwen-14B",
        "fallback_hf_repo_id": "deepseek-ai/DeepSeek-R1-Distill-Qwen-14B",
        "quantized_hf_repo_id": "casperhansen/deepseek-r1-distill-qwen-14b-awq",
        "quantized_repo_ids": {
            "awq_4bit": "casperhansen/deepseek-r1-distill-qwen-14b-awq",
            "bfloat16": "deepseek-ai/DeepSeek-R1-Distill-Qwen-14B",
            "Q4": "casperhansen/deepseek-r1-distill-qwen-14b-awq",
            "BF16": "deepseek-ai/DeepSeek-R1-Distill-Qwen-14B",
        },
        "precision_variants": _VARIANTS_R1_14B,
        "gguf_artifacts": [],
        "supported_hardware_tiers": _compute_supported_hardware_tiers(_VARIANTS_R1_14B),
        "architecture": "Qwen2ForCausalLM",
        "model_type": "qwen2",
        "template_family": "deepseek_r1_distill",
        "preferred_gpu": "L4",
        "min_gpu_tier": "T4",
        "recommended_gpu_tier": "L4",
        "supported_gpus": _compute_supported_hardware_tiers(_VARIANTS_R1_14B),
        "compatible_gpus": _compute_supported_hardware_tiers(_VARIANTS_R1_14B),
        "compatible_gpu_tiers": ["T4", "L4", "A100"],
        "weights_gb": 7.6,
        "gpu_weights_gib": 7.6,
        "stop_token_ids": [151643, 151645],
        "default_precision_by_gpu": {
            "v5e-1": "Q4",
            "T4": "Q4",
            "L4": "Q4",
            "v6e-1": "BF16",
            "A100": "BF16",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "precision_by_gpu": {
            "v5e-1": "Q4",
            "T4": "Q4",
            "L4": "Q4",
            "v6e-1": "BF16",
            "A100": "BF16",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "native_max_position_embeddings": 131072,
        "max_model_len": 16384,
        "max_output_tokens": 8192,
        "storage_uri": None,
        "description": "Medium DeepSeek-R1 distilled reasoning specialist (14B dense, 7.6 GiB AWQ Q4 on T4/L4 or 27.6 GiB BF16 on A100+).",
    },
    "qwen-27b": {
        "alias": "qwen-27b",
        "family": "qwen",
        "total_params_b": 27.0,
        "active_params_b": 27.0,
        "is_moe": False,
        "source": "hf_hub",
        "hf_repo_id": "Qwen/Qwen3.5-27B",
        "fallback_hf_repo_id": "Qwen/Qwen3.5-27B",
        "quantized_hf_repo_id": "cyankiwi/Qwen3.5-27B-AWQ-4bit",
        "quantized_repo_ids": {
            "awq_4bit": "cyankiwi/Qwen3.5-27B-AWQ-4bit",
            "compressed-tensors": "cyankiwi/Qwen3.5-27B-AWQ-4bit",
            "qwen36_awq_4bit": "Alennnndy/Qwen3.6-27B-AWQ-4bit",
            "fp8": "Qwen/Qwen3.5-27B-FP8",
            "bfloat16": "Qwen/Qwen3.5-27B",
            "Q4": "cyankiwi/Qwen3.5-27B-AWQ-4bit",
            "FP8": "Qwen/Qwen3.5-27B-FP8",
            "BF16": "Qwen/Qwen3.5-27B",
        },
        "precision_variants": _VARIANTS_QWEN_27B,
        "gguf_artifacts": _GGUF_QWEN_27B,
        "supported_hardware_tiers": _compute_supported_hardware_tiers(_VARIANTS_QWEN_27B, _GGUF_QWEN_27B),
        "architecture": "Qwen3_5ForConditionalGeneration",
        "model_type": "qwen3_5",
        "template_family": "qwen3_chatml",
        "preferred_gpu": "A100",
        "min_gpu_tier": "L4",
        "recommended_gpu_tier": "A100",
        "supported_gpus": _compute_supported_hardware_tiers(_VARIANTS_QWEN_27B, _GGUF_QWEN_27B),
        "compatible_gpus": _compute_supported_hardware_tiers(_VARIANTS_QWEN_27B, _GGUF_QWEN_27B),
        "compatible_gpu_tiers": ["L4", "A100"],
        "weights_gb": 17.5,
        "gpu_weights_gib": 17.5,
        "stop_token_ids": [248046, 248044],
        "default_precision_by_gpu": {
            "L4": "Q4",
            "v6e-1": "Q4",
            "A100": "Q4",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "precision_by_gpu": {
            "L4": "Q4",
            "v6e-1": "Q4",
            "A100": "Q4",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "native_max_position_embeddings": 262144,
        "max_model_len": 32768,
        "max_output_tokens": 8192,
        "storage_uri": None,
        "description": "Daily workhorse 27B dense coding & tool model (Qwen3.5/3.6-27B, 17.5 GiB Q4 on L4/A100 or 50.3 GiB BF16 on 80GB+).",
    },
    "qwen3.8-27b": {
        "alias": "qwen3.8-27b",
        "family": "qwen",
        "total_params_b": 27.0,
        "active_params_b": 27.0,
        "is_moe": False,
        "source": "hf_hub",
        "hf_repo_id": "Qwen/Qwen3.8-27B",
        "fallback_hf_repo_id": "Qwen/Qwen3.8-27B",
        "quantized_hf_repo_id": "cyankiwi/Qwen3.8-27B-AWQ-INT4",
        "quantized_repo_ids": {
            "awq_4bit": "cyankiwi/Qwen3.8-27B-AWQ-INT4",
            "compressed-tensors": "cyankiwi/Qwen3.8-27B-AWQ-INT4",
            "fp8": "Qwen/Qwen3.8-27B-FP8",
            "bfloat16": "Qwen/Qwen3.8-27B",
            "Q4": "cyankiwi/Qwen3.8-27B-AWQ-INT4",
            "FP8": "Qwen/Qwen3.8-27B-FP8",
            "BF16": "Qwen/Qwen3.8-27B",
        },
        "precision_variants": _VARIANTS_QWEN38_27B,
        "gguf_artifacts": _GGUF_QWEN38_27B,
        "supported_hardware_tiers": _compute_supported_hardware_tiers(_VARIANTS_QWEN38_27B, _GGUF_QWEN38_27B),
        "architecture": "Qwen3_5ForConditionalGeneration",
        "model_type": "qwen3_5",
        "template_family": "qwen3_chatml",
        "preferred_gpu": "A100",
        "min_gpu_tier": "L4",
        "recommended_gpu_tier": "A100",
        "supported_gpus": _compute_supported_hardware_tiers(_VARIANTS_QWEN38_27B, _GGUF_QWEN38_27B),
        "compatible_gpus": _compute_supported_hardware_tiers(_VARIANTS_QWEN38_27B, _GGUF_QWEN38_27B),
        "compatible_gpu_tiers": ["L4", "A100"],
        "weights_gb": 17.9,
        "gpu_weights_gib": 17.9,
        "stop_token_ids": [248046, 248044],
        "default_precision_by_gpu": {
            "L4": "Q4",
            "v6e-1": "Q4",
            "A100": "Q4",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "precision_by_gpu": {
            "L4": "Q4",
            "v6e-1": "Q4",
            "A100": "Q4",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "native_max_position_embeddings": 262144,
        "max_model_len": 32768,
        "max_output_tokens": 8192,
        "storage_uri": None,
        "description": "Default platodoom 27B dense coding, reasoning & vision model (Qwen3.8-27B, 17.9 GiB Q4 on L4/A100 or 50.3 GiB BF16 on 80GB+).",
    },
    "qwen-35b-moe": {
        "alias": "qwen-35b-moe",
        "family": "qwen",
        "total_params_b": 35.0,
        "active_params_b": 3.0,
        "is_moe": True,
        "source": "hf_hub",
        "hf_repo_id": "Qwen/Qwen3.5-35B-A3B",
        "fallback_hf_repo_id": "Qwen/Qwen3.5-35B-A3B",
        "quantized_hf_repo_id": "Qwen/Qwen3.5-35B-A3B-GPTQ-Int4",
        "quantized_repo_ids": {
            "gptq_4bit": "Qwen/Qwen3.5-35B-A3B-GPTQ-Int4",
            "awq_4bit": "QuantTrio/Qwen3.6-35B-A3B-AWQ",
            "fp8": "Qwen/Qwen3.5-35B-A3B-FP8",
            "bfloat16": "Qwen/Qwen3.5-35B-A3B",
            "Q4": "Qwen/Qwen3.5-35B-A3B-GPTQ-Int4",
            "FP8": "Qwen/Qwen3.5-35B-A3B-FP8",
            "BF16": "Qwen/Qwen3.5-35B-A3B",
        },
        "precision_variants": _VARIANTS_QWEN_35B_MOE,
        "gguf_artifacts": _GGUF_QWEN_35B_MOE,
        "supported_hardware_tiers": _compute_supported_hardware_tiers(_VARIANTS_QWEN_35B_MOE, _GGUF_QWEN_35B_MOE),
        "architecture": "Qwen3_5MoeForConditionalGeneration",
        "model_type": "qwen3_5_moe",
        "template_family": "qwen3_chatml",
        "preferred_gpu": "A100",
        "min_gpu_tier": "L4",
        "recommended_gpu_tier": "A100",
        "supported_gpus": _compute_supported_hardware_tiers(_VARIANTS_QWEN_35B_MOE, _GGUF_QWEN_35B_MOE),
        "compatible_gpus": _compute_supported_hardware_tiers(_VARIANTS_QWEN_35B_MOE, _GGUF_QWEN_35B_MOE),
        "compatible_gpu_tiers": ["L4", "A100"],
        "weights_gb": 17.7,
        "gpu_weights_gib": 17.7,
        "stop_token_ids": [248046, 248044],
        "default_precision_by_gpu": {
            "L4": "Q4",
            "v6e-1": "Q4",
            "A100": "Q4",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "precision_by_gpu": {
            "L4": "Q4",
            "v6e-1": "Q4",
            "A100": "Q4",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "native_max_position_embeddings": 262144,
        "max_model_len": 32768,
        "max_output_tokens": 8192,
        "storage_uri": None,
        "description": "High-throughput 35B MoE model (~3B active/token, 17.7 GiB Q4 on L4/A100 or 65.2 GiB BF16 on 80GB+).",
    },
    "r1-32b": {
        "alias": "r1-32b",
        "family": "deepseek",
        "total_params_b": 32.8,
        "active_params_b": 32.8,
        "is_moe": False,
        "source": "hf_hub",
        "hf_repo_id": "deepseek-ai/DeepSeek-R1-Distill-Qwen-32B",
        "fallback_hf_repo_id": "deepseek-ai/DeepSeek-R1-Distill-Qwen-32B",
        "quantized_hf_repo_id": "casperhansen/deepseek-r1-distill-qwen-32b-awq",
        "quantized_repo_ids": {
            "awq_4bit": "casperhansen/deepseek-r1-distill-qwen-32b-awq",
            "bfloat16": "deepseek-ai/DeepSeek-R1-Distill-Qwen-32B",
            "Q4": "casperhansen/deepseek-r1-distill-qwen-32b-awq",
            "BF16": "deepseek-ai/DeepSeek-R1-Distill-Qwen-32B",
        },
        "precision_variants": _VARIANTS_R1_32B,
        "gguf_artifacts": _GGUF_R1_32B,
        "supported_hardware_tiers": _compute_supported_hardware_tiers(_VARIANTS_R1_32B, _GGUF_R1_32B),
        "architecture": "Qwen2ForCausalLM",
        "model_type": "qwen2",
        "template_family": "deepseek_r1_distill",
        "preferred_gpu": "A100",
        "min_gpu_tier": "L4",
        "recommended_gpu_tier": "A100",
        "supported_gpus": _compute_supported_hardware_tiers(_VARIANTS_R1_32B, _GGUF_R1_32B),
        "compatible_gpus": _compute_supported_hardware_tiers(_VARIANTS_R1_32B, _GGUF_R1_32B),
        "compatible_gpu_tiers": ["L4", "A100"],
        "weights_gb": 16.8,
        "gpu_weights_gib": 16.8,
        "stop_token_ids": [151643, 151645],
        "default_precision_by_gpu": {
            "L4": "Q4",
            "v6e-1": "Q4",
            "A100": "Q4",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "precision_by_gpu": {
            "L4": "Q4",
            "v6e-1": "Q4",
            "A100": "Q4",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "native_max_position_embeddings": 131072,
        "max_model_len": 32768,
        "max_output_tokens": 8192,
        "storage_uri": None,
        "description": "Deep reasoning 32B dense specialist (DeepSeek-R1-Distill-Qwen-32B, 16.8 GiB Q4 on L4/A100 or 61.0 GiB BF16 on 80GB+).",
    },
    "qwen-30b-moe": {
        "alias": "qwen-30b-moe",
        "family": "qwen",
        "total_params_b": 30.5,
        "active_params_b": 3.3,
        "is_moe": True,
        "source": "hf_hub",
        "hf_repo_id": "Qwen/Qwen3-30B-A3B",
        "fallback_hf_repo_id": "Qwen/Qwen3-30B-A3B",
        "quantized_hf_repo_id": "Qwen/Qwen3-30B-A3B-GPTQ-Int4",
        "quantized_repo_ids": {
            "gptq_4bit": "Qwen/Qwen3-30B-A3B-GPTQ-Int4",
            "awq_4bit": "stelterlab/Qwen3-30B-A3B-Instruct-2507-AWQ",
            "stelterlab_awq_4bit": "stelterlab/Qwen3-30B-A3B-Instruct-2507-AWQ",
            "fp8": "Qwen/Qwen3-30B-A3B-FP8",
            "bfloat16": "Qwen/Qwen3-30B-A3B",
            "Q4": "Qwen/Qwen3-30B-A3B-GPTQ-Int4",
            "FP8": "Qwen/Qwen3-30B-A3B-FP8",
            "BF16": "Qwen/Qwen3-30B-A3B",
        },
        "precision_variants": _VARIANTS_QWEN_30B_MOE,
        "gguf_artifacts": [],
        "supported_hardware_tiers": _compute_supported_hardware_tiers(_VARIANTS_QWEN_30B_MOE),
        "architecture": "Qwen3MoeForCausalLM",
        "model_type": "qwen3_moe",
        "template_family": "qwen3_chatml",
        "preferred_gpu": "A100",
        "min_gpu_tier": "L4",
        "recommended_gpu_tier": "A100",
        "supported_gpus": _compute_supported_hardware_tiers(_VARIANTS_QWEN_30B_MOE),
        "compatible_gpus": _compute_supported_hardware_tiers(_VARIANTS_QWEN_30B_MOE),
        "compatible_gpu_tiers": ["L4", "v6e-1", "A100", "A100-80GB", "H100", "G4"],
        "weights_gb": 15.6,
        "gpu_weights_gib": 15.6,
        "stop_token_ids": [151645, 151643],
        "default_precision_by_gpu": {
            "L4": "Q4",
            "v6e-1": "Q4",
            "A100": "Q4",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "precision_by_gpu": {
            "L4": "Q4",
            "v6e-1": "Q4",
            "A100": "Q4",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "native_max_position_embeddings": 131072,
        "max_model_len": 32768,
        "max_output_tokens": 8192,
        "storage_uri": None,
        "description": "Fast Qwen3-30B-A3B MoE general & agent workhorse (3.3B active/token, 15.6 GiB Q4 on L4/A100 or 56.8 GiB BF16 on 80GB+).",
    },
    "qwen-coder-30b-moe": {
        "alias": "qwen-coder-30b-moe",
        "family": "qwen",
        "total_params_b": 30.5,
        "active_params_b": 3.3,
        "is_moe": True,
        "source": "hf_hub",
        "hf_repo_id": "Qwen/Qwen3-Coder-30B-A3B-Instruct",
        "fallback_hf_repo_id": "Qwen/Qwen3-Coder-30B-A3B-Instruct",
        "quantized_hf_repo_id": "cyankiwi/Qwen3-Coder-30B-A3B-Instruct-AWQ-4bit",
        "quantized_repo_ids": {
            "awq_4bit": "cyankiwi/Qwen3-Coder-30B-A3B-Instruct-AWQ-4bit",
            "compressed-tensors": "cyankiwi/Qwen3-Coder-30B-A3B-Instruct-AWQ-4bit",
            "fp8": "Qwen/Qwen3-Coder-30B-A3B-Instruct-FP8",
            "bfloat16": "Qwen/Qwen3-Coder-30B-A3B-Instruct",
            "Q4": "cyankiwi/Qwen3-Coder-30B-A3B-Instruct-AWQ-4bit",
            "FP8": "Qwen/Qwen3-Coder-30B-A3B-Instruct-FP8",
            "BF16": "Qwen/Qwen3-Coder-30B-A3B-Instruct",
        },
        "precision_variants": _VARIANTS_QWEN_CODER_30B_MOE,
        "gguf_artifacts": [],
        "supported_hardware_tiers": _compute_supported_hardware_tiers(_VARIANTS_QWEN_CODER_30B_MOE),
        "architecture": "Qwen3MoeForCausalLM",
        "model_type": "qwen3_moe",
        "template_family": "qwen3_chatml",
        "preferred_gpu": "A100",
        "min_gpu_tier": "L4",
        "recommended_gpu_tier": "A100",
        "supported_gpus": _compute_supported_hardware_tiers(_VARIANTS_QWEN_CODER_30B_MOE),
        "compatible_gpus": _compute_supported_hardware_tiers(_VARIANTS_QWEN_CODER_30B_MOE),
        "compatible_gpu_tiers": ["L4", "v6e-1", "A100", "A100-80GB", "H100", "G4"],
        "weights_gb": 15.6,
        "gpu_weights_gib": 15.6,
        "stop_token_ids": [151645, 151643],
        "default_precision_by_gpu": {
            "L4": "Q4",
            "v6e-1": "Q4",
            "A100": "Q4",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "precision_by_gpu": {
            "L4": "Q4",
            "v6e-1": "Q4",
            "A100": "Q4",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "native_max_position_embeddings": 262144,
        "max_model_len": 32768,
        "max_output_tokens": 8192,
        "storage_uri": None,
        "description": "Dedicated Qwen3-Coder-30B-A3B MoE coding specialist (15.6 GiB Q4 on L4/A100 or 56.8 GiB BF16 on 80GB+).",
    },
    "qwen-14b": {
        "alias": "qwen-14b",
        "family": "qwen",
        "total_params_b": 14.8,
        "active_params_b": 14.8,
        "is_moe": False,
        "source": "hf_hub",
        "hf_repo_id": "Qwen/Qwen3-14B",
        "fallback_hf_repo_id": "Qwen/Qwen3-14B",
        "quantized_hf_repo_id": "Qwen/Qwen3-14B-AWQ",
        "quantized_repo_ids": {
            "awq_4bit": "Qwen/Qwen3-14B-AWQ",
            "fp8": "Qwen/Qwen3-14B-FP8",
            "bfloat16": "Qwen/Qwen3-14B",
            "Q4": "Qwen/Qwen3-14B-AWQ",
            "FP8": "Qwen/Qwen3-14B-FP8",
            "BF16": "Qwen/Qwen3-14B",
        },
        "precision_variants": _VARIANTS_QWEN_14B,
        "gguf_artifacts": [],
        "supported_hardware_tiers": _compute_supported_hardware_tiers(_VARIANTS_QWEN_14B),
        "architecture": "Qwen3ForCausalLM",
        "model_type": "qwen3",
        "template_family": "qwen3_chatml",
        "preferred_gpu": "L4",
        "min_gpu_tier": "T4",
        "recommended_gpu_tier": "L4",
        "supported_gpus": _compute_supported_hardware_tiers(_VARIANTS_QWEN_14B),
        "compatible_gpus": _compute_supported_hardware_tiers(_VARIANTS_QWEN_14B),
        "compatible_gpu_tiers": _compute_supported_hardware_tiers(_VARIANTS_QWEN_14B),
        "weights_gb": 7.6,
        "gpu_weights_gib": 7.6,
        "stop_token_ids": [151645, 151643],
        "default_precision_by_gpu": {
            "v5e-1": "Q4",
            "T4": "Q4",
            "L4": "FP8",
            "v6e-1": "FP8",
            "A100": "BF16",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "precision_by_gpu": {
            "v5e-1": "Q4",
            "T4": "Q4",
            "L4": "FP8",
            "v6e-1": "FP8",
            "A100": "BF16",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "native_max_position_embeddings": 131072,
        "max_model_len": 16384,
        "max_output_tokens": 8192,
        "storage_uri": None,
        "description": "Balanced Qwen3-14B dense coding & tool specialist (7.6 GiB Q4 on T4/v5e-1, 14.1 GiB FP8 on L4, 27.6 GiB BF16 on A100+).",
    },
    "qwen-8b": {
        "alias": "qwen-8b",
        "family": "qwen",
        "total_params_b": 8.2,
        "active_params_b": 8.2,
        "is_moe": False,
        "source": "hf_hub",
        "hf_repo_id": "Qwen/Qwen3-8B",
        "fallback_hf_repo_id": "Qwen/Qwen3-8B",
        "quantized_hf_repo_id": "Qwen/Qwen3-8B-AWQ",
        "quantized_repo_ids": {
            "awq_4bit": "Qwen/Qwen3-8B-AWQ",
            "fp8": "Qwen/Qwen3-8B-FP8",
            "bfloat16": "Qwen/Qwen3-8B",
            "Q4": "Qwen/Qwen3-8B-AWQ",
            "FP8": "Qwen/Qwen3-8B-FP8",
            "BF16": "Qwen/Qwen3-8B",
        },
        "precision_variants": _VARIANTS_QWEN_8B,
        "gguf_artifacts": [],
        "supported_hardware_tiers": _compute_supported_hardware_tiers(_VARIANTS_QWEN_8B),
        "architecture": "Qwen3ForCausalLM",
        "model_type": "qwen3",
        "template_family": "qwen3_chatml",
        "preferred_gpu": "T4",
        "min_gpu_tier": "T4",
        "recommended_gpu_tier": "T4",
        "supported_gpus": _compute_supported_hardware_tiers(_VARIANTS_QWEN_8B),
        "compatible_gpus": _compute_supported_hardware_tiers(_VARIANTS_QWEN_8B),
        "compatible_gpu_tiers": _compute_supported_hardware_tiers(_VARIANTS_QWEN_8B),
        "weights_gb": 4.4,
        "gpu_weights_gib": 4.4,
        "stop_token_ids": [151645, 151643],
        "default_precision_by_gpu": {
            "v5e-1": "Q4",
            "T4": "Q4",
            "L4": "BF16",
            "v6e-1": "BF16",
            "A100": "BF16",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "precision_by_gpu": {
            "v5e-1": "Q4",
            "T4": "Q4",
            "L4": "BF16",
            "v6e-1": "BF16",
            "A100": "BF16",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "native_max_position_embeddings": 131072,
        "max_model_len": 16384,
        "max_output_tokens": 8192,
        "storage_uri": None,
        "description": "Compact Qwen3-8B dense specialist (4.4 GiB Q4 on T4/v5e-1 or 15.3 GiB BF16 on L4+).",
    },
    "qwen-4b": {
        "alias": "qwen-4b",
        "family": "qwen",
        "total_params_b": 4.0,
        "active_params_b": 4.0,
        "is_moe": False,
        "source": "hf_hub",
        "hf_repo_id": "Qwen/Qwen3-4B",
        "fallback_hf_repo_id": "Qwen/Qwen3-4B",
        "quantized_hf_repo_id": "Qwen/Qwen3-4B-AWQ",
        "quantized_repo_ids": {
            "awq_4bit": "Qwen/Qwen3-4B-AWQ",
            "fp8": "Qwen/Qwen3-4B-FP8",
            "bfloat16": "Qwen/Qwen3-4B",
            "Q4": "Qwen/Qwen3-4B-AWQ",
            "FP8": "Qwen/Qwen3-4B-FP8",
            "BF16": "Qwen/Qwen3-4B",
        },
        "precision_variants": _VARIANTS_QWEN_4B,
        "gguf_artifacts": [],
        "supported_hardware_tiers": _compute_supported_hardware_tiers(_VARIANTS_QWEN_4B),
        "architecture": "Qwen3ForCausalLM",
        "model_type": "qwen3",
        "template_family": "qwen3_chatml",
        "preferred_gpu": "T4",
        "min_gpu_tier": "T4",
        "recommended_gpu_tier": "T4",
        "supported_gpus": _compute_supported_hardware_tiers(_VARIANTS_QWEN_4B),
        "compatible_gpus": _compute_supported_hardware_tiers(_VARIANTS_QWEN_4B),
        "compatible_gpu_tiers": _compute_supported_hardware_tiers(_VARIANTS_QWEN_4B),
        "weights_gb": 2.2,
        "gpu_weights_gib": 2.2,
        "stop_token_ids": [151645, 151643],
        "default_precision_by_gpu": {
            "v5e-1": "Q4",
            "T4": "Q4",
            "L4": "BF16",
            "v6e-1": "BF16",
            "A100": "BF16",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "precision_by_gpu": {
            "v5e-1": "Q4",
            "T4": "Q4",
            "L4": "BF16",
            "v6e-1": "BF16",
            "A100": "BF16",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "native_max_position_embeddings": 131072,
        "max_model_len": 16384,
        "max_output_tokens": 8192,
        "storage_uri": None,
        "description": "Ultra-light Qwen3-4B fast router/verifier model (2.2 GiB Q4, ideal for 2-3 model co-resident stacks).",
    },
    "qwen-122b-moe": {
        "alias": "qwen-122b-moe",
        "family": "qwen",
        "total_params_b": 122.0,
        "active_params_b": 10.0,
        "is_moe": True,
        "source": "hf_hub",
        "hf_repo_id": "Qwen/Qwen3.5-122B-A10B",
        "fallback_hf_repo_id": "Qwen/Qwen3.5-122B-A10B",
        "quantized_hf_repo_id": "Qwen/Qwen3.5-122B-A10B-GPTQ-Int4",
        "quantized_repo_ids": {
            "gptq_4bit": "Qwen/Qwen3.5-122B-A10B-GPTQ-Int4",
            "fp8": "Qwen/Qwen3.5-122B-A10B-FP8",
            "bfloat16": "Qwen/Qwen3.5-122B-A10B",
            "Q4": "Qwen/Qwen3.5-122B-A10B-GPTQ-Int4",
            "FP8": "Qwen/Qwen3.5-122B-A10B-FP8",
            "BF16": "Qwen/Qwen3.5-122B-A10B",
        },
        "precision_variants": _VARIANTS_QWEN_122B_MOE,
        "gguf_artifacts": _GGUF_QWEN_122B_MOE,
        "supported_hardware_tiers": _compute_supported_hardware_tiers(_VARIANTS_QWEN_122B_MOE, _GGUF_QWEN_122B_MOE),
        "architecture": "Qwen3_5MoeForConditionalGeneration",
        "model_type": "qwen3_5_moe",
        "template_family": "qwen3_chatml",
        "preferred_gpu": "G4",
        "min_gpu_tier": "A100-80GB",
        "recommended_gpu_tier": "G4",
        "supported_gpus": _compute_supported_hardware_tiers(_VARIANTS_QWEN_122B_MOE, _GGUF_QWEN_122B_MOE),
        "compatible_gpus": _compute_supported_hardware_tiers(_VARIANTS_QWEN_122B_MOE, _GGUF_QWEN_122B_MOE),
        "compatible_gpu_tiers": _compute_supported_hardware_tiers(_VARIANTS_QWEN_122B_MOE, _GGUF_QWEN_122B_MOE),
        "weights_gb": 67.65,
        "gpu_weights_gib": 67.65,
        "disk_gib": 73.45,
        "stop_token_ids": [248046, 248044],
        "default_precision_by_gpu": {
            "A100-80GB": "Q4",
            "H100": "Q4",
            "G4": "Q4",
        },
        "precision_by_gpu": {
            "A100-80GB": "Q4",
            "H100": "Q4",
            "G4": "Q4",
        },
        "native_max_position_embeddings": 262144,
        "max_model_len": 32768,
        "max_output_tokens": 8192,
        "storage_uri": None,
        "description": "Flagship Qwen3.5-122B-A10B MoE frontier model (67.65 GiB Q4 vLLM on A100-80GB/H100/G4; 71.28 GiB Q4_K_M GGUF hybrid on A100-40GB High-RAM).",
    },
    "r1-7b": {
        "alias": "r1-7b",
        "family": "deepseek",
        "total_params_b": 7.6,
        "active_params_b": 7.6,
        "is_moe": False,
        "source": "hf_hub",
        "hf_repo_id": "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B",
        "fallback_hf_repo_id": "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B",
        "quantized_hf_repo_id": "casperhansen/deepseek-r1-distill-qwen-7b-awq",
        "quantized_repo_ids": {
            "awq_4bit": "casperhansen/deepseek-r1-distill-qwen-7b-awq",
            "bfloat16": "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B",
            "Q4": "casperhansen/deepseek-r1-distill-qwen-7b-awq",
            "BF16": "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B",
        },
        "precision_variants": _VARIANTS_R1_7B,
        "gguf_artifacts": [],
        "supported_hardware_tiers": _compute_supported_hardware_tiers(_VARIANTS_R1_7B),
        "architecture": "Qwen2ForCausalLM",
        "model_type": "qwen2",
        "template_family": "deepseek_r1_distill",
        "preferred_gpu": "T4",
        "min_gpu_tier": "T4",
        "recommended_gpu_tier": "T4",
        "supported_gpus": _compute_supported_hardware_tiers(_VARIANTS_R1_7B),
        "compatible_gpus": _compute_supported_hardware_tiers(_VARIANTS_R1_7B),
        "compatible_gpu_tiers": _compute_supported_hardware_tiers(_VARIANTS_R1_7B),
        "weights_gb": 4.1,
        "gpu_weights_gib": 4.1,
        "stop_token_ids": [151643, 151645],
        "default_precision_by_gpu": {
            "v5e-1": "Q4",
            "T4": "Q4",
            "L4": "BF16",
            "v6e-1": "BF16",
            "A100": "BF16",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "precision_by_gpu": {
            "v5e-1": "Q4",
            "T4": "Q4",
            "L4": "BF16",
            "v6e-1": "BF16",
            "A100": "BF16",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "native_max_position_embeddings": 131072,
        "max_model_len": 16384,
        "max_output_tokens": 8192,
        "storage_uri": None,
        "description": "Compact DeepSeek-R1-Distill-Qwen-7B reasoning specialist (4.1 GiB Q4, ideal co-resident reasoning slot).",
    },
    "deepseek-v2-lite": {
        "alias": "deepseek-v2-lite",
        "family": "deepseek",
        "total_params_b": 15.7,
        "active_params_b": 2.4,
        "is_moe": True,
        "source": "hf_hub",
        "hf_repo_id": "deepseek-ai/DeepSeek-V2-Lite-Chat",
        "fallback_hf_repo_id": "deepseek-ai/DeepSeek-V2-Lite-Chat",
        "quantized_hf_repo_id": "TechxGenus/DeepSeek-V2-Lite-Chat-AWQ",
        "quantized_repo_ids": {
            "awq_4bit": "TechxGenus/DeepSeek-V2-Lite-Chat-AWQ",
            "bfloat16": "deepseek-ai/DeepSeek-V2-Lite-Chat",
            "Q4": "TechxGenus/DeepSeek-V2-Lite-Chat-AWQ",
            "BF16": "deepseek-ai/DeepSeek-V2-Lite-Chat",
        },
        "precision_variants": _VARIANTS_DEEPSEEK_V2_LITE,
        "gguf_artifacts": [],
        "supported_hardware_tiers": _compute_supported_hardware_tiers(_VARIANTS_DEEPSEEK_V2_LITE),
        "architecture": "DeepseekV2ForCausalLM",
        "model_type": "deepseek_v2",
        "template_family": "deepseek_v2_chat",
        "preferred_gpu": "L4",
        "min_gpu_tier": "T4",
        "recommended_gpu_tier": "L4",
        "supported_gpus": _compute_supported_hardware_tiers(_VARIANTS_DEEPSEEK_V2_LITE),
        "compatible_gpus": _compute_supported_hardware_tiers(_VARIANTS_DEEPSEEK_V2_LITE),
        "compatible_gpu_tiers": _compute_supported_hardware_tiers(_VARIANTS_DEEPSEEK_V2_LITE),
        "weights_gb": 8.2,
        "gpu_weights_gib": 8.2,
        "stop_token_ids": [100001],
        "default_precision_by_gpu": {
            "v5e-1": "Q4",
            "T4": "Q4",
            "L4": "Q4",
            "v6e-1": "Q4",
            "A100": "BF16",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "precision_by_gpu": {
            "v5e-1": "Q4",
            "T4": "Q4",
            "L4": "Q4",
            "v6e-1": "Q4",
            "A100": "BF16",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "native_max_position_embeddings": 32768,
        "max_model_len": 16384,
        "max_output_tokens": 8192,
        "storage_uri": None,
        "description": "Fast DeepSeek-V2-Lite-Chat MoE model (15.7B total / 2.4B active, 8.2 GiB Q4 or 29.3 GiB BF16).",
    },
    "flux-klein-4b": {
        "alias": "flux-klein-4b",
        "source": "hf_hub",
        "hf_repo_id": "black-forest-labs/FLUX.2-klein-base-4B",
        "quantized_hf_repo_id": "black-forest-labs/FLUX.2-klein-4b-fp8",
        "quantized_repo_ids": {
            "fp8": "black-forest-labs/FLUX.2-klein-4b-fp8",
            "gguf": "unsloth/FLUX.2-klein-4B-GGUF",
            "bfloat16": "black-forest-labs/FLUX.2-klein-base-4B",
        },
        "architecture": "FluxPipeline",
        "model_type": "diffusion_image",
        "template_family": "image_generation",
        "preferred_gpu": "T4",
        "min_gpu_tier": "T4",
        "recommended_gpu_tier": "T4",
        "supported_gpus": ["T4", "L4", "A100", "A100-80GB", "H100", "G4"],
        "compatible_gpus": ["T4", "L4", "A100", "A100-80GB", "H100", "G4"],
        "compatible_gpu_tiers": ["T4", "L4", "A100"],
        "min_vram_gb": 12.0,
        "stop_token_ids": [],
        "default_precision_by_gpu": {"T4": "fp8", "L4": "fp8", "A100": "bfloat16", "A100-80GB": "bfloat16", "H100": "bfloat16", "G4": "bfloat16"},
        "precision_by_gpu": {"T4": "fp8", "L4": "fp8", "A100": "bfloat16", "A100-80GB": "bfloat16", "H100": "bfloat16", "G4": "bfloat16"},
        "max_model_len": 512,
        "max_num_seqs": 1,
        "storage_uri": None,
        "modality": "image",
        "description": "Optional auxiliary image generation model (FLUX.2 Klein 4B).",
    },
    "flux-klein-9b": {
        "alias": "flux-klein-9b",
        "source": "hf_hub",
        "hf_repo_id": "black-forest-labs/FLUX.2-klein-9B",
        "quantized_hf_repo_id": "unsloth/FLUX.2-klein-9B-GGUF",
        "quantized_repo_ids": {
            "gguf": "unsloth/FLUX.2-klein-9B-GGUF",
            "bfloat16": "black-forest-labs/FLUX.2-klein-9B",
        },
        "architecture": "FluxPipeline",
        "model_type": "diffusion_image",
        "template_family": "image_generation",
        "preferred_gpu": "L4",
        "min_gpu_tier": "L4",
        "recommended_gpu_tier": "L4",
        "supported_gpus": ["L4", "A100", "A100-80GB", "H100", "G4"],
        "compatible_gpus": ["L4", "A100", "A100-80GB", "H100", "G4"],
        "compatible_gpu_tiers": ["L4", "A100"],
        "min_vram_gb": 18.0,
        "stop_token_ids": [],
        "default_precision_by_gpu": {"L4": "gguf", "A100": "bfloat16", "A100-80GB": "bfloat16", "H100": "bfloat16", "G4": "bfloat16"},
        "precision_by_gpu": {"L4": "gguf", "A100": "bfloat16", "A100-80GB": "bfloat16", "H100": "bfloat16", "G4": "bfloat16"},
        "max_model_len": 512,
        "max_num_seqs": 1,
        "storage_uri": None,
        "modality": "image",
        "description": "Optional auxiliary image generation model (FLUX.2 Klein 9B).",
    },
    "z-image-turbo": {
        "alias": "z-image-turbo",
        "source": "hf_hub",
        "hf_repo_id": "Tongyi-MAI/Z-Image-Turbo",
        "quantized_hf_repo_id": "unsloth/Z-Image-Turbo-FP8",
        "quantized_repo_ids": {
            "fp8": "unsloth/Z-Image-Turbo-FP8",
            "bfloat16": "Tongyi-MAI/Z-Image-Turbo",
        },
        "architecture": "ZImagePipeline",
        "model_type": "diffusion_image",
        "template_family": "image_generation",
        "preferred_gpu": "T4",
        "min_gpu_tier": "T4",
        "recommended_gpu_tier": "T4",
        "supported_gpus": ["T4", "L4", "A100", "A100-80GB", "H100", "G4"],
        "compatible_gpus": ["T4", "L4", "A100", "A100-80GB", "H100", "G4"],
        "compatible_gpu_tiers": ["T4", "L4", "A100"],
        "min_vram_gb": 12.0,
        "stop_token_ids": [],
        "default_precision_by_gpu": {"T4": "fp8", "L4": "fp8", "A100": "bfloat16", "A100-80GB": "bfloat16", "H100": "bfloat16", "G4": "bfloat16"},
        "precision_by_gpu": {"T4": "fp8", "L4": "fp8", "A100": "bfloat16", "A100-80GB": "bfloat16", "H100": "bfloat16", "G4": "bfloat16"},
        "max_model_len": 512,
        "max_num_seqs": 1,
        "storage_uri": None,
        "modality": "image",
        "description": "Optional fast auxiliary image generation model (Z-Image-Turbo).",
    },
    "qwen4-35b-official": {
        "alias": "qwen4-35b-official",
        "family": "qwen",
        "total_params_b": 35.0,
        "active_params_b": 3.8,
        "is_moe": True,
        "source": "hf_hub",
        "hf_repo_id": "Qwen/Qwen4-35B-A3B-FP8",
        "base_hf_repo_id": "Qwen/Qwen4-35B-A3B",
        "fallback_hf_repo_id": "Qwen/Qwen4-35B-A3B-FP8",
        "quantized_hf_repo_id": "Qwen/Qwen4-35B-A3B-FP8",
        "quantized_repo_ids": {
            "FP8": "Qwen/Qwen4-35B-A3B-FP8",
            "fp8": "Qwen/Qwen4-35B-A3B-FP8",
            "BF16": "Qwen/Qwen4-35B-A3B",
            "bfloat16": "Qwen/Qwen4-35B-A3B",
        },
        "precision_variants": _VARIANTS_QWEN4_OFFICIAL,
        "gguf_artifacts": [],
        "strict_precision_variants": True,
        "cuda_only": True,
        "is_qwen4_family": True,
        "requires_qwen4_vllm": True,
        "ple_offload": True,
        "trust_remote_code": True,
        "supports_vision": True,
        "vision_capable": True,
        "has_mtp": True,
        "weights_gb": 35.27,
        "gpu_weights_gib": 35.27,
        "ple_host_ram_gib": 19.07,
        "ple_host_ram_gb": 19.07,
        "vision_weights_gib": 0.83,
        "mtp_weights_gib": 0.85,
        "disk_gib": 56.03,
        "supported_hardware_tiers": ["G4", "H100", "A100-80GB"],
        "architecture": "Qwen4MoeForConditionalGeneration",
        "model_type": "qwen4_moe",
        "template_family": "qwen3_chatml",
        "preferred_gpu": "H100",
        "min_gpu_tier": "A100-80GB",
        "recommended_gpu_tier": "H100",
        "supported_gpus": ["G4", "H100", "A100-80GB"],
        "compatible_gpus": ["G4", "H100", "A100-80GB"],
        "compatible_gpu_tiers": ["A100-80GB", "H100", "G4"],
        "stop_token_ids": [248046, 248044],
        "default_precision_by_gpu": {
            "G4": "FP8",
            "H100": "FP8",
            "A100-80GB": "FP8",
        },
        "precision_by_gpu": {
            "G4": "FP8",
            "H100": "FP8",
            "A100-80GB": "FP8",
        },
        "native_max_position_embeddings": 1048576,
        "max_model_len": 1048576,
        "max_output_tokens": 8192,
        "modality": "text",
        "storage_uri": None,
        "description": "Official Qwen4-35B-A3B MoE (1M native context, 3.8B active; 35.3 GiB GPU / 19.1 GiB PLE in FP8 on A100-80GB/H100/G4; 65.3 GiB BF16 on G4).",
    },
    "qwen4-cyberfrost-35b": {
        "alias": "qwen4-cyberfrost-35b",
        "family": "qwen",
        "total_params_b": 35.0,
        "active_params_b": 3.8,
        "is_moe": True,
        "source": "hf_hub",
        "hf_repo_id": "Blackfrost-AI/Cyber-Frost-35B-FP8",
        "base_hf_repo_id": "Blackfrost-AI/Cyber-Frost-35B",
        "fallback_hf_repo_id": "Blackfrost-AI/Cyber-Frost-35B-FP8",
        "quantized_hf_repo_id": "Blackfrost-AI/Cyber-Frost-35B-FP8",
        "quantized_repo_ids": {
            "FP8": "Blackfrost-AI/Cyber-Frost-35B-FP8",
            "fp8": "Blackfrost-AI/Cyber-Frost-35B-FP8",
            "NVFP4": "Blackfrost-AI/Cyber-Frost-35B-NVFP4",
            "nvfp4": "Blackfrost-AI/Cyber-Frost-35B-NVFP4",
            "BF16": "Blackfrost-AI/Cyber-Frost-35B",
            "bfloat16": "Blackfrost-AI/Cyber-Frost-35B",
        },
        "precision_variants": _VARIANTS_QWEN4_CYBERFROST,
        "gguf_artifacts": _GGUF_QWEN4_CYBERFROST,
        "strict_precision_variants": True,
        "cuda_only": True,
        "is_qwen4_family": True,
        "requires_qwen4_vllm": True,
        "ple_offload": True,
        "trust_remote_code": True,
        "supports_vision": True,
        "vision_capable": True,
        "has_mtp": True,
        "weights_gb": 35.27,
        "gpu_weights_gib": 35.27,
        "ple_host_ram_gib": 19.07,
        "ple_host_ram_gb": 19.07,
        "vision_weights_gib": 0.83,
        "mtp_weights_gib": 1.60,
        "disk_gib": 56.78,
        "supported_hardware_tiers": ["G4", "H100", "A100-80GB", "A100"],
        "architecture": "Qwen4MoeForConditionalGeneration",
        "model_type": "qwen4_moe",
        "template_family": "qwen3_chatml",
        "preferred_gpu": "H100",
        "min_gpu_tier": "A100",
        "recommended_gpu_tier": "H100",
        "supported_gpus": ["G4", "H100", "A100-80GB", "A100"],
        "compatible_gpus": ["G4", "H100", "A100-80GB", "A100"],
        "compatible_gpu_tiers": ["A100", "A100-80GB", "H100", "G4"],
        "stop_token_ids": [248046, 248044],
        "default_precision_by_gpu": {
            "G4": "FP8",
            "H100": "FP8",
            "A100-80GB": "FP8",
            "A100": "NVFP4",
        },
        "precision_by_gpu": {
            "G4": "FP8",
            "H100": "FP8",
            "A100-80GB": "FP8",
            "A100": "NVFP4",
        },
        "native_max_position_embeddings": 1048576,
        "max_model_len": 1048576,
        "max_output_tokens": 8192,
        "modality": "text",
        "storage_uri": None,
        "description": "Blackfrost-AI Cyber-Frost-35B Qwen4 MoE (1M context; 22.1 GiB NVFP4 on A100-40GB+; 35.3 GiB FP8 & 65.3 GiB BF16 on A100-80GB/H100/G4; 31.2 GiB Q4_K_M GGUF).",
    },
    "qwen4-obliteratus-35b": {
        "alias": "qwen4-obliteratus-35b",
        "family": "qwen",
        "total_params_b": 35.0,
        "active_params_b": 3.8,
        "is_moe": True,
        "source": "hf_hub",
        "hf_repo_id": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
        "base_hf_repo_id": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
        "fallback_hf_repo_id": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
        "quantized_hf_repo_id": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
        "quantized_repo_ids": {
            "BF16": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
            "bfloat16": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
            "MXFP4_ONLINE": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
        },
        "precision_variants": _VARIANTS_QWEN4_OBLITERATUS,
        "gguf_artifacts": _GGUF_QWEN4_OBLITERATUS,
        "strict_precision_variants": True,
        "cuda_only": True,
        "is_qwen4_family": True,
        "requires_qwen4_vllm": True,
        "ple_offload": True,
        "trust_remote_code": True,
        "supports_vision": True,
        "vision_capable": True,
        "has_mtp": True,
        "weights_gb": 65.26,
        "gpu_weights_gib": 65.26,
        "ple_host_ram_gib": 38.15,
        "ple_host_ram_gb": 38.15,
        "vision_weights_gib": 0.83,
        "mtp_weights_gib": 1.60,
        "disk_gib": 105.84,
        "supported_hardware_tiers": ["G4", "H100", "A100-80GB", "A100"],
        "architecture": "Qwen4MoeForConditionalGeneration",
        "model_type": "qwen4_moe",
        "template_family": "qwen3_chatml",
        "preferred_gpu": "G4",
        "min_gpu_tier": "A100",
        "recommended_gpu_tier": "G4",
        "supported_gpus": ["G4", "H100", "A100-80GB", "A100"],
        "compatible_gpus": ["G4", "H100", "A100-80GB", "A100"],
        "compatible_gpu_tiers": ["A100", "A100-80GB", "H100", "G4"],
        "stop_token_ids": [248046, 248044],
        "default_precision_by_gpu": {
            "G4": "BF16",
            "H100": "BF16",
            "A100-80GB": "BF16",
            "A100": "MXFP4_ONLINE",
        },
        "precision_by_gpu": {
            "G4": "BF16",
            "H100": "BF16",
            "A100-80GB": "BF16",
            "A100": "MXFP4_ONLINE",
        },
        "native_max_position_embeddings": 1048576,
        "max_model_len": 1048576,
        "max_output_tokens": 8192,
        "modality": "text",
        "storage_uri": None,
        "description": "OBLITERATUS Qwen4-35B-A3B MoE (1M context; 65.3 GiB BF16 / 38.1 GiB PLE on A100-80GB/H100/G4; 30.6 GiB Q4_K_M GGUF via llama.cpp or MXFP4_ONLINE on A100-40GB).",
    },
}

for _cat_alias, _cat_entry in BUILTIN_MODEL_CATALOG.items():
    _vis_cap = bool(
        _cat_alias in VISION_CAPABLE_MODEL_ALIASES
        and _cat_entry.get("modality") != "image"
        and _cat_entry.get("model_type") != "diffusion_image"
    )
    _cat_entry.setdefault("supports_vision", _vis_cap)
    _cat_entry.setdefault("vision_capable", _vis_cap)

ALL_MODEL_CATALOG: Dict[str, Dict[str, Any]] = BUILTIN_MODEL_CATALOG

HARDWARE_STACK_PRESETS: Dict[str, Dict[str, Any]] = {
    "G4": {
        "tier": "G4",
        "default_solo": {"alias": "qwen-35b-moe", "precision": "BF16"},
        "default_stack": "premium",
        "solo_options": [
            {"alias": "qwen3.8-27b", "precision": "BF16"},
            {"alias": "qwen-35b-moe", "precision": "BF16"},
            {"alias": "r1-32b", "precision": "BF16"},
            {"alias": "qwen-30b-moe", "precision": "BF16"},
            {"alias": "qwen-coder-30b-moe", "precision": "BF16"},
            {"alias": "qwen-27b", "precision": "BF16"},
            {"alias": "qwen-122b-moe", "precision": "Q4"},
            {"alias": "qwen4-35b-official", "precision": "FP8"},
            {"alias": "qwen4-cyberfrost-35b", "precision": "FP8"},
            {"alias": "qwen4-obliteratus-35b", "precision": "BF16"},
        ],
        "presets": {
            "premium": {
                "preset_id": "premium",
                "label": "Premium Stack (x=3)",
                "description": "Qwen3.5/3.6-35B-A3B (FP8) + Qwen3-Coder-30B-A3B (FP8) + DeepSeek-R1-Distill-Qwen-14B (Q4)",
                "models": [
                    {"alias": "qwen-35b-moe", "precision": "FP8", "role": "planner"},
                    {"alias": "qwen-coder-30b-moe", "precision": "FP8", "role": "coder"},
                    {"alias": "r1-14b", "precision": "Q4", "role": "reasoner"},
                ],
            },
            "heavy-agent": {
                "preset_id": "heavy-agent",
                "label": "Heavy Agent Stack (x=3)",
                "description": "Qwen3.5/3.6-35B-A3B (Q4) + Qwen3-30B-A3B (Q4) + DeepSeek-V2-Lite (BF16)",
                "models": [
                    {"alias": "qwen-35b-moe", "precision": "Q4", "role": "planner"},
                    {"alias": "qwen-30b-moe", "precision": "Q4", "role": "executor"},
                    {"alias": "deepseek-v2-lite", "precision": "BF16", "role": "router"},
                ],
            },
        },
    },
    "H100": {
        "tier": "H100",
        "default_solo": {"alias": "qwen-35b-moe", "precision": "BF16"},
        "default_stack": "best-balanced",
        "solo_options": [
            {"alias": "qwen3.8-27b", "precision": "BF16"},
            {"alias": "qwen-35b-moe", "precision": "BF16"},
            {"alias": "qwen-30b-moe", "precision": "BF16"},
            {"alias": "qwen-coder-30b-moe", "precision": "BF16"},
            {"alias": "qwen-27b", "precision": "BF16"},
            {"alias": "r1-32b", "precision": "BF16"},
            {"alias": "qwen-122b-moe", "precision": "Q4"},
            {"alias": "qwen4-35b-official", "precision": "FP8"},
            {"alias": "qwen4-cyberfrost-35b", "precision": "FP8"},
            {"alias": "qwen4-obliteratus-35b", "precision": "BF16"},
        ],
        "presets": {
            "best-balanced": {
                "preset_id": "best-balanced",
                "label": "Best Balanced Stack (x=3)",
                "description": "Qwen3.5/3.6-35B-A3B (Q4) + Qwen3-Coder-30B-A3B (Q4) + DeepSeek-R1-Distill-Qwen-7B (BF16)",
                "models": [
                    {"alias": "qwen-35b-moe", "precision": "Q4", "role": "planner"},
                    {"alias": "qwen-coder-30b-moe", "precision": "Q4", "role": "coder"},
                    {"alias": "r1-7b", "precision": "BF16", "role": "verifier"},
                ],
            },
            "max-quality": {
                "preset_id": "max-quality",
                "label": "Max Quality Stack (x=2)",
                "description": "Qwen3.5/3.6-35B-A3B (FP8) + DeepSeek-R1-Distill-Qwen-32B (Q4)",
                "models": [
                    {"alias": "qwen-35b-moe", "precision": "FP8", "role": "primary"},
                    {"alias": "r1-32b", "precision": "Q4", "role": "reasoner"},
                ],
            },
            "speed-stack": {
                "preset_id": "speed-stack",
                "label": "Speed Stack (x=3)",
                "description": "Qwen3-30B-A3B (Q4) + DeepSeek-V2-Lite (Q4) + Qwen3.5-9B (BF16)",
                "models": [
                    {"alias": "qwen-30b-moe", "precision": "Q4", "role": "executor"},
                    {"alias": "deepseek-v2-lite", "precision": "Q4", "role": "router"},
                    {"alias": "qwen-9b", "precision": "BF16", "role": "fast-coder"},
                ],
            },
        },
    },
    "A100-80GB": {
        "tier": "A100-80GB",
        "default_solo": {"alias": "qwen-35b-moe", "precision": "BF16"},
        "default_stack": "best-balanced",
        "solo_options": [
            {"alias": "qwen3.8-27b", "precision": "BF16"},
            {"alias": "qwen-35b-moe", "precision": "BF16"},
            {"alias": "qwen-30b-moe", "precision": "BF16"},
            {"alias": "qwen-coder-30b-moe", "precision": "BF16"},
            {"alias": "qwen-27b", "precision": "BF16"},
            {"alias": "r1-32b", "precision": "BF16"},
            {"alias": "qwen-122b-moe", "precision": "Q4"},
            {"alias": "qwen4-35b-official", "precision": "FP8"},
            {"alias": "qwen4-cyberfrost-35b", "precision": "FP8"},
            {"alias": "qwen4-obliteratus-35b", "precision": "BF16"},
        ],
        "presets": {
            "best-balanced": {
                "preset_id": "best-balanced",
                "label": "Best Balanced Stack (x=3)",
                "description": "Qwen3.5/3.6-35B-A3B (Q4) + Qwen3-Coder-30B-A3B (Q4) + DeepSeek-R1-Distill-Qwen-7B (BF16)",
                "models": [
                    {"alias": "qwen-35b-moe", "precision": "Q4", "role": "planner"},
                    {"alias": "qwen-coder-30b-moe", "precision": "Q4", "role": "coder"},
                    {"alias": "r1-7b", "precision": "BF16", "role": "verifier"},
                ],
            },
            "max-quality": {
                "preset_id": "max-quality",
                "label": "Max Quality Stack (x=2)",
                "description": "Qwen3.5/3.6-35B-A3B (FP8) + DeepSeek-R1-Distill-Qwen-32B (Q4)",
                "models": [
                    {"alias": "qwen-35b-moe", "precision": "FP8", "role": "primary"},
                    {"alias": "r1-32b", "precision": "Q4", "role": "reasoner"},
                ],
            },
            "speed-stack": {
                "preset_id": "speed-stack",
                "label": "Speed Stack (x=3)",
                "description": "Qwen3-30B-A3B (Q4) + DeepSeek-V2-Lite (Q4) + Qwen3.5-9B (BF16)",
                "models": [
                    {"alias": "qwen-30b-moe", "precision": "Q4", "role": "executor"},
                    {"alias": "deepseek-v2-lite", "precision": "Q4", "role": "router"},
                    {"alias": "qwen-9b", "precision": "BF16", "role": "fast-coder"},
                ],
            },
        },
    },
    "A100": {
        "tier": "A100",
        "default_solo": {"alias": "qwen-30b-moe", "precision": "Q4"},
        "default_stack": "recommended",
        "solo_options": [
            {"alias": "qwen3.8-27b", "precision": "Q4"},
            {"alias": "qwen-30b-moe", "precision": "Q4"},
            {"alias": "qwen-35b-moe", "precision": "Q4"},
            {"alias": "qwen-coder-30b-moe", "precision": "Q4"},
            {"alias": "qwen-27b", "precision": "Q4"},
            {"alias": "r1-32b", "precision": "Q4"},
            {"alias": "qwen-14b", "precision": "FP8"},
            {"alias": "qwen4-cyberfrost-35b", "precision": "NVFP4"},
        ],
        "presets": {
            "recommended": {
                "preset_id": "recommended",
                "label": "Recommended Stack (x=2)",
                "description": "Qwen3-30B-A3B (Q4) + DeepSeek-R1-Distill-Qwen-14B (Q4)",
                "models": [
                    {"alias": "qwen-30b-moe", "precision": "Q4", "role": "primary"},
                    {"alias": "r1-14b", "precision": "Q4", "role": "reasoner"},
                ],
            },
            "alternative": {
                "preset_id": "alternative",
                "label": "Alternative Stack (x=2)",
                "description": "Qwen3.5/3.6-27B (Q4) + DeepSeek-V2-Lite (Q4)",
                "models": [
                    {"alias": "qwen-27b", "precision": "Q4", "role": "primary"},
                    {"alias": "deepseek-v2-lite", "precision": "Q4", "role": "router"},
                ],
            },
            "light": {
                "preset_id": "light",
                "label": "Light Stack (x=3)",
                "description": "Qwen3-14B (FP8) + Qwen3.5-9B (Q4) + DeepSeek-R1-Distill-Qwen-7B (Q4)",
                "models": [
                    {"alias": "qwen-14b", "precision": "FP8", "role": "coder"},
                    {"alias": "qwen-9b", "precision": "Q4", "role": "executor"},
                    {"alias": "r1-7b", "precision": "Q4", "role": "verifier"},
                ],
            },
        },
    },
    "v6e-1": {
        "tier": "v6e-1",
        "default_solo": {"alias": "qwen-30b-moe", "precision": "Q4"},
        "default_stack": "recommended",
        "solo_options": [
            {"alias": "qwen3.8-27b", "precision": "Q4"},
            {"alias": "qwen-30b-moe", "precision": "Q4"},
            {"alias": "qwen-35b-moe", "precision": "Q4"},
            {"alias": "qwen-coder-30b-moe", "precision": "Q4"},
            {"alias": "qwen-27b", "precision": "Q4"},
            {"alias": "r1-32b", "precision": "Q4"},
            {"alias": "qwen-14b", "precision": "FP8"},
        ],
        "presets": {
            "recommended": {
                "preset_id": "recommended",
                "label": "Recommended TPU Stack (x=2)",
                "description": "Qwen3-30B-A3B (Q4) + DeepSeek-R1-Distill-Qwen-7B (Q4)",
                "models": [
                    {"alias": "qwen-30b-moe", "precision": "Q4", "role": "primary"},
                    {"alias": "r1-7b", "precision": "Q4", "role": "reasoner"},
                ],
            },
            "balanced": {
                "preset_id": "balanced",
                "label": "Balanced TPU Stack (x=2)",
                "description": "Qwen3.5/3.6-27B (Q4) + DeepSeek-V2-Lite (Q4)",
                "models": [
                    {"alias": "qwen-27b", "precision": "Q4", "role": "primary"},
                    {"alias": "deepseek-v2-lite", "precision": "Q4", "role": "router"},
                ],
            },
            "multi": {
                "preset_id": "multi",
                "label": "Multi TPU Stack (x=3)",
                "description": "Qwen3-14B (Q4) + DeepSeek-R1-Distill-Qwen-14B (Q4) + Qwen3-4B (Q4)",
                "models": [
                    {"alias": "qwen-14b", "precision": "Q4", "role": "coder"},
                    {"alias": "r1-14b", "precision": "Q4", "role": "reasoner"},
                    {"alias": "qwen-4b", "precision": "Q4", "role": "router"},
                ],
            },
        },
    },
    "L4": {
        "tier": "L4",
        "default_solo": {"alias": "qwen-30b-moe", "precision": "Q4"},
        "default_stack": "recommended",
        "solo_options": [
            {"alias": "qwen-30b-moe", "precision": "Q4"},
            {"alias": "qwen-coder-30b-moe", "precision": "Q4"},
            {"alias": "qwen-35b-moe", "precision": "Q4"},
            {"alias": "qwen-14b", "precision": "FP8"},
            {"alias": "r1-14b", "precision": "Q4"},
        ],
        "presets": {
            "recommended": {
                "preset_id": "recommended",
                "label": "Recommended Stack (x=2)",
                "description": "Qwen3-14B (Q4) + DeepSeek-R1-Distill-Qwen-7B (Q4)",
                "models": [
                    {"alias": "qwen-14b", "precision": "Q4", "role": "coder"},
                    {"alias": "r1-7b", "precision": "Q4", "role": "reasoner"},
                ],
            },
            "light-multi": {
                "preset_id": "light-multi",
                "label": "Light Multi Stack (x=3)",
                "description": "Qwen3.5-9B (Q4) + DeepSeek-V2-Lite (Q4) + Qwen3-4B (Q4)",
                "models": [
                    {"alias": "qwen-9b", "precision": "Q4", "role": "coder"},
                    {"alias": "deepseek-v2-lite", "precision": "Q4", "role": "executor"},
                    {"alias": "qwen-4b", "precision": "Q4", "role": "router"},
                ],
            },
        },
    },
    "T4": {
        "tier": "T4",
        "default_solo": {"alias": "qwen-9b", "precision": "Q4"},
        "default_stack": "recommended-pair",
        "solo_options": [
            {"alias": "qwen-9b", "precision": "Q4"},
            {"alias": "qwen-14b", "precision": "Q4"},
            {"alias": "r1-14b", "precision": "Q4"},
            {"alias": "qwen-8b", "precision": "Q4"},
            {"alias": "r1-7b", "precision": "Q4"},
            {"alias": "deepseek-v2-lite", "precision": "Q4"},
            {"alias": "qwen-4b", "precision": "Q4"},
        ],
        "presets": {
            "recommended-pair": {
                "preset_id": "recommended-pair",
                "label": "Recommended Pair (x=2)",
                "description": "Qwen3.5-9B (Q4) + DeepSeek-R1-Distill-Qwen-7B (Q4)",
                "models": [
                    {"alias": "qwen-9b", "precision": "Q4", "role": "coder"},
                    {"alias": "r1-7b", "precision": "Q4", "role": "reasoner"},
                ],
            },
            "coder-pair": {
                "preset_id": "coder-pair",
                "label": "Coder Pair (x=2)",
                "description": "Qwen3-14B (Q4) + Qwen3-4B (Q4)",
                "models": [
                    {"alias": "qwen-14b", "precision": "Q4", "role": "coder"},
                    {"alias": "qwen-4b", "precision": "Q4", "role": "router"},
                ],
            },
            "deepseek-pair": {
                "preset_id": "deepseek-pair",
                "label": "DeepSeek Pair (x=2)",
                "description": "DeepSeek-V2-Lite (Q4) + Qwen3-4B (Q4)",
                "models": [
                    {"alias": "deepseek-v2-lite", "precision": "Q4", "role": "executor"},
                    {"alias": "qwen-4b", "precision": "Q4", "role": "router"},
                ],
            },
            "light-multi": {
                "preset_id": "light-multi",
                "label": "Light Multi Stack (x=3)",
                "description": "Qwen3.5-9B (Q4) + DeepSeek-R1-Distill-Qwen-7B (Q4) + Qwen3-4B (Q4)",
                "models": [
                    {"alias": "qwen-9b", "precision": "Q4", "role": "coder"},
                    {"alias": "r1-7b", "precision": "Q4", "role": "reasoner"},
                    {"alias": "qwen-4b", "precision": "Q4", "role": "router"},
                ],
            },
        },
    },
    "v5e-1": {
        "tier": "v5e-1",
        "default_solo": {"alias": "qwen-9b", "precision": "Q4"},
        "default_stack": "recommended-pair",
        "solo_options": [
            {"alias": "qwen-9b", "precision": "Q4"},
            {"alias": "qwen-14b", "precision": "Q4"},
            {"alias": "r1-14b", "precision": "Q4"},
            {"alias": "qwen-8b", "precision": "Q4"},
            {"alias": "r1-7b", "precision": "Q4"},
            {"alias": "deepseek-v2-lite", "precision": "Q4"},
            {"alias": "qwen-4b", "precision": "Q4"},
        ],
        "presets": {
            "recommended-pair": {
                "preset_id": "recommended-pair",
                "label": "Recommended TPU Pair (x=2)",
                "description": "Qwen3.5-9B (Q4) + DeepSeek-R1-Distill-Qwen-7B (Q4)",
                "models": [
                    {"alias": "qwen-9b", "precision": "Q4", "role": "coder"},
                    {"alias": "r1-7b", "precision": "Q4", "role": "reasoner"},
                ],
            },
            "coder-pair": {
                "preset_id": "coder-pair",
                "label": "Coder TPU Pair (x=2)",
                "description": "Qwen3-14B (Q4) + Qwen3-4B (Q4)",
                "models": [
                    {"alias": "qwen-14b", "precision": "Q4", "role": "coder"},
                    {"alias": "qwen-4b", "precision": "Q4", "role": "router"},
                ],
            },
            "deepseek-pair": {
                "preset_id": "deepseek-pair",
                "label": "DeepSeek TPU Pair (x=2)",
                "description": "DeepSeek-V2-Lite (Q4) + Qwen3-4B (Q4)",
                "models": [
                    {"alias": "deepseek-v2-lite", "precision": "Q4", "role": "executor"},
                    {"alias": "qwen-4b", "precision": "Q4", "role": "router"},
                ],
            },
            "light-multi": {
                "preset_id": "light-multi",
                "label": "Light Multi TPU Stack (x=3)",
                "description": "Qwen3.5-9B (Q4) + DeepSeek-R1-Distill-Qwen-7B (Q4) + Qwen3-4B (Q4)",
                "models": [
                    {"alias": "qwen-9b", "precision": "Q4", "role": "coder"},
                    {"alias": "r1-7b", "precision": "Q4", "role": "reasoner"},
                    {"alias": "qwen-4b", "precision": "Q4", "role": "router"},
                ],
            },
        },
    },
}

# Bundled empirical metadata snapshots for offline <1ms protocol introspection (FR-3.3, AC-6)
BUNDLED_MODEL_METADATA: Dict[str, Dict[str, Any]] = {
    "Qwen/Qwen3.5-9B": {
        "tokenizer_config": {
            "tokenizer_class": "Qwen2Tokenizer",
            "bos_token": None,
            "eos_token": "<|im_end|>",
            "pad_token": "<|endoftext|>",
            "chat_template": QWEN35_CHAT_TEMPLATE_JINJA,
        },
        "model_config": {
            "architectures": ["Qwen3_5ForConditionalGeneration"],
            "model_type": "qwen3_5",
            "vocab_size": 248320,
            "eos_token_id": 248046,
            "pad_token_id": 248044,
            "num_hidden_layers": 32,
            "num_attention_heads": 16,
            "num_key_value_heads": 4,
            "head_dim": 256,
            "full_attn_layers": 8,
            "linear_attn_layers": 24,
            "linear_num_key_heads": 16,
            "linear_num_value_heads": 32,
            "linear_key_head_dim": 128,
            "linear_value_head_dim": 128,
            "linear_conv_kernel_dim": 4,
            "mtp_num_hidden_layers": 1,
        },
        "generation_config": {
            "bos_token_id": 248044,
            "eos_token_id": [248046, 248044],
            "pad_token_id": 248044,
            "do_sample": True,
            "temperature": 0.6,
            "top_p": 0.95,
            "top_k": 20,
        },
    },
    "Qwen/Qwen3.5-27B": {
        "tokenizer_config": {
            "tokenizer_class": "Qwen2Tokenizer",
            "bos_token": None,
            "eos_token": "<|im_end|>",
            "pad_token": "<|endoftext|>",
            "chat_template": QWEN35_CHAT_TEMPLATE_JINJA,
        },
        "model_config": {
            "architectures": ["Qwen3_5ForConditionalGeneration"],
            "model_type": "qwen3_5",
            "vocab_size": 248320,
            "eos_token_id": 248046,
            "pad_token_id": 248044,
            "num_hidden_layers": 64,
            "num_attention_heads": 24,
            "num_key_value_heads": 4,
            "head_dim": 256,
            "full_attn_layers": 16,
            "linear_attn_layers": 48,
            "linear_num_key_heads": 16,
            "linear_num_value_heads": 48,
            "linear_key_head_dim": 128,
            "linear_value_head_dim": 128,
            "linear_conv_kernel_dim": 4,
            "mtp_num_hidden_layers": 1,
        },
        "generation_config": {
            "bos_token_id": 248044,
            "eos_token_id": [248046, 248044],
            "pad_token_id": 248044,
            "do_sample": True,
            "temperature": 0.6,
            "top_p": 0.95,
            "top_k": 20,
        },
    },
    "Qwen/Qwen3.6-27B": {
        "tokenizer_config": {
            "tokenizer_class": "Qwen2Tokenizer",
            "bos_token": None,
            "eos_token": "<|im_end|>",
            "pad_token": "<|endoftext|>",
            "chat_template": QWEN35_CHAT_TEMPLATE_JINJA,
        },
        "model_config": {
            "architectures": ["Qwen3_5ForConditionalGeneration"],
            "model_type": "qwen3_5",
            "vocab_size": 248320,
            "eos_token_id": 248046,
            "pad_token_id": 248044,
            "num_hidden_layers": 64,
            "num_attention_heads": 24,
            "num_key_value_heads": 4,
            "head_dim": 256,
            "full_attn_layers": 16,
            "linear_attn_layers": 48,
            "linear_num_key_heads": 16,
            "linear_num_value_heads": 48,
            "linear_key_head_dim": 128,
            "linear_value_head_dim": 128,
            "linear_conv_kernel_dim": 4,
            "mtp_num_hidden_layers": 1,
        },
        "generation_config": {
            "bos_token_id": 248044,
            "eos_token_id": [248046, 248044],
            "pad_token_id": 248044,
            "do_sample": True,
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
        },
    },
    "Qwen/Qwen3.8-27B": {
        "tokenizer_config": {
            "tokenizer_class": "Qwen2Tokenizer",
            "bos_token": None,
            "eos_token": "<|im_end|>",
            "pad_token": "<|endoftext|>",
            "chat_template": QWEN35_CHAT_TEMPLATE_JINJA,
        },
        "model_config": {
            "architectures": ["Qwen3_5ForConditionalGeneration"],
            "model_type": "qwen3_5",
            "vocab_size": 248320,
            "eos_token_id": 248046,
            "pad_token_id": 248044,
            "num_hidden_layers": 64,
            "num_attention_heads": 24,
            "num_key_value_heads": 4,
            "head_dim": 256,
            "full_attn_layers": 16,
            "linear_attn_layers": 48,
            "linear_num_key_heads": 16,
            "linear_num_value_heads": 48,
            "linear_key_head_dim": 128,
            "linear_value_head_dim": 128,
            "linear_conv_kernel_dim": 4,
            "mtp_num_hidden_layers": 1,
        },
        "generation_config": {
            "bos_token_id": 248044,
            "eos_token_id": [248046, 248044],
            "pad_token_id": 248044,
            "do_sample": True,
            "temperature": 0.6,
            "top_p": 0.95,
            "top_k": 20,
        },
    },
    "Qwen/Qwen3.5-35B-A3B": {
        "tokenizer_config": {
            "tokenizer_class": "Qwen2Tokenizer",
            "bos_token": None,
            "eos_token": "<|im_end|>",
            "pad_token": "<|endoftext|>",
            "chat_template": QWEN35_CHAT_TEMPLATE_JINJA,
        },
        "model_config": {
            "architectures": ["Qwen3_5MoeForConditionalGeneration"],
            "model_type": "qwen3_5_moe",
            "vocab_size": 248320,
            "eos_token_id": 248046,
            "pad_token_id": 248044,
            "num_hidden_layers": 40,
            "num_attention_heads": 16,
            "num_key_value_heads": 2,
            "head_dim": 256,
            "full_attn_layers": 10,
            "linear_attn_layers": 30,
            "linear_num_key_heads": 16,
            "linear_num_value_heads": 32,
            "linear_key_head_dim": 128,
            "linear_value_head_dim": 128,
            "linear_conv_kernel_dim": 4,
            "mtp_num_hidden_layers": 1,
        },
        "generation_config": {
            "bos_token_id": 248044,
            "eos_token_id": [248046, 248044],
            "pad_token_id": 248044,
            "do_sample": True,
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
        },
    },
    "Qwen/Qwen3.6-35B-A3B": {
        "tokenizer_config": {
            "tokenizer_class": "Qwen2Tokenizer",
            "bos_token": None,
            "eos_token": "<|im_end|>",
            "pad_token": "<|endoftext|>",
            "chat_template": QWEN35_CHAT_TEMPLATE_JINJA,
        },
        "model_config": {
            "architectures": ["Qwen3_5MoeForConditionalGeneration"],
            "model_type": "qwen3_5_moe",
            "vocab_size": 248320,
            "eos_token_id": 248046,
            "pad_token_id": 248044,
            "num_hidden_layers": 40,
            "num_attention_heads": 16,
            "num_key_value_heads": 2,
            "head_dim": 256,
            "full_attn_layers": 10,
            "linear_attn_layers": 30,
            "linear_num_key_heads": 16,
            "linear_num_value_heads": 32,
            "linear_key_head_dim": 128,
            "linear_value_head_dim": 128,
            "linear_conv_kernel_dim": 4,
            "mtp_num_hidden_layers": 1,
        },
        "generation_config": {
            "bos_token_id": 248044,
            "eos_token_id": [248046, 248044],
            "pad_token_id": 248044,
            "do_sample": True,
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
        },
    },
    "deepseek-ai/DeepSeek-R1-Distill-Qwen-14B": {
        "tokenizer_config": {
            "tokenizer_class": "LlamaTokenizerFast",
            "bos_token": "<｜begin▁of▁sentence｜>",
            "eos_token": "<｜end▁of▁sentence｜>",
            "pad_token": "<｜end▁of▁sentence｜>",
            "chat_template": DEEPSEEK_R1_DISTILL_CHAT_TEMPLATE_JINJA,
        },
        "model_config": {
            "architectures": ["Qwen2ForCausalLM"],
            "model_type": "qwen2",
            "vocab_size": 152064,
            "bos_token_id": 151646,
            "eos_token_id": 151643,
            "num_hidden_layers": 48,
            "num_attention_heads": 40,
            "num_key_value_heads": 8,
            "head_dim": 128,
        },
        "generation_config": {
            "bos_token_id": 151646,
            "eos_token_id": 151643,
            "do_sample": True,
            "temperature": 0.6,
            "top_p": 0.95,
        },
    },
    "deepseek-ai/DeepSeek-R1-Distill-Qwen-32B": {
        "tokenizer_config": {
            "tokenizer_class": "LlamaTokenizerFast",
            "bos_token": "<｜begin▁of▁sentence｜>",
            "eos_token": "<｜end▁of▁sentence｜>",
            "pad_token": "<｜end▁of▁sentence｜>",
            "chat_template": DEEPSEEK_R1_DISTILL_CHAT_TEMPLATE_JINJA,
        },
        "model_config": {
            "architectures": ["Qwen2ForCausalLM"],
            "model_type": "qwen2",
            "vocab_size": 152064,
            "bos_token_id": 151646,
            "eos_token_id": 151643,
            "num_hidden_layers": 64,
            "num_attention_heads": 40,
            "num_key_value_heads": 8,
            "head_dim": 128,
        },
        "generation_config": {
            "bos_token_id": 151646,
            "eos_token_id": 151643,
            "do_sample": True,
            "temperature": 0.6,
            "top_p": 0.95,
        },
    },
    "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B": {
        "tokenizer_config": {
            "tokenizer_class": "LlamaTokenizerFast",
            "bos_token": "<｜begin▁of▁sentence｜>",
            "eos_token": "<｜end▁of▁sentence｜>",
            "pad_token": "<｜end▁of▁sentence｜>",
            "chat_template": DEEPSEEK_R1_DISTILL_CHAT_TEMPLATE_JINJA,
        },
        "model_config": {
            "architectures": ["Qwen2ForCausalLM"],
            "model_type": "qwen2",
            "vocab_size": 152064,
            "bos_token_id": 151646,
            "eos_token_id": 151643,
            "num_hidden_layers": 28,
            "num_attention_heads": 28,
            "num_key_value_heads": 4,
            "head_dim": 128,
        },
        "generation_config": {
            "bos_token_id": 151646,
            "eos_token_id": 151643,
            "do_sample": True,
            "temperature": 0.6,
            "top_p": 0.95,
        },
    },
    "Qwen/Qwen3-8B": {
        "tokenizer_config": {
            "tokenizer_class": "Qwen2Tokenizer",
            "bos_token": None,
            "eos_token": "<|im_end|>",
            "pad_token": "<|endoftext|>",
            "chat_template": QWEN35_CHAT_TEMPLATE_JINJA,
        },
        "model_config": {
            "architectures": ["Qwen3ForCausalLM"],
            "model_type": "qwen3",
            "vocab_size": 151936,
            "eos_token_id": [151645, 151643],
            "pad_token_id": 151643,
            "num_hidden_layers": 36,
            "num_attention_heads": 32,
            "num_key_value_heads": 8,
            "head_dim": 128,
        },
        "generation_config": {
            "bos_token_id": 151643,
            "eos_token_id": [151645, 151643],
            "pad_token_id": 151643,
            "do_sample": True,
            "temperature": 0.6,
            "top_p": 0.95,
            "top_k": 20,
        },
    },
    "Qwen/Qwen3-14B": {
        "tokenizer_config": {
            "tokenizer_class": "Qwen2Tokenizer",
            "bos_token": None,
            "eos_token": "<|im_end|>",
            "pad_token": "<|endoftext|>",
            "chat_template": QWEN35_CHAT_TEMPLATE_JINJA,
        },
        "model_config": {
            "architectures": ["Qwen3ForCausalLM"],
            "model_type": "qwen3",
            "vocab_size": 151936,
            "eos_token_id": [151645, 151643],
            "pad_token_id": 151643,
            "num_hidden_layers": 40,
            "num_attention_heads": 40,
            "num_key_value_heads": 8,
            "head_dim": 128,
        },
        "generation_config": {
            "bos_token_id": 151643,
            "eos_token_id": [151645, 151643],
            "pad_token_id": 151643,
            "do_sample": True,
            "temperature": 0.6,
            "top_p": 0.95,
            "top_k": 20,
        },
    },
    "Qwen/Qwen3-4B": {
        "tokenizer_config": {
            "tokenizer_class": "Qwen2Tokenizer",
            "bos_token": None,
            "eos_token": "<|im_end|>",
            "pad_token": "<|endoftext|>",
            "chat_template": QWEN35_CHAT_TEMPLATE_JINJA,
        },
        "model_config": {
            "architectures": ["Qwen3ForCausalLM"],
            "model_type": "qwen3",
            "vocab_size": 151936,
            "eos_token_id": [151645, 151643],
            "pad_token_id": 151643,
            "num_hidden_layers": 36,
            "num_attention_heads": 32,
            "num_key_value_heads": 8,
            "head_dim": 128,
        },
        "generation_config": {
            "bos_token_id": 151643,
            "eos_token_id": [151645, 151643],
            "pad_token_id": 151643,
            "do_sample": True,
            "temperature": 0.6,
            "top_p": 0.95,
            "top_k": 20,
        },
    },
    "Qwen/Qwen3-30B-A3B": {
        "tokenizer_config": {
            "tokenizer_class": "Qwen2Tokenizer",
            "bos_token": None,
            "eos_token": "<|im_end|>",
            "pad_token": "<|endoftext|>",
            "chat_template": QWEN35_CHAT_TEMPLATE_JINJA,
        },
        "model_config": {
            "architectures": ["Qwen3MoeForCausalLM"],
            "model_type": "qwen3_moe",
            "vocab_size": 151936,
            "eos_token_id": [151645, 151643],
            "pad_token_id": 151643,
            "num_hidden_layers": 48,
            "num_attention_heads": 32,
            "num_key_value_heads": 4,
            "head_dim": 128,
        },
        "generation_config": {
            "bos_token_id": 151643,
            "eos_token_id": [151645, 151643],
            "pad_token_id": 151643,
            "do_sample": True,
            "temperature": 0.6,
            "top_p": 0.95,
            "top_k": 20,
        },
    },
    "Qwen/Qwen3-Coder-30B-A3B-Instruct": {
        "tokenizer_config": {
            "tokenizer_class": "Qwen2Tokenizer",
            "bos_token": None,
            "eos_token": "<|im_end|>",
            "pad_token": "<|endoftext|>",
            "chat_template": QWEN35_CHAT_TEMPLATE_JINJA,
        },
        "model_config": {
            "architectures": ["Qwen3MoeForCausalLM"],
            "model_type": "qwen3_moe",
            "vocab_size": 151936,
            "eos_token_id": [151645, 151643],
            "pad_token_id": 151643,
            "num_hidden_layers": 48,
            "num_attention_heads": 32,
            "num_key_value_heads": 4,
            "head_dim": 128,
        },
        "generation_config": {
            "bos_token_id": 151643,
            "eos_token_id": [151645, 151643],
            "pad_token_id": 151643,
            "do_sample": True,
            "temperature": 0.6,
            "top_p": 0.95,
            "top_k": 20,
        },
    },
    "Qwen/Qwen3.5-122B-A10B": {
        "tokenizer_config": {
            "tokenizer_class": "Qwen2Tokenizer",
            "bos_token": None,
            "eos_token": "<|im_end|>",
            "pad_token": "<|endoftext|>",
            "chat_template": QWEN35_CHAT_TEMPLATE_JINJA,
        },
        "model_config": {
            "architectures": ["Qwen3_5MoeForConditionalGeneration"],
            "model_type": "qwen3_5_moe",
            "vocab_size": 248320,
            "eos_token_id": 248046,
            "pad_token_id": 248044,
            "num_hidden_layers": 48,
            "num_attention_heads": 32,
            "num_key_value_heads": 2,
            "head_dim": 256,
            "full_attn_layers": 12,
            "linear_attn_layers": 36,
            "linear_num_key_heads": 16,
            "linear_num_value_heads": 64,
            "linear_key_head_dim": 128,
            "linear_value_head_dim": 128,
            "linear_conv_kernel_dim": 4,
            "mtp_num_hidden_layers": 1,
        },
        "generation_config": {
            "bos_token_id": 248044,
            "eos_token_id": [248046, 248044],
            "pad_token_id": 248044,
            "do_sample": True,
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
        },
    },
    "Qwen/Qwen2.5-Coder-7B-Instruct": {
        "tokenizer_config": {
            "tokenizer_class": "Qwen2Tokenizer",
            "bos_token": None,
            "eos_token": "<|im_end|>",
            "pad_token": "<|endoftext|>",
        },
        "model_config": {
            "architectures": ["Qwen2ForCausalLM"],
            "model_type": "qwen2",
            "vocab_size": 152064,
            "eos_token_id": [151645, 151643],
            "pad_token_id": 151643,
        },
        "generation_config": {
            "bos_token_id": 151643,
            "eos_token_id": [151645, 151643],
            "pad_token_id": 151643,
            "do_sample": False,
            "temperature": 0.0,
        },
    },
    "Qwen/Qwen2.5-Coder-14B-Instruct": {
        "tokenizer_config": {
            "tokenizer_class": "Qwen2Tokenizer",
            "bos_token": None,
            "eos_token": "<|im_end|>",
            "pad_token": "<|endoftext|>",
        },
        "model_config": {
            "architectures": ["Qwen2ForCausalLM"],
            "model_type": "qwen2",
            "vocab_size": 152064,
            "eos_token_id": [151645, 151643],
            "pad_token_id": 151643,
        },
        "generation_config": {
            "bos_token_id": 151643,
            "eos_token_id": [151645, 151643],
            "pad_token_id": 151643,
            "do_sample": False,
            "temperature": 0.0,
        },
    },
    "deepseek-ai/DeepSeek-V2-Lite": {
        "tokenizer_config": {
            "tokenizer_class": "LlamaTokenizerFast",
            "bos_token": "<｜begin▁of▁sentence｜>",
            "eos_token": "<｜end▁of▁sentence｜>",
            "pad_token": "<｜end▁of▁sentence｜>",
            "chat_template": DEEPSEEK_V2_LITE_CHAT_TEMPLATE_JINJA,
        },
        "model_config": {
            "architectures": ["DeepseekV2ForCausalLM"],
            "model_type": "deepseek_v2",
            "vocab_size": 102400,
            "bos_token_id": 100000,
            "eos_token_id": 100001,
            "num_hidden_layers": 27,
            "num_attention_heads": 16,
            "num_key_value_heads": 16,
            "kv_lora_rank": 512,
            "qk_rope_head_dim": 64,
        },
        "generation_config": {
            "bos_token_id": 100000,
            "eos_token_id": 100001,
            "do_sample": True,
            "temperature": 0.6,
            "top_p": 0.95,
        },
    },
    "deepseek-ai/DeepSeek-V2-Lite-Chat": {
        "tokenizer_config": {
            "tokenizer_class": "LlamaTokenizerFast",
            "bos_token": "<｜begin▁of▁sentence｜>",
            "eos_token": "<｜end▁of▁sentence｜>",
            "pad_token": "<｜end▁of▁sentence｜>",
            "chat_template": DEEPSEEK_V2_LITE_CHAT_TEMPLATE_JINJA,
        },
        "model_config": {
            "architectures": ["DeepseekV2ForCausalLM"],
            "model_type": "deepseek_v2",
            "vocab_size": 102400,
            "bos_token_id": 100000,
            "eos_token_id": 100001,
            "num_hidden_layers": 27,
            "num_attention_heads": 16,
            "num_key_value_heads": 16,
            "kv_lora_rank": 512,
            "qk_rope_head_dim": 64,
        },
        "generation_config": {
            "bos_token_id": 100000,
            "eos_token_id": 100001,
            "do_sample": True,
            "temperature": 0.6,
            "top_p": 0.95,
        },
    },
    "black-forest-labs/FLUX.2-klein-base-4B": {
        "tokenizer_config": {},
        "model_config": {
            "_class_name": "FluxPipeline",
            "architectures": ["FluxPipeline"],
            "model_type": "diffusion_image",
            "modality": "image",
        },
        "generation_config": {},
    },
    "black-forest-labs/FLUX.2-klein-9B": {
        "tokenizer_config": {},
        "model_config": {
            "_class_name": "FluxPipeline",
            "architectures": ["FluxPipeline"],
            "model_type": "diffusion_image",
            "modality": "image",
        },
        "generation_config": {},
    },
    "Tongyi-MAI/Z-Image-Turbo": {
        "tokenizer_config": {},
        "model_config": {
            "_class_name": "ZImagePipeline",
            "architectures": ["ZImagePipeline"],
            "model_type": "diffusion_image",
            "modality": "image",
        },
        "generation_config": {},
    },
    "Qwen/Qwen4-35B-A3B": {
        "tokenizer_config": {
            "tokenizer_class": "Qwen4Tokenizer",
            "bos_token": None,
            "eos_token": "<|im_end|>",
            "pad_token": "<|endoftext|>",
            "chat_template": QWEN35_CHAT_TEMPLATE_JINJA,
        },
        "model_config": {
            "architectures": ["Qwen4MoeForConditionalGeneration"],
            "model_type": "qwen4_moe",
            "vocab_size": 248320,
            "eos_token_id": 248044,
            "bos_token_id": 248044,
            "pad_token_id": 248044,
            "max_position_embeddings": 1048576,
            "num_hidden_layers": 40,
            "num_attention_heads": 16,
            "num_key_value_heads": 2,
            "head_dim": 256,
            "full_attn_layers": 10,
            "linear_attn_layers": 30,
            "linear_num_key_heads": 16,
            "linear_num_value_heads": 32,
            "linear_key_head_dim": 128,
            "linear_value_head_dim": 128,
            "linear_conv_kernel_dim": 4,
            "indexer_compress_ratio": 4,
            "indexer_head_dim": 128,
            "indexer_kv_heads": 1,
            "indexer_n_heads": 4,
            "num_experts": 256,
            "num_experts_per_tok": 8,
            "ple_embed_dim": 2048,
            "mtp_num_hidden_layers": 1,
        },
        "generation_config": {
            "bos_token_id": 248044,
            "eos_token_id": [248046, 248044],
            "pad_token_id": 248044,
            "do_sample": True,
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
        },
    },
    "Blackfrost-AI/Cyber-Frost-35B": {
        "tokenizer_config": {
            "tokenizer_class": "Qwen4Tokenizer",
            "bos_token": None,
            "eos_token": "<|im_end|>",
            "pad_token": "<|endoftext|>",
            "chat_template": QWEN35_CHAT_TEMPLATE_JINJA,
        },
        "model_config": {
            "architectures": ["Qwen4MoeForConditionalGeneration"],
            "model_type": "qwen4_moe",
            "vocab_size": 248320,
            "eos_token_id": 248044,
            "bos_token_id": 248044,
            "pad_token_id": 248044,
            "max_position_embeddings": 1048576,
            "num_hidden_layers": 40,
            "num_attention_heads": 16,
            "num_key_value_heads": 2,
            "head_dim": 256,
            "full_attn_layers": 10,
            "linear_attn_layers": 30,
            "linear_num_key_heads": 16,
            "linear_num_value_heads": 32,
            "linear_key_head_dim": 128,
            "linear_value_head_dim": 128,
            "linear_conv_kernel_dim": 4,
            "indexer_compress_ratio": 4,
            "indexer_head_dim": 128,
            "indexer_kv_heads": 1,
            "indexer_n_heads": 4,
            "num_experts": 256,
            "num_experts_per_tok": 8,
            "ple_embed_dim": 2048,
            "mtp_num_hidden_layers": 1,
        },
        "generation_config": {
            "bos_token_id": 248044,
            "eos_token_id": [248046, 248044],
            "pad_token_id": 248044,
            "do_sample": True,
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
        },
    },
    "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED": {
        "tokenizer_config": {
            "tokenizer_class": "Qwen4Tokenizer",
            "bos_token": None,
            "eos_token": "<|im_end|>",
            "pad_token": "<|endoftext|>",
            "chat_template": QWEN35_CHAT_TEMPLATE_JINJA,
        },
        "model_config": {
            "architectures": ["Qwen4MoeForConditionalGeneration"],
            "model_type": "qwen4_moe",
            "vocab_size": 248320,
            "eos_token_id": 248044,
            "bos_token_id": 248044,
            "pad_token_id": 248044,
            "max_position_embeddings": 1048576,
            "num_hidden_layers": 40,
            "num_attention_heads": 16,
            "num_key_value_heads": 2,
            "head_dim": 256,
            "full_attn_layers": 10,
            "linear_attn_layers": 30,
            "linear_num_key_heads": 16,
            "linear_num_value_heads": 32,
            "linear_key_head_dim": 128,
            "linear_value_head_dim": 128,
            "linear_conv_kernel_dim": 4,
            "indexer_compress_ratio": 4,
            "indexer_head_dim": 128,
            "indexer_kv_heads": 1,
            "indexer_n_heads": 4,
            "num_experts": 256,
            "num_experts_per_tok": 8,
            "ple_embed_dim": 2048,
            "mtp_num_hidden_layers": 1,
        },
        "generation_config": {
            "bos_token_id": 248044,
            "eos_token_id": [248046, 248044],
            "pad_token_id": 248044,
            "do_sample": True,
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
        },
    },
}

# Map quantized repo IDs and aliases to canonical bundled metadata keys
_REPO_METADATA_ALIASES: Dict[str, str] = {
    "qwen-9b": "Qwen/Qwen3.5-9B",
    "cyankiwi/Qwen3.5-9B-AWQ-4bit": "Qwen/Qwen3.5-9B",
    "mssfj/Qwen3.5-9B-GPTQ-INT4": "Qwen/Qwen3.5-9B",
    "QuantTrio/Qwen3.5-9B-AWQ": "Qwen/Qwen3.5-9B",
    "Qwen/Qwen3.5-9B-GPTQ-Int4": "Qwen/Qwen3.5-9B",
    "r1-7b": "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B",
    "casperhansen/deepseek-r1-distill-qwen-7b-awq": "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B",
    "r1-14b": "deepseek-ai/DeepSeek-R1-Distill-Qwen-14B",
    "casperhansen/deepseek-r1-distill-qwen-14b-awq": "deepseek-ai/DeepSeek-R1-Distill-Qwen-14B",
    "qwen-27b": "Qwen/Qwen3.5-27B",
    "cyankiwi/Qwen3.5-27B-AWQ-4bit": "Qwen/Qwen3.5-27B",
    "Alennnndy/Qwen3.6-27B-AWQ-4bit": "Qwen/Qwen3.6-27B",
    "Qwen/Qwen3.5-27B-FP8": "Qwen/Qwen3.5-27B",
    "Qwen/Qwen3.6-27B-FP8": "Qwen/Qwen3.6-27B",
    "qwen3.8-27b": "Qwen/Qwen3.8-27B",
    "qwen-27b-38": "Qwen/Qwen3.8-27B",
    "cyankiwi/Qwen3.8-27B-AWQ-INT4": "Qwen/Qwen3.8-27B",
    "Qwen/Qwen3.8-27B-FP8": "Qwen/Qwen3.8-27B",
    "qwen-35b-moe": "Qwen/Qwen3.5-35B-A3B",
    "Qwen/Qwen3.5-35B-A3B-GPTQ-Int4": "Qwen/Qwen3.5-35B-A3B",
    "Qwen/Qwen3.5-35B-A3B-FP8": "Qwen/Qwen3.5-35B-A3B",
    "QuantTrio/Qwen3.6-35B-A3B-AWQ": "Qwen/Qwen3.6-35B-A3B",
    "palmfuture/Qwen3.6-35B-A3B-GPTQ-Int4": "Qwen/Qwen3.6-35B-A3B",
    "r1-32b": "deepseek-ai/DeepSeek-R1-Distill-Qwen-32B",
    "casperhansen/deepseek-r1-distill-qwen-32b-awq": "deepseek-ai/DeepSeek-R1-Distill-Qwen-32B",
    "qwen-4b": "Qwen/Qwen3-4B",
    "qwen3-4b": "Qwen/Qwen3-4B",
    "Qwen/Qwen3-4B-AWQ": "Qwen/Qwen3-4B",
    "Qwen/Qwen3-4B-FP8": "Qwen/Qwen3-4B",
    "qwen-8b": "Qwen/Qwen3-8B",
    "qwen3-8b": "Qwen/Qwen3-8B",
    "Qwen/Qwen3-8B-AWQ": "Qwen/Qwen3-8B",
    "Qwen/Qwen3-8B-FP8": "Qwen/Qwen3-8B",
    "qwen-14b": "Qwen/Qwen3-14B",
    "qwen3-14b": "Qwen/Qwen3-14B",
    "Qwen/Qwen3-14B-AWQ": "Qwen/Qwen3-14B",
    "Qwen/Qwen3-14B-FP8": "Qwen/Qwen3-14B",
    "qwen-30b-moe": "Qwen/Qwen3-30B-A3B",
    "qwen3-30b-a3b": "Qwen/Qwen3-30B-A3B",
    "Qwen/Qwen3-30B-A3B-GPTQ-Int4": "Qwen/Qwen3-30B-A3B",
    "stelterlab/Qwen3-30B-A3B-Instruct-2507-AWQ": "Qwen/Qwen3-30B-A3B",
    "Qwen/Qwen3-30B-A3B-AWQ": "Qwen/Qwen3-30B-A3B",
    "Qwen/Qwen3-30B-A3B-FP8": "Qwen/Qwen3-30B-A3B",
    "qwen-coder-30b-moe": "Qwen/Qwen3-Coder-30B-A3B-Instruct",
    "qwen3-coder-30b-a3b": "Qwen/Qwen3-Coder-30B-A3B-Instruct",
    "cyankiwi/Qwen3-Coder-30B-A3B-Instruct-AWQ-4bit": "Qwen/Qwen3-Coder-30B-A3B-Instruct",
    "Qwen/Qwen3-Coder-30B-A3B-Instruct-FP8": "Qwen/Qwen3-Coder-30B-A3B-Instruct",
    "qwen-122b-moe": "Qwen/Qwen3.5-122B-A10B",
    "qwen3.5-122b-a10b": "Qwen/Qwen3.5-122B-A10B",
    "Qwen/Qwen3.5-122B-A10B-GPTQ-Int4": "Qwen/Qwen3.5-122B-A10B",
    "Qwen/Qwen3.5-122B-A10B-FP8": "Qwen/Qwen3.5-122B-A10B",
    "qwen2.5-coder-7b": "Qwen/Qwen2.5-Coder-7B-Instruct",
    "qwen2.5-coder-14b": "Qwen/Qwen2.5-Coder-14B-Instruct",
    "sandcastle-qwen2.5-coder-14b-unified": "Qwen/Qwen2.5-Coder-14B-Instruct",
    "deepseek-v2-lite": "deepseek-ai/DeepSeek-V2-Lite-Chat",
    "deepseek-v2-lite-chat": "deepseek-ai/DeepSeek-V2-Lite-Chat",
    "TechxGenus/DeepSeek-V2-Lite-Chat-AWQ": "deepseek-ai/DeepSeek-V2-Lite-Chat",
    "casperhansen/deepseek-v2-lite-chat-awq": "deepseek-ai/DeepSeek-V2-Lite-Chat",
    "flux-klein-4b": "black-forest-labs/FLUX.2-klein-base-4B",
    "black-forest-labs/FLUX.2-klein-4b-fp8": "black-forest-labs/FLUX.2-klein-base-4B",
    "unsloth/FLUX.2-klein-4B-GGUF": "black-forest-labs/FLUX.2-klein-base-4B",
    "flux-klein-9b": "black-forest-labs/FLUX.2-klein-9B",
    "unsloth/FLUX.2-klein-9B-GGUF": "black-forest-labs/FLUX.2-klein-9B",
    "z-image-turbo": "Tongyi-MAI/Z-Image-Turbo",
    "unsloth/Z-Image-Turbo-FP8": "Tongyi-MAI/Z-Image-Turbo",
    "qwen4-35b-official": "Qwen/Qwen4-35B-A3B",
    "Qwen/Qwen4-35B-A3B": "Qwen/Qwen4-35B-A3B",
    "Qwen/Qwen4-35B-A3B-FP8": "Qwen/Qwen4-35B-A3B",
    "qwen4-cyberfrost-35b": "Blackfrost-AI/Cyber-Frost-35B",
    "Blackfrost-AI/Cyber-Frost-35B": "Blackfrost-AI/Cyber-Frost-35B",
    "Blackfrost-AI/Cyber-Frost-35B-FP8": "Blackfrost-AI/Cyber-Frost-35B",
    "Blackfrost-AI/Cyber-Frost-35B-NVFP4": "Blackfrost-AI/Cyber-Frost-35B",
    "qwen4-obliteratus-35b": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
    "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
}

# Explicit quantization_config metadata for pre-quantized HF checkpoints (Spec 868 §3.1 & Spec 869 §4.1)
_REPO_QUANTIZATION_CONFIG_OVERRIDES: Dict[str, Dict[str, Any]] = {
    "cyankiwi/Qwen3.5-9B-AWQ-4bit": {"quant_method": "compressed-tensors", "bits": 4, "group_size": 32, "format": "pack-quantized"},
    "mssfj/Qwen3.5-9B-GPTQ-INT4": {"quant_method": "gptq", "bits": 4, "group_size": 128},
    "QuantTrio/Qwen3.5-9B-AWQ": {"quant_method": "awq", "bits": 4, "group_size": 128},
    "Qwen/Qwen3.5-9B-GPTQ-Int4": {"quant_method": "gptq", "bits": 4, "group_size": 128},
    "Qwen/Qwen3.5-35B-A3B-GPTQ-Int4": {"quant_method": "gptq", "bits": 4, "group_size": 128},
    "palmfuture/Qwen3.6-35B-A3B-GPTQ-Int4": {"quant_method": "gptq", "bits": 4, "group_size": 128},
    "Qwen/Qwen3-30B-A3B-GPTQ-Int4": {"quant_method": "gptq", "bits": 4, "group_size": 128},
    "stelterlab/Qwen3-30B-A3B-Instruct-2507-AWQ": {"quant_method": "compressed-tensors", "bits": 4, "group_size": 128, "format": "pack-quantized"},
    "Qwen/Qwen3.5-122B-A10B-GPTQ-Int4": {"quant_method": "gptq", "bits": 4, "group_size": 128},
    "casperhansen/deepseek-r1-distill-qwen-7b-awq": {"quant_method": "awq", "bits": 4, "group_size": 128},
    "casperhansen/deepseek-r1-distill-qwen-14b-awq": {"quant_method": "awq", "bits": 4, "group_size": 128},
    "casperhansen/deepseek-r1-distill-qwen-32b-awq": {"quant_method": "awq", "bits": 4, "group_size": 128},
    "TechxGenus/DeepSeek-V2-Lite-Chat-AWQ": {"quant_method": "awq", "bits": 4, "group_size": 128},
    "casperhansen/deepseek-v2-lite-chat-awq": {"quant_method": "awq", "bits": 4, "group_size": 128},
    "cyankiwi/Qwen3.5-27B-AWQ-4bit": {"quant_method": "compressed-tensors", "bits": 4, "group_size": 32, "format": "pack-quantized"},
    "Alennnndy/Qwen3.6-27B-AWQ-4bit": {"quant_method": "compressed-tensors", "bits": 4, "group_size": 32, "format": "pack-quantized"},
    "cyankiwi/Qwen3.8-27B-AWQ-INT4": {"quant_method": "compressed-tensors", "bits": 4, "group_size": 32, "format": "pack-quantized"},
    "QuantTrio/Qwen3.6-35B-A3B-AWQ": {"quant_method": "awq", "bits": 4, "group_size": 128},
    "Qwen/Qwen3-4B-AWQ": {"quant_method": "awq", "bits": 4, "group_size": 128},
    "Qwen/Qwen3-8B-AWQ": {"quant_method": "awq", "bits": 4, "group_size": 128},
    "Qwen/Qwen3-14B-AWQ": {"quant_method": "awq", "bits": 4, "group_size": 128},
    "Qwen/Qwen3-30B-A3B-AWQ": {"quant_method": "awq", "bits": 4, "group_size": 128},
    "cyankiwi/Qwen3-Coder-30B-A3B-Instruct-AWQ-4bit": {"quant_method": "compressed-tensors", "bits": 4, "group_size": 32, "format": "pack-quantized"},
    "Qwen/Qwen3.5-27B-FP8": {"quant_method": "fp8", "bits": 8},
    "Qwen/Qwen3.6-27B-FP8": {"quant_method": "fp8", "bits": 8},
    "Qwen/Qwen3.8-27B-FP8": {"quant_method": "fp8", "bits": 8},
    "Qwen/Qwen3.5-35B-A3B-FP8": {"quant_method": "fp8", "bits": 8},
    "Qwen/Qwen3-4B-FP8": {"quant_method": "fp8", "bits": 8},
    "Qwen/Qwen3-8B-FP8": {"quant_method": "fp8", "bits": 8},
    "Qwen/Qwen3-14B-FP8": {"quant_method": "fp8", "bits": 8},
    "Qwen/Qwen3-30B-A3B-FP8": {"quant_method": "fp8", "bits": 8},
    "Qwen/Qwen3-Coder-30B-A3B-Instruct-FP8": {"quant_method": "fp8", "bits": 8},
    "Qwen/Qwen3.5-122B-A10B-FP8": {"quant_method": "fp8", "bits": 8},
    "black-forest-labs/FLUX.2-klein-4b-fp8": {"quant_method": "fp8", "bits": 8},
    "unsloth/Z-Image-Turbo-FP8": {"quant_method": "fp8", "bits": 8},
    "unsloth/FLUX.2-klein-4B-GGUF": {"quant_method": "gguf", "bits": 4},
    "unsloth/FLUX.2-klein-9B-GGUF": {"quant_method": "gguf", "bits": 4},
    "Qwen/Qwen4-35B-A3B-FP8": {"quant_method": "fp8", "bits": 8},
    "Blackfrost-AI/Cyber-Frost-35B-FP8": {"quant_method": "fp8", "bits": 8},
    "Blackfrost-AI/Cyber-Frost-35B-NVFP4": {"quant_method": "modelopt", "quant_algo": "MIXED_PRECISION", "bits": 4},
}

# Pre-quantized checkpoints calibrated/serialized with torch_dtype="float16" (Spec 869 §4.1)
# Passing `--dtype bfloat16` to vLLM on these checkpoints triggers a dtype mismatch failure.
_REPO_TORCH_DTYPE_OVERRIDES: Dict[str, str] = {
    "Qwen/Qwen3-4B-AWQ": "float16",
    "Qwen/Qwen3-8B-AWQ": "float16",
    "Qwen/Qwen3-14B-AWQ": "float16",
    "QuantTrio/Qwen3.6-35B-A3B-AWQ": "float16",
    "Qwen/Qwen3-30B-A3B-GPTQ-Int4": "float16",
    "TechxGenus/DeepSeek-V2-Lite-Chat-AWQ": "float16",
}

_PROTOCOL_CACHE_MAXSIZE = 256
_PROTOCOL_INTROSPECTION_CACHE: Dict[Tuple[str, int], Dict[str, Any]] = {}
_PROTOCOL_CACHE_LOCK = threading.Lock()


def clear_protocol_introspection_cache() -> None:
    """Clears the memoized model protocol introspection cache."""
    with _PROTOCOL_CACHE_LOCK:
        _PROTOCOL_INTROSPECTION_CACHE.clear()


_DEFAULT_HF_HUB_CACHE_ROOT: Path = Path.home() / ".cache" / "huggingface" / "hub"


def _find_local_hf_snapshot_dir(hf_repo_id: str) -> Optional[Path]:
    """Resolves the active snapshot directory for `hf_repo_id` in the local HuggingFace Hub cache with 1 stat."""
    clean_repo = str(hf_repo_id or "").strip().strip("/")
    if not clean_repo or "/" not in clean_repo or clean_repo.startswith((".", "/")):
        return None

    cache_roots: List[Path] = []
    env_hub_cache = os.environ.get("HF_HUB_CACHE")
    if env_hub_cache and env_hub_cache.strip():
        cache_roots.append(Path(env_hub_cache).expanduser())
    env_hf_home = os.environ.get("HF_HOME")
    if env_hf_home and env_hf_home.strip():
        cache_roots.append(Path(env_hf_home).expanduser() / "hub")
    cache_roots.append(_DEFAULT_HF_HUB_CACHE_ROOT)

    cache_dir_name = "models--" + clean_repo.replace("/", "--")
    seen_roots: set[str] = set()
    for root in cache_roots:
        root_key = str(root)
        if root_key in seen_roots:
            continue
        seen_roots.add(root_key)
        model_cache_dir = root / cache_dir_name
        if not model_cache_dir.is_dir():
            continue
        snapshots_dir = model_cache_dir / "snapshots"
        if not snapshots_dir.is_dir():
            continue

        ref_main = model_cache_dir / "refs" / "main"
        if ref_main.is_file():
            try:
                rev = ref_main.read_text(encoding="utf-8").strip()
                if rev:
                    ref_snap = snapshots_dir / rev
                    if ref_snap.is_dir():
                        return ref_snap
            except Exception:
                pass

        try:
            snap_dirs = [p for p in snapshots_dir.iterdir() if p.is_dir()]
            if snap_dirs:
                snap_dirs.sort(key=lambda p: p.stat().st_mtime_ns, reverse=True)
                return snap_dirs[0]
        except Exception:
            continue
    return None


def _find_local_hf_cached_file(hf_repo_id: str, filename: str) -> Optional[Path]:
    """Resolves `filename` from local HuggingFace Hub snapshot cache with zero network I/O (< 0.2 ms)."""
    snap_dir = _find_local_hf_snapshot_dir(hf_repo_id)
    if snap_dir is not None:
        cand = snap_dir / filename
        if cand.is_file():
            return cand
        # Fallback across sibling snapshots if the newest snapshot lacks `filename`
        parent = snap_dir.parent
        try:
            for sib in sorted((p for p in parent.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime_ns, reverse=True):
                sib_cand = sib / filename
                if sib_cand.is_file():
                    return sib_cand
        except Exception:
            pass
    return None


def _normalize_eos_id_list(raw_eos: Any) -> List[int]:
    if isinstance(raw_eos, int) and not isinstance(raw_eos, bool):
        return [int(raw_eos)]
    if isinstance(raw_eos, (list, tuple, set)):
        out: List[int] = []
        for item in raw_eos:
            if isinstance(item, int) and not isinstance(item, bool) and int(item) not in out:
                out.append(int(item))
        return out
    return []


def classify_model_family_neutral(
    identifier: str,
    model_config: Optional[Dict[str, Any]] = None,
    tokenizer_config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Classifies model architecture family, loader kind, vocabulary size, and stop tokens
    deterministically from checkpoint metadata when present, or neutral family heuristics offline,
    NEVER defaulting unknown or non-Qwen3.5 models to Qwen3.5 or 248,320-token assumptions.
    """
    ident = str(identifier or "").strip()
    ident_lower = ident.lower()
    mod_cfg = model_config if isinstance(model_config, dict) else {}
    text_cfg = mod_cfg.get("text_config") if isinstance(mod_cfg.get("text_config"), dict) else {}
    tok_cfg = tokenizer_config if isinstance(tokenizer_config, dict) else {}

    raw_archs = mod_cfg.get("architectures") or []
    archs = [str(a).strip() for a in raw_archs if str(a).strip()] if isinstance(raw_archs, (list, tuple)) else []
    if not archs and mod_cfg.get("architecture"):
        archs = [str(mod_cfg["architecture"]).strip()]
    arch_set = set(archs)

    mt = str(mod_cfg.get("model_type") or "").strip()
    tmt = str(text_cfg.get("model_type") or mt).strip()
    mt_lower = mt.lower()
    tmt_lower = tmt.lower()

    bos_str = _extract_token_str(tok_cfg.get("bos_token")) or ""
    eos_str = _extract_token_str(tok_cfg.get("eos_token"))
    pad_str = _extract_token_str(tok_cfg.get("pad_token"))
    chat_tmpl = str(tok_cfg.get("chat_template") or "")

    has_config_arch = bool(mt_lower or tmt_lower or archs)
    is_r1_ident = (
        "deepseek-r1" in ident_lower
        or "r1-distill" in ident_lower
        or bool(re.search(r"(?:^|[/_\-\s])r1-(?:1\.5b|7b|8b|14b|32b|70b)(?:$|[/_\-\s])", ident_lower))
    )
    is_r1_tok = (
        ("begin▁of▁sentence" in bos_str and ("<｜User｜>" in chat_tmpl or "<｜Assistant｜>" in chat_tmpl or mt_lower in {"qwen2", "llama"}))
        or "<｜User｜>" in chat_tmpl
        or "<｜Assistant｜>" in chat_tmpl
    )

    family = "causal_lm"
    if (
        mt_lower == "diffusion_image"
        or mod_cfg.get("modality") == "image"
        or str(mod_cfg.get("_class_name") or "").endswith("Pipeline")
        or any(a.endswith("Pipeline") for a in archs)
        or any(tok in ident_lower for tok in ("flux-klein", "flux.2-klein", "z-image-turbo"))
    ):
        family = "diffusion_image"
    elif has_config_arch:
        if (
            mt_lower in {"qwen4_moe", "qwen4_moe_text", "qwen4"}
            or tmt_lower in {"qwen4_moe", "qwen4_moe_text", "qwen4"}
            or "Qwen4MoeForConditionalGeneration" in arch_set
        ):
            family = "qwen4_moe"
        elif (
            mt_lower in {"qwen3_5_moe", "qwen3_5_moe_text"}
            or tmt_lower in {"qwen3_5_moe", "qwen3_5_moe_text"}
            or "Qwen3_5MoeForConditionalGeneration" in arch_set
        ):
            family = "qwen3_5_moe"
        elif (
            mt_lower in {"qwen3_5", "qwen3_5_text"}
            or tmt_lower in {"qwen3_5", "qwen3_5_text"}
            or "Qwen3_5ForConditionalGeneration" in arch_set
        ):
            family = "qwen3_5"
        elif any(a.endswith(("ForConditionalGeneration", "ForVision2Seq", "ImageTextToText")) for a in archs):
            family = "multimodal_vlm"
        elif mt_lower == "qwen3_moe" or "Qwen3MoeForCausalLM" in arch_set:
            family = "qwen3_moe"
        elif mt_lower == "qwen3" or "Qwen3ForCausalLM" in arch_set:
            family = "qwen3"
        elif (mt_lower in {"qwen2", "llama"} or "Qwen2ForCausalLM" in arch_set or "LlamaForCausalLM" in arch_set) and (
            is_r1_tok or is_r1_ident
        ):
            family = "deepseek_r1"
        elif mt_lower == "qwen2" or "Qwen2ForCausalLM" in arch_set:
            family = "qwen2"
        elif mt_lower == "deepseek_v2" or "DeepseekV2ForCausalLM" in arch_set:
            family = "deepseek_v2"
        elif mt_lower == "deepseek_v3" or "DeepseekV3ForCausalLM" in arch_set:
            family = "deepseek_v3"
        elif mt_lower == "llama" or "LlamaForCausalLM" in arch_set:
            family = "llama"
        elif mt_lower in {"mistral", "mixtral"} or "MistralForCausalLM" in arch_set or "MixtralForCausalLM" in arch_set:
            family = "mistral"
        else:
            family = "causal_lm"
    else:
        has_qwen4_token = any(
            tok in ident_lower
            for tok in (
                "qwen4",
                "qwen-4-",
                "qwen4_moe",
                "cyber-frost-35b",
                "cyberfrost-35b",
            )
        )
        has_q35_token = any(
            tok in ident_lower
            for tok in (
                "qwen3.5",
                "qwen3_5",
                "qwen3.6",
                "qwen3_6",
                "qwen3.8",
                "qwen3_8",
                "qwen-9b",
                "qwen-27b",
                "qwen3.8-27b",
                "qwen-35b-moe",
                "qwen-122b-moe",
                "122b-a10b",
            )
        )
        has_moe_token = any(tok in ident_lower for tok in ("moe", "a3b", "a10b", "35b", "122b", "a22b"))
        has_qwen3_token = (
            bool(re.search(r"qwen[-_]?3(?![._]?[568])", ident_lower))
            or ident_lower in ("qwen-4b", "qwen-8b", "qwen-14b", "qwen-30b-moe", "qwen-coder-30b-moe")
            or any(tok in ident_lower for tok in ("qwen3-coder", "qwen-coder-30b"))
        )
        has_qwen2_token = any(tok in ident_lower for tok in ("qwen2", "qwen-2", "qwq"))

        if has_qwen4_token:
            family = "qwen4_moe"
        elif has_q35_token and has_moe_token:
            family = "qwen3_5_moe"
        elif has_q35_token:
            family = "qwen3_5"
        elif is_r1_ident or is_r1_tok:
            family = "deepseek_r1"
        elif any(tok in ident_lower for tok in ("deepseek-v2", "deepseek_v2", "deepseek-coder-v2")):
            family = "deepseek_v2"
        elif any(tok in ident_lower for tok in ("deepseek-v3", "deepseek_v3")):
            family = "deepseek_v3"
        elif has_qwen3_token and has_moe_token:
            family = "qwen3_moe"
        elif has_qwen3_token:
            family = "qwen3"
        elif has_qwen2_token:
            family = "qwen2"
        elif any(tok in ident_lower for tok in ("-vl", "llava", "vision-instruct")):
            family = "multimodal_vlm"
        elif "llama" in ident_lower:
            family = "llama"
        elif any(tok in ident_lower for tok in ("mistral", "mixtral", "codestral")):
            family = "mistral"
        else:
            family = "causal_lm"

    explicit_causal_lm = bool(archs) and all(a.endswith("ForCausalLM") for a in archs)
    is_llama_r1 = family == "deepseek_r1" and (mt_lower == "llama" or "LlamaForCausalLM" in arch_set or "llama" in ident_lower)

    family_defaults: Dict[str, Dict[str, Any]] = {
        "diffusion_image": {
            "architecture": str(mod_cfg.get("_class_name") or (archs[0] if archs else "DiffusionPipeline")),
            "model_type": "diffusion_image",
            "loader_kind": "diffusion_pipeline",
            "loader_class_name": str(mod_cfg.get("_class_name") or (archs[0] if archs else "DiffusionPipeline")),
            "is_qwen35_family": False,
            "template_family": "image_generation",
            "vocab_size": None,
            "eos_token_ids": [],
            "eos_token": None,
            "bos_token": None,
            "pad_token": None,
        },
        "qwen4_moe": {
            "architecture": "Qwen4MoeForConditionalGeneration",
            "model_type": "qwen4_moe",
            "loader_kind": "causal_lm" if explicit_causal_lm else "conditional_generation",
            "loader_class_name": "AutoModelForCausalLM" if explicit_causal_lm else "Qwen4MoeForConditionalGeneration",
            "is_qwen35_family": False,
            "is_qwen4_family": True,
            "template_family": "qwen3_chatml",
            "vocab_size": 248320,
            "eos_token_ids": [248046, 248044],
            "eos_token": "<|im_end|>",
            "bos_token": None,
            "pad_token": "<|endoftext|>",
        },
        "qwen3_5": {
            "architecture": "Qwen3_5ForConditionalGeneration",
            "model_type": "qwen3_5",
            "loader_kind": "causal_lm" if explicit_causal_lm else "conditional_generation",
            "loader_class_name": "AutoModelForCausalLM" if explicit_causal_lm else "Qwen3_5ForConditionalGeneration",
            "is_qwen35_family": True,
            "template_family": "qwen3_chatml",
            "vocab_size": 248320,
            "eos_token_ids": [248046, 248044],
            "eos_token": "<|im_end|>",
            "bos_token": None,
            "pad_token": "<|endoftext|>",
        },
        "qwen3_5_moe": {
            "architecture": "Qwen3_5MoeForConditionalGeneration",
            "model_type": "qwen3_5_moe",
            "loader_kind": "causal_lm" if explicit_causal_lm else "conditional_generation",
            "loader_class_name": "AutoModelForCausalLM" if explicit_causal_lm else "Qwen3_5MoeForConditionalGeneration",
            "is_qwen35_family": True,
            "template_family": "qwen3_chatml",
            "vocab_size": 248320,
            "eos_token_ids": [248046, 248044],
            "eos_token": "<|im_end|>",
            "bos_token": None,
            "pad_token": "<|endoftext|>",
        },
        "multimodal_vlm": {
            "architecture": "AutoModelForImageTextToText",
            "model_type": mt or "multimodal_vlm",
            "loader_kind": "conditional_generation",
            "loader_class_name": "AutoModelForImageTextToText",
            "is_qwen35_family": False,
            "template_family": "generic_chat",
            "vocab_size": None,
            "eos_token_ids": [],
            "eos_token": None,
            "bos_token": None,
            "pad_token": None,
        },
        "qwen3": {
            "architecture": "Qwen3ForCausalLM",
            "model_type": "qwen3",
            "loader_kind": "causal_lm",
            "loader_class_name": "AutoModelForCausalLM",
            "is_qwen35_family": False,
            "template_family": "qwen3_chatml",
            "vocab_size": 151936,
            "eos_token_ids": [151645, 151643],
            "eos_token": "<|im_end|>",
            "bos_token": None,
            "pad_token": "<|endoftext|>",
        },
        "qwen3_moe": {
            "architecture": "Qwen3MoeForCausalLM",
            "model_type": "qwen3_moe",
            "loader_kind": "causal_lm",
            "loader_class_name": "AutoModelForCausalLM",
            "is_qwen35_family": False,
            "template_family": "qwen3_chatml",
            "vocab_size": 151936,
            "eos_token_ids": [151645, 151643],
            "eos_token": "<|im_end|>",
            "bos_token": None,
            "pad_token": "<|endoftext|>",
        },
        "qwen2": {
            "architecture": "Qwen2ForCausalLM",
            "model_type": "qwen2",
            "loader_kind": "causal_lm",
            "loader_class_name": "AutoModelForCausalLM",
            "is_qwen35_family": False,
            "template_family": "qwen2_chatml",
            "vocab_size": 152064,
            "eos_token_ids": [151645, 151643],
            "eos_token": "<|im_end|>",
            "bos_token": None,
            "pad_token": "<|endoftext|>",
        },
        "deepseek_r1": {
            "architecture": "LlamaForCausalLM" if is_llama_r1 else "Qwen2ForCausalLM",
            "model_type": "llama" if is_llama_r1 else "qwen2",
            "loader_kind": "causal_lm",
            "loader_class_name": "AutoModelForCausalLM",
            "is_qwen35_family": False,
            "template_family": "deepseek_r1_distill",
            "vocab_size": 128256 if is_llama_r1 else 152064,
            "eos_token_ids": [128001] if is_llama_r1 else [151643],
            "eos_token": "<｜end▁of▁sentence｜>",
            "bos_token": "<｜begin▁of▁sentence｜>",
            "pad_token": "<｜end▁of▁sentence｜>",
        },
        "deepseek_v2": {
            "architecture": "DeepseekV2ForCausalLM",
            "model_type": "deepseek_v2",
            "loader_kind": "causal_lm",
            "loader_class_name": "AutoModelForCausalLM",
            "is_qwen35_family": False,
            "template_family": "deepseek_v2_chat",
            "vocab_size": 102400,
            "eos_token_ids": [100001],
            "eos_token": "<｜end▁of▁sentence｜>",
            "bos_token": "<｜begin▁of▁sentence｜>",
            "pad_token": "<｜end▁of▁sentence｜>",
        },
        "deepseek_v3": {
            "architecture": "DeepseekV3ForCausalLM",
            "model_type": "deepseek_v3",
            "loader_kind": "causal_lm",
            "loader_class_name": "AutoModelForCausalLM",
            "is_qwen35_family": False,
            "template_family": "deepseek_v2_chat",
            "vocab_size": 129280,
            "eos_token_ids": [1],
            "eos_token": "<｜end▁of▁sentence｜>",
            "bos_token": "<｜begin▁of▁sentence｜>",
            "pad_token": "<｜end▁of▁sentence｜>",
        },
        "llama": {
            "architecture": "LlamaForCausalLM",
            "model_type": "llama",
            "loader_kind": "causal_lm",
            "loader_class_name": "AutoModelForCausalLM",
            "is_qwen35_family": False,
            "template_family": "generic_chat",
            "vocab_size": 128256,
            "eos_token_ids": [128009, 128001],
            "eos_token": "<|eot_id|>",
            "bos_token": "<|begin_of_text|>",
            "pad_token": None,
        },
        "mistral": {
            "architecture": "MistralForCausalLM",
            "model_type": "mistral",
            "loader_kind": "causal_lm",
            "loader_class_name": "AutoModelForCausalLM",
            "is_qwen35_family": False,
            "template_family": "generic_chat",
            "vocab_size": 32768,
            "eos_token_ids": [2],
            "eos_token": "</s>",
            "bos_token": "<s>",
            "pad_token": None,
        },
        "causal_lm": {
            "architecture": "AutoModelForCausalLM",
            "model_type": mt or "causal_lm",
            "loader_kind": "causal_lm",
            "loader_class_name": "AutoModelForCausalLM",
            "is_qwen35_family": False,
            "template_family": "generic_chat",
            "vocab_size": None,
            "eos_token_ids": [],
            "eos_token": None,
            "bos_token": None,
            "pad_token": None,
        },
    }

    spec = family_defaults[family]
    cfg_vocab = text_cfg.get("vocab_size", mod_cfg.get("vocab_size"))
    resolved_vocab = int(cfg_vocab) if isinstance(cfg_vocab, int) and cfg_vocab > 0 else spec["vocab_size"]
    cfg_eos = _normalize_eos_id_list(text_cfg.get("eos_token_id", mod_cfg.get("eos_token_id")))
    if cfg_eos:
        resolved_eos_ids = cfg_eos
    else:
        resolved_eos_ids = list(spec["eos_token_ids"])
    if isinstance(resolved_vocab, int) and resolved_vocab > 0:
        resolved_eos_ids = [tid for tid in resolved_eos_ids if isinstance(tid, int) and 0 <= tid < resolved_vocab]

    return {
        "architecture_family": family,
        "architecture": archs[0] if archs else spec["architecture"],
        "model_type": mt or spec["model_type"],
        "loader_kind": spec["loader_kind"],
        "loader_class_name": spec["loader_class_name"],
        "is_qwen35_family": bool(spec["is_qwen35_family"]),
        "is_qwen4_family": bool(spec.get("is_qwen4_family", family == "qwen4_moe")),
        "template_family": spec["template_family"],
        "vocab_size": resolved_vocab,
        "eos_token_ids": resolved_eos_ids,
        "stop_token_ids": list(resolved_eos_ids),
        "eos_token": eos_str if eos_str is not None else spec["eos_token"],
        "bos_token": bos_str if bos_str else spec["bos_token"],
        "pad_token": pad_str if pad_str is not None else spec["pad_token"],
    }


def _load_local_or_cached_metadata(identifier: str) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], str]:
    """Loads `(model_config, tokenizer_config, generation_config, chat_template_jinja)` from
    local directory -> local HF snapshot cache -> BUNDLED_MODEL_METADATA (< 1 ms, zero network).
    """
    target = str(identifier or "").strip()
    canonical_key = _REPO_METADATA_ALIASES.get(target, _REPO_METADATA_ALIASES.get(target.lower(), target))
    mod_cfg: Dict[str, Any] = {}
    tok_cfg: Dict[str, Any] = {}
    gen_cfg: Dict[str, Any] = {}
    jinja_text = ""

    local_path = Path(target).expanduser() if target else Path("")
    if target and local_path.is_dir():
        for fname, dest in (
            ("config.json", mod_cfg),
            ("model_index.json", mod_cfg),
            ("tokenizer_config.json", tok_cfg),
            ("generation_config.json", gen_cfg),
        ):
            fpath = local_path / fname
            if fpath.is_file():
                try:
                    loaded = json.loads(fpath.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict):
                        dest.update(loaded)
                except Exception:
                    pass
        jinja_file = local_path / "chat_template.jinja"
        if jinja_file.is_file():
            try:
                jinja_text = jinja_file.read_text(encoding="utf-8")
            except Exception:
                jinja_text = ""
        if mod_cfg or tok_cfg:
            return mod_cfg, tok_cfg, gen_cfg, jinja_text

    for repo_candidate in dict.fromkeys([target, canonical_key]):
        if "/" in repo_candidate and not repo_candidate.startswith((".", "/")):
            cfg_snap = _find_local_hf_cached_file(repo_candidate, "config.json") or _find_local_hf_cached_file(repo_candidate, "model_index.json")
            tok_snap = _find_local_hf_cached_file(repo_candidate, "tokenizer_config.json")
            gen_snap = _find_local_hf_cached_file(repo_candidate, "generation_config.json")
            jinja_snap = _find_local_hf_cached_file(repo_candidate, "chat_template.jinja")
            if cfg_snap is not None:
                try:
                    loaded = json.loads(cfg_snap.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict):
                        mod_cfg.update(loaded)
                except Exception:
                    pass
            if tok_snap is not None:
                try:
                    loaded = json.loads(tok_snap.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict):
                        tok_cfg.update(loaded)
                except Exception:
                    pass
            if gen_snap is not None:
                try:
                    loaded = json.loads(gen_snap.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict):
                        gen_cfg.update(loaded)
                except Exception:
                    pass
            if jinja_snap is not None:
                try:
                    jinja_text = jinja_snap.read_text(encoding="utf-8")
                except Exception:
                    jinja_text = ""
            if mod_cfg or tok_cfg:
                break

    if not mod_cfg and not tok_cfg:
        if canonical_key in BUNDLED_MODEL_METADATA:
            bundled = BUNDLED_MODEL_METADATA[canonical_key]
            mod_cfg = copy.deepcopy(bundled.get("model_config", {}))
            tok_cfg = copy.deepcopy(bundled.get("tokenizer_config", {}))
            gen_cfg = copy.deepcopy(bundled.get("generation_config", {}))
        else:
            for b_key, bundled in BUNDLED_MODEL_METADATA.items():
                if b_key.lower() == canonical_key.lower():
                    mod_cfg = copy.deepcopy(bundled.get("model_config", {}))
                    tok_cfg = copy.deepcopy(bundled.get("tokenizer_config", {}))
                    gen_cfg = copy.deepcopy(bundled.get("generation_config", {}))
                    break

    # Preserve pre-quantized checkpoint quantization_config when target is a quantized repo ID (Spec 868 §3.1)
    if isinstance(mod_cfg, dict) and "quantization_config" not in mod_cfg:
        q_override = _REPO_QUANTIZATION_CONFIG_OVERRIDES.get(target)
        if q_override is None:
            for q_key, q_val in _REPO_QUANTIZATION_CONFIG_OVERRIDES.items():
                if q_key.lower() == target.lower():
                    q_override = q_val
                    break
        if q_override is None:
            t_low = target.lower()
            if "gptq" in t_low:
                q_override = {"quant_method": "gptq", "bits": 4, "group_size": 128}
            elif "awq" in t_low:
                q_override = {"quant_method": "awq", "bits": 4, "group_size": 128}
            elif "-fp8" in t_low or "_fp8" in t_low or t_low.endswith("fp8"):
                q_override = {"quant_method": "fp8", "bits": 8}
            elif "nvfp4" in t_low:
                q_override = {"quant_method": "modelopt", "quant_algo": "MIXED_PRECISION", "bits": 4}
            elif "gguf" in t_low:
                q_override = {"quant_method": "gguf", "bits": 4}
        if q_override is not None:
            mod_cfg["quantization_config"] = copy.deepcopy(q_override)

    if isinstance(mod_cfg, dict) and "torch_dtype" not in mod_cfg:
        dt_override = _REPO_TORCH_DTYPE_OVERRIDES.get(target)
        if dt_override is None:
            for d_key, d_val in _REPO_TORCH_DTYPE_OVERRIDES.items():
                if d_key.lower() == target.lower():
                    dt_override = d_val
                    break
        if dt_override is not None:
            mod_cfg["torch_dtype"] = dt_override

    return mod_cfg, tok_cfg, gen_cfg, jinja_text


def is_qwen4_model(
    model_alias_or_config: Any,
    *,
    config: Optional[Dict[str, Any]] = None,
) -> bool:
    """Deterministic O(1) predicate returning True iff the model alias, repo ID, or config is Qwen4 (`qwen4_moe`)."""
    if model_alias_or_config is None:
        return False
    if isinstance(model_alias_or_config, Mapping):
        mt = str(model_alias_or_config.get("model_type") or "").strip().lower()
        t_cfg = model_alias_or_config.get("text_config")
        tmt = str(t_cfg.get("model_type") or "").strip().lower() if isinstance(t_cfg, Mapping) else ""
        if mt in ("qwen4_moe", "qwen4_moe_text", "qwen4") or tmt in ("qwen4_moe", "qwen4_moe_text", "qwen4"):
            return True
        if bool(model_alias_or_config.get("is_qwen4_family")):
            return True
        archs = model_alias_or_config.get("architectures") or []
        if isinstance(archs, (list, tuple)) and any("Qwen4Moe" in str(a) for a in archs):
            return True
        if "Qwen4Moe" in str(model_alias_or_config.get("architecture") or ""):
            return True
        for key in ("alias", "model_alias", "model", "hf_repo_id", "base_hf_repo_id", "quantized_hf_repo_id"):
            val = model_alias_or_config.get(key)
            if isinstance(val, str) and val.strip() and is_qwen4_model(val, config=config):
                return True
        return False

    raw = str(model_alias_or_config or "").strip()
    if not raw:
        return False
    if "@" in raw and not Path(raw).expanduser().exists():
        raw = raw.split("@", 1)[0].strip()
    low = raw.lower()
    if low in QWEN4_MODEL_ALIASES:
        return True
    if any(tok in low for tok in ("qwen4", "qwen4_moe", "cyber-frost-35b", "cyberfrost-35b")):
        return True
    prof = BUILTIN_MODEL_CATALOG.get(raw) or BUILTIN_MODEL_CATALOG.get(low)
    if prof is not None:
        return str(prof.get("model_type") or "").lower() == "qwen4_moe"
    if isinstance(config, dict):
        custom = (config.get("models") or {}).get("custom") or {}
        if isinstance(custom, Mapping) and raw in custom and isinstance(custom[raw], Mapping):
            return is_qwen4_model(custom[raw])
    return False


def is_vision_capable_model(
    model_alias: Any,
    *,
    config: Optional[Dict[str, Any]] = None,
) -> bool:
    """Authoritative O(1) vision-capability predicate for pre-boot `Vision? [y/N]:` gating (Spec 006 §5).

    Returns True for all 8+ multimodal VLMs (including all 3 Qwen4 models) and False for text-only LLMs
    and image-generation diffusion pipelines (`flux-klein-*`, `z-image-turbo`). Performs zero network I/O.
    """
    if model_alias is None:
        return False
    if isinstance(model_alias, Mapping):
        if model_alias.get("modality") == "image" or str(model_alias.get("model_type") or "").lower() == "diffusion_image":
            return False
        if isinstance(model_alias.get("supports_vision"), bool):
            return bool(model_alias["supports_vision"])
        if isinstance(model_alias.get("vision_capable"), bool):
            return bool(model_alias["vision_capable"])
        arch = str(model_alias.get("architecture") or "")
        if arch.endswith(("ForConditionalGeneration", "ForVision2Seq", "ImageTextToText")):
            return True
        alias_key = str(model_alias.get("alias") or model_alias.get("hf_repo_id") or "")
        return is_vision_capable_model(alias_key, config=config) if alias_key else False

    raw = str(model_alias or "").strip()
    if not raw:
        return False
    if "@" in raw and not Path(raw).expanduser().exists():
        raw = raw.split("@", 1)[0].strip()
    low = raw.lower()

    # O(1) in-memory fast-path against BUILTIN_MODEL_CATALOG (zero disk/network I/O)
    prof = BUILTIN_MODEL_CATALOG.get(raw) or BUILTIN_MODEL_CATALOG.get(low)
    if prof is None:
        for entry in BUILTIN_MODEL_CATALOG.values():
            if str(entry.get("hf_repo_id") or "").lower() == low or str(entry.get("base_hf_repo_id") or "").lower() == low:
                prof = entry
                break
            if any(str(v.get("hf_repo_id") or "").lower() == low for v in (entry.get("precision_variants") or {}).values() if isinstance(v, Mapping)):
                prof = entry
                break
    if prof is not None:
        if prof.get("modality") == "image" or str(prof.get("model_type") or "").lower() == "diffusion_image":
            return False
        if isinstance(prof.get("supports_vision"), bool):
            return bool(prof["supports_vision"])
        if isinstance(prof.get("vision_capable"), bool):
            return bool(prof["vision_capable"])
        return str(prof.get("alias") or low).lower() in VISION_CAPABLE_MODEL_ALIASES

    if low in VISION_CAPABLE_MODEL_ALIASES or is_qwen4_model(raw, config=config):
        return True

    if isinstance(config, dict):
        custom = (config.get("models") or {}).get("custom") or {}
        if isinstance(custom, Mapping) and raw in custom and isinstance(custom[raw], Mapping):
            return is_vision_capable_model(custom[raw])

    try:
        resolved = resolve_model_profile(raw, config=config)
        if resolved.get("modality") == "image" or str(resolved.get("model_type") or "").lower() == "diffusion_image":
            return False
        if isinstance(resolved.get("supports_vision"), bool):
            return bool(resolved["supports_vision"])
        if isinstance(resolved.get("vision_capable"), bool):
            return bool(resolved["vision_capable"])
        arch = str(resolved.get("architecture") or "")
        return arch.endswith(("ForConditionalGeneration", "ForVision2Seq", "ImageTextToText"))
    except Exception:
        return False


def _enrich_catalog_profile_metadata(alias: str, profile: Dict[str, Any]) -> Dict[str, Any]:
    """Populates neutral architecture_family, loader_kind, loader_class_name, is_qwen35_family, is_qwen4_family, supports_vision, and vocab_size."""
    if profile.get("modality") == "image" or profile.get("model_type") == "diffusion_image":
        profile.setdefault("architecture_family", "diffusion_image")
        profile.setdefault("loader_kind", "diffusion_pipeline")
        profile.setdefault("loader_class_name", str(profile.get("architecture") or "DiffusionPipeline"))
        profile.setdefault("is_qwen35_family", False)
        profile.setdefault("is_qwen4_family", False)
        profile.setdefault("supports_vision", False)
        profile.setdefault("vision_capable", False)
        profile.setdefault("vocab_size", None)
        return profile

    repo_or_alias = str(profile.get("hf_repo_id") or alias)
    mod_cfg, tok_cfg, _, _ = _load_local_or_cached_metadata(repo_or_alias)
    synth_mod = dict(mod_cfg)
    if profile.get("model_type") and not synth_mod.get("model_type"):
        synth_mod["model_type"] = profile["model_type"]
    if profile.get("architecture") and not synth_mod.get("architectures"):
        synth_mod["architectures"] = [profile["architecture"]]
    family_info = classify_model_family_neutral(
        repo_or_alias,
        model_config=synth_mod or None,
        tokenizer_config=tok_cfg or None,
    )
    profile.setdefault("architecture_family", family_info["architecture_family"])
    profile.setdefault("loader_kind", family_info["loader_kind"])
    profile.setdefault("loader_class_name", family_info["loader_class_name"])
    profile.setdefault("is_qwen35_family", family_info["is_qwen35_family"])
    profile.setdefault("is_qwen4_family", family_info.get("is_qwen4_family", False))
    vis_flag = bool(
        profile.get("supports_vision")
        if isinstance(profile.get("supports_vision"), bool)
        else (
            profile.get("vision_capable")
            if isinstance(profile.get("vision_capable"), bool)
            else (
                alias in VISION_CAPABLE_MODEL_ALIASES
                or str(profile.get("architecture") or family_info.get("architecture") or "").endswith(
                    ("ForConditionalGeneration", "ForVision2Seq", "ImageTextToText")
                )
            )
        )
    )
    profile.setdefault("supports_vision", vis_flag)
    profile.setdefault("vision_capable", vis_flag)
    profile.setdefault("vocab_size", family_info["vocab_size"])
    return profile


def get_model_catalog(config: Optional[Dict[str, Any]] = None) -> Dict[str, Dict[str, Any]]:
    """
    Returns the complete model catalog merging the 5 built-in daily-driver models,
    compatibility aliases, auxiliary image models, and custom user models from config.
    """
    catalog: Dict[str, Dict[str, Any]] = {
        alias: _enrich_catalog_profile_metadata(alias, copy.deepcopy(prof))
        for alias, prof in BUILTIN_MODEL_CATALOG.items()
    }
    if config and isinstance(config, dict):
        models_section = config.get("models")
        if isinstance(models_section, dict):
            custom_models = models_section.get("custom")
            if isinstance(custom_models, dict):
                for alias, entry in custom_models.items():
                    if not isinstance(entry, dict):
                        continue
                    explicit_base = entry.get("base_alias")
                    if explicit_base and str(explicit_base) in catalog:
                        base_profile = copy.deepcopy(catalog[str(explicit_base)])
                        base_profile.update(entry)
                        base_profile["alias"] = str(alias)
                    else:
                        repo_id = str(entry.get("hf_repo_id") or entry.get("local_dir") or alias)
                        mod_cfg, tok_cfg, _, _ = _load_local_or_cached_metadata(repo_id)
                        synth_mod = dict(mod_cfg)
                        if entry.get("model_type") and not synth_mod.get("model_type"):
                            synth_mod["model_type"] = entry["model_type"]
                        if entry.get("architecture") and not synth_mod.get("architectures"):
                            synth_mod["architectures"] = [entry["architecture"]]
                        family_info = classify_model_family_neutral(
                            repo_id,
                            model_config=synth_mod or None,
                            tokenizer_config=tok_cfg or None,
                        )
                        repo_lower = f"{alias} {repo_id}".lower()
                        is_large = any(sz in repo_lower for sz in ("27b", "30b", "32b", "35b", "70b", "72b"))
                        is_med = any(sz in repo_lower for sz in ("14b", "16b"))
                        preferred_gpu = "A100" if is_large else ("L4" if is_med else "T4")
                        min_vram = 34.0 if is_large else (20.0 if is_med else 13.5)
                        supported_gpus = (
                            ["A100", "A100-80GB"]
                            if is_large
                            else (["L4", "A100", "A100-80GB"] if is_med else ["T4", "L4", "A100", "A100-80GB"])
                        )
                        base_profile = {
                            "alias": str(alias),
                            "source": "custom",
                            "hf_repo_id": str(entry.get("hf_repo_id") or alias),
                            "fallback_hf_repo_id": str(entry.get("hf_repo_id") or alias),
                            "quantized_hf_repo_id": str(
                                entry.get("quantized_hf_repo_id") or entry.get("hf_repo_id") or alias
                            ),
                            "quantized_repo_ids": {"default": str(entry.get("hf_repo_id") or alias)},
                            "architecture": family_info["architecture"],
                            "model_type": family_info["model_type"],
                            "architecture_family": family_info["architecture_family"],
                            "loader_kind": family_info["loader_kind"],
                            "loader_class_name": family_info["loader_class_name"],
                            "is_qwen35_family": family_info["is_qwen35_family"],
                            "vocab_size": family_info["vocab_size"],
                            "template_family": family_info["template_family"],
                            "preferred_gpu": preferred_gpu,
                            "min_gpu_tier": "L4" if is_large else "T4",
                            "recommended_gpu_tier": preferred_gpu,
                            "supported_gpus": supported_gpus,
                            "compatible_gpus": supported_gpus,
                            "compatible_gpu_tiers": ["L4", "A100"] if is_large else ["T4", "L4", "A100"],
                            "min_vram_gb": min_vram,
                            "stop_token_ids": list(family_info["eos_token_ids"]),
                            "default_precision_by_gpu": {
                                "T4": "Q4",
                                "L4": "Q4",
                                "A100": "Q4",
                                "A100-80GB": "BF16",
                                "H100": "BF16",
                                "G4": "BF16",
                            },
                            "precision_by_gpu": {
                                "T4": "Q4",
                                "L4": "Q4",
                                "A100": "Q4",
                                "A100-80GB": "BF16",
                                "H100": "BF16",
                                "G4": "BF16",
                            },
                            "gguf_artifacts": list(entry.get("gguf_artifacts") or []),
                            "native_max_position_embeddings": int(entry.get("native_max_position_embeddings") or (32768 if is_large else 16384)),
                            "max_model_len": 32768 if is_large else 16384,
                            "max_output_tokens": 8192,
                            "storage_uri": None,
                            "description": f"Custom model profile for {alias}",
                        }
                        base_profile.update(entry)
                        base_profile["alias"] = str(alias)

                    base_profile.setdefault("hf_repo_id", str(entry.get("hf_repo_id") or alias))
                    base_profile.setdefault(
                        "quantized_hf_repo_id",
                        entry.get("quantized_hf_repo_id", base_profile["hf_repo_id"]),
                    )
                    base_profile.setdefault("compatible_gpus", base_profile.get("supported_gpus", ["T4", "L4", "A100"]))
                    base_profile.setdefault(
                        "compatible_gpu_tiers",
                        base_profile.get("compatible_gpu_tiers", ["T4", "L4", "A100"]),
                    )
                    base_profile.setdefault("precision_by_gpu", base_profile.get("default_precision_by_gpu", {}))
                    catalog[str(alias)] = _enrich_catalog_profile_metadata(str(alias), base_profile)
    return catalog


def get_merged_model_catalog(config: Optional[Dict[str, Any]] = None) -> Dict[str, Dict[str, Any]]:
    """Alias for get_model_catalog(config) returning the merged built-in + custom model catalog."""
    return get_model_catalog(config)


get_Merged_model_catalog = get_merged_model_catalog


def resolve_model_profile(
    alias_or_hf_id: str,
    config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Resolves a built-in alias, custom alias, local checkpoint directory, or HuggingFace repo ID
    into a normalized, architecture-neutral catalog profile.
    """
    catalog = get_model_catalog(config)
    query = (alias_or_hf_id or "qwen-9b").strip()
    if "@" in query and not Path(query).expanduser().exists():
        query = query.split("@", 1)[0].strip()
    if query in catalog:
        return catalog[query]

    query_lower = query.lower()
    for alias, profile in catalog.items():
        if alias.lower() == query_lower:
            return profile
        if str(profile.get("hf_repo_id", "")).lower() == query_lower:
            return profile
        if str(profile.get("quantized_hf_repo_id", "")).lower() == query_lower:
            return profile
        for q_repo in (profile.get("quantized_repo_ids") or {}).values():
            if str(q_repo).lower() == query_lower:
                return profile
        for v_entry in (profile.get("precision_variants") or {}).values():
            if isinstance(v_entry, dict) and str(v_entry.get("hf_repo_id", "")).lower() == query_lower:
                return profile
        for g_entry in (profile.get("gguf_artifacts") or []):
            if isinstance(g_entry, dict) and str(g_entry.get("hf_repo_id", "")).lower() == query_lower:
                return profile

    # Metadata-driven neutral profile construction for local checkpoints, cached repos, or arbitrary HF IDs
    mod_cfg, tok_cfg, _, _ = _load_local_or_cached_metadata(query)
    family_info = classify_model_family_neutral(
        query,
        model_config=mod_cfg or None,
        tokenizer_config=tok_cfg or None,
    )
    quant_cfg = mod_cfg.get("quantization_config") if isinstance(mod_cfg.get("quantization_config"), dict) else None

    is_gguf_query = "gguf" in query_lower or query_lower.endswith(".gguf")
    is_xl = any(sz in query_lower for sz in ("122b", "110b", "72b", "70b"))
    is_large = any(sz in query_lower for sz in ("27b", "30b", "32b", "35b"))
    is_med = any(sz in query_lower for sz in ("14b", "16b"))
    preferred_gpu = "H100" if is_xl else ("A100" if is_large else ("L4" if is_med else "T4"))
    est_w_gib = 65.0 if is_xl else (20.0 if is_large else (9.0 if is_med else 5.0))
    supported_gpus = (
        ["G4", "H100", "A100-80GB", "A100"]
        if (is_xl and is_gguf_query)
        else (
            ["G4", "H100", "A100-80GB"]
            if is_xl
            else (
                ["G4", "H100", "A100-80GB", "A100", "v6e-1", "L4"]
                if is_large
                else list(ALL_HARDWARE_TIERS)
            )
        )
    )
    compatible_gpu_tiers = ["A100-80GB", "H100", "G4"] if is_xl else (["L4", "A100"] if is_large else ["T4", "L4", "A100"])
    gguf_artifacts: List[Dict[str, Any]] = []
    if is_gguf_query:
        gguf_artifacts.append(
            {
                "variant": "custom",
                "hf_repo_id": query,
                "filename": Path(query).name if query_lower.endswith(".gguf") else None,
                "pattern": "*.gguf",
                "mmproj_filename": None,
                "disk_gib": 0.0,
                "estimated_total_gib": 0.0,
            }
        )
    return {
        "alias": query,
        "source": "local" if Path(query).expanduser().is_dir() else "hf_hub",
        "hf_repo_id": query,
        "base_hf_repo_id": query,
        "fallback_hf_repo_id": query,
        "quantized_hf_repo_id": query,
        "quantized_repo_ids": {"default": query},
        "precision_variants": {},
        "gguf_artifacts": gguf_artifacts,
        "architecture": family_info["architecture"],
        "model_type": family_info["model_type"],
        "architecture_family": family_info["architecture_family"],
        "loader_kind": family_info["loader_kind"],
        "loader_class_name": family_info["loader_class_name"],
        "is_qwen35_family": family_info["is_qwen35_family"],
        "is_qwen4_family": family_info.get("is_qwen4_family", False),
        "vocab_size": family_info["vocab_size"],
        "quantization_config": quant_cfg,
        "template_family": family_info["template_family"],
        "preferred_gpu": preferred_gpu,
        "min_gpu_tier": "A100-80GB" if is_xl else ("L4" if is_large else "T4"),
        "recommended_gpu_tier": preferred_gpu,
        "supported_gpus": supported_gpus,
        "compatible_gpus": supported_gpus,
        "supported_hardware_tiers": supported_gpus,
        "compatible_gpu_tiers": compatible_gpu_tiers,
        "weights_gb": est_w_gib,
        "gpu_weights_gib": est_w_gib,
        "stop_token_ids": list(family_info["eos_token_ids"]),
        "default_precision_by_gpu": {
            "v5e-1": "Q4",
            "T4": "Q4",
            "L4": "Q4",
            "v6e-1": "Q4",
            "A100": "Q4",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "precision_by_gpu": {
            "v5e-1": "Q4",
            "T4": "Q4",
            "L4": "Q4",
            "v6e-1": "Q4",
            "A100": "Q4",
            "A100-80GB": "BF16",
            "H100": "BF16",
            "G4": "BF16",
        },
        "native_max_position_embeddings": int(mod_cfg.get("max_position_embeddings") or (32768 if (is_large or is_xl) else 16384)),
        "max_model_len": 32768 if (is_large or is_xl) else 16384,
        "max_output_tokens": 8192,
        "storage_uri": None,
        "description": f"Custom HuggingFace model profile for {query}",
    }


def resolve_model_precision_variant(
    model_alias: str,
    precision: Optional[str] = None,
    *,
    gpu_tier: Optional[str] = None,
    config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Resolves a model alias + optional precision (or hardware tier default) strictly from declarative
    `precision_variants` (zero synthetic ratio-multiplier fabrication).
    """
    raw_alias = str(model_alias or "qwen-9b").strip()
    inline_prec: Optional[str] = None
    if "@" in raw_alias and not Path(raw_alias).expanduser().exists():
        raw_alias, inline_prec = raw_alias.split("@", 1)
        raw_alias = raw_alias.strip()
        inline_prec = inline_prec.strip() or None

    profile = resolve_model_profile(raw_alias, config=config)
    canonical_tier: Optional[str] = None
    if gpu_tier and str(gpu_tier).strip().lower() != "auto":
        canonical_tier = normalize_hardware_tier(gpu_tier, allow_auto=False)

    precision_map = profile.get("default_precision_by_gpu") or profile.get("precision_by_gpu") or {}
    variants = profile.get("precision_variants") or {}
    eff_raw_prec = precision or inline_prec
    if not eff_raw_prec and canonical_tier:
        eff_raw_prec = precision_map.get(canonical_tier)
    if not eff_raw_prec:
        eff_raw_prec = precision_map.get(profile.get("preferred_gpu", "T4"))
    if not eff_raw_prec and variants:
        eff_raw_prec = next(iter(variants.keys()))
    if not eff_raw_prec:
        eff_raw_prec = "BF16"

    norm_code = normalize_precision_code(eff_raw_prec)
    variant = variants.get(norm_code)

    if not isinstance(variant, dict):
        if profile.get("strict_precision_variants") or (variants and (precision or inline_prec)):
            allowed_precs = list(variants.keys())
            raise ValueError(
                f"Precision '{eff_raw_prec}' ({norm_code}) is not an official published checkpoint for "
                f"'{profile['alias']}'. Allowed official precisions: {allowed_precs}."
            )
        if variants:
            # No explicit precision requested and tier map didn't match; fall back to first declared variant
            first_code = next(iter(variants.keys()))
            norm_code = first_code
            variant = variants[first_code]

    if isinstance(variant, dict):
        gpu_weights_gib = float(variant.get("gpu_weights_gib", variant.get("weights_gb", 0.0)))
        disk_gib = float(variant.get("disk_gib", gpu_weights_gib))
        ple_host_ram_gib = float(variant.get("ple_host_ram_gib", 0.0) or 0.0)
        vision_weights_gib = float(variant.get("vision_weights_gib", 0.0) or 0.0)
        mtp_weights_gib = float(variant.get("mtp_weights_gib", 0.0) or 0.0)
        hf_repo_id = str(variant["hf_repo_id"])
        quant_method = str(variant["quant_method"])
        online_quant = variant.get("online_quantization")
        online_quant_cfg = copy.deepcopy(variant.get("online_quantization_config"))
        bits = int(variant.get("bits", 16 if norm_code == "BF16" else (8 if norm_code == "FP8" else 4)))
        has_mtp = bool(variant.get("has_mtp", False))
        allowed_gpus = list(variant["allowed_gpus"]) if isinstance(variant.get("allowed_gpus"), (list, tuple)) else None
    else:
        # Custom / unlisted HuggingFace repo without declared precision_variants: pass checkpoint directly to vLLM
        gpu_weights_gib = float(profile.get("gpu_weights_gib") or profile.get("weights_gb") or 0.0)
        disk_gib = float(profile.get("disk_gib") or gpu_weights_gib)
        ple_host_ram_gib = float(profile.get("ple_host_ram_gib", 0.0) or 0.0)
        vision_weights_gib = float(profile.get("vision_weights_gib", 0.0) or 0.0)
        mtp_weights_gib = float(profile.get("mtp_weights_gib", 0.0) or 0.0)
        quant_repos = profile.get("quantized_repo_ids") or {}
        hf_repo_id = str(
            quant_repos.get(str(eff_raw_prec))
            or quant_repos.get(norm_code)
            or (profile.get("hf_repo_id") if norm_code == "BF16" else profile.get("quantized_hf_repo_id"))
            or profile.get("hf_repo_id")
            or raw_alias
        )
        quant_method = (
            "bfloat16"
            if norm_code == "BF16"
            else ("nvfp4" if norm_code == "NVFP4" else ("fp8" if norm_code in ("FP8", "FP8_ONLINE") else ("mxfp4" if norm_code == "MXFP4_ONLINE" else "auto")))
        )
        online_quant = "mxfp4" if norm_code == "MXFP4_ONLINE" else ("fp8" if norm_code == "FP8_ONLINE" else None)
        online_quant_cfg = None
        bits = 16 if norm_code == "BF16" else (8 if norm_code in ("FP8", "FP8_ONLINE", "Q8") else 4)
        has_mtp = bool(profile.get("has_mtp", False))
        allowed_gpus = None

    out_variant: Dict[str, Any] = {
        "alias": profile["alias"],
        "family": profile.get("family", "qwen"),
        "precision": norm_code,
        "legacy_precision": norm_code,
        "gpu_weights_gib": gpu_weights_gib,
        "weights_gb": gpu_weights_gib,
        "ple_host_ram_gib": ple_host_ram_gib,
        "vision_weights_gib": vision_weights_gib,
        "mtp_weights_gib": mtp_weights_gib,
        "disk_gib": disk_gib,
        "hf_repo_id": hf_repo_id,
        "base_hf_repo_id": profile.get("base_hf_repo_id") or profile.get("hf_repo_id", hf_repo_id),
        "quant_method": quant_method,
        "online_quantization": online_quant,
        "online_quantization_config": online_quant_cfg,
        "bits": bits,
        "has_mtp": has_mtp,
        "source": profile.get("source", "hf_hub"),
        "storage_uri": profile.get("storage_uri"),
        "template_family": profile.get("template_family", "qwen3_chatml"),
    }
    if allowed_gpus is not None:
        out_variant["allowed_gpus"] = [str(g) for g in allowed_gpus]
    return out_variant


def _parse_compute_capability(
    compute_capability: Optional[Union[str, Sequence[int]]] = None,
) -> Optional[Tuple[int, int]]:
    """Normalizes compute capability ('sm_80', '8.0', (8, 0)) -> (major, minor) or None."""
    if compute_capability is None:
        return None
    if isinstance(compute_capability, str):
        raw = compute_capability.strip().lower()
        if not raw:
            return None
        m_sm = re.match(r"^sm_?(\d+)(\d)$", raw)
        if m_sm:
            return (int(m_sm.group(1)), int(m_sm.group(2)))
        m_dot = re.match(r"^(\d+)\.(\d+)$", raw)
        if m_dot:
            return (int(m_dot.group(1)), int(m_dot.group(2)))
        return None
    if isinstance(compute_capability, Sequence) and len(compute_capability) >= 2:
        try:
            return (int(compute_capability[0]), int(compute_capability[1]))
        except (TypeError, ValueError):
            return None
    return None


def _infer_hardware_tier_from_memory(
    avail_gb: float,
    *,
    compute_capability: Optional[Union[str, Sequence[int]]] = None,
    is_tpu: bool = False,
) -> str:
    """Classifies canonical Colab tier strictly from measured binary GiB + compute_capability.

    Never mislabels A100-80GB (79.25 GiB, sm_80) as H100 (79.25 GiB, sm_90).
    """
    vram = float(avail_gb)
    if is_tpu:
        return "v6e-1" if vram >= 24.0 else "v5e-1"
    cc = _parse_compute_capability(compute_capability)
    if vram >= 88.0 or (cc is not None and cc >= (12, 0)):
        return "G4"
    if vram >= 70.0 and cc is not None and cc >= (9, 0):
        return "H100"
    if vram >= 70.0:
        return "A100-80GB"
    if vram >= 34.0:
        return "A100"
    if cc is None and vram >= 28.0:
        return "v6e-1"
    if vram >= 20.0:
        return "L4"
    return "T4"


def _match_gguf_artifact(
    gguf_artifacts: Sequence[Mapping[str, Any]],
    *,
    requested_precision: Optional[str] = None,
    vram_total_gib: float,
    host_ram_avail_gib: float,
    disk_free_gib: Optional[float],
    require_mmproj: bool = False,
) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    """Selects the first fitting declarative GGUF artifact (preferring standalone repos over bundled ones)."""
    reasons: List[str] = []
    req_low = str(requested_precision or "").strip().lower()
    ordered = sorted(
        [dict(a) for a in gguf_artifacts if isinstance(a, Mapping)],
        key=lambda a: (
            1 if str(a.get("variant") or "").upper().endswith("_BUNDLED") or "gguf/" in str(a.get("pattern") or "").lower() else 0,
            float(a.get("disk_gib") or a.get("estimated_total_gib") or 0.0),
        ),
    )
    filtered: List[Dict[str, Any]] = []
    for art in ordered:
        var_low = str(art.get("variant") or "").lower()
        pat_low = str(art.get("pattern") or art.get("filename") or "").lower()
        if not req_low or req_low in ("auto", "gguf"):
            filtered.append(art)
        elif req_low == var_low or req_low in var_low or req_low in pat_low:
            filtered.append(art)
        elif req_low == "q4" and ("q4" in var_low or "q4" in pat_low):
            filtered.append(art)
        elif req_low == "q8" and ("q8" in var_low or "q8" in pat_low):
            filtered.append(art)
    if not filtered:
        return None, [f"No declared GGUF artifact matches requested variant '{requested_precision}'."]

    combined_budget = float(vram_total_gib) + float(host_ram_avail_gib) - 6.0
    for art in filtered:
        if require_mmproj and not str(art.get("mmproj_filename") or "").strip():
            reasons.append(
                f"GGUF {art.get('variant')} ({art.get('hf_repo_id')}): missing mmproj*.gguf multimodal projector (mmproj_filename=None)"
            )
            continue
        disk_gib = float(art.get("disk_gib") or art.get("estimated_total_gib") or 0.0)
        est_total = float(art.get("estimated_total_gib") or disk_gib)
        if disk_free_gib is not None and disk_gib > 0.0 and (disk_gib + 15.0) > float(disk_free_gib) + 1e-6:
            reasons.append(
                f"GGUF {art.get('variant')} ({art.get('hf_repo_id')}): requires {disk_gib:.2f} GiB + 15.0 GiB margin > {disk_free_gib:.2f} GiB free disk"
            )
            continue
        if est_total > 0.0 and est_total > combined_budget + 1e-6:
            reasons.append(
                f"GGUF {art.get('variant')} ({art.get('hf_repo_id')}): requires {est_total:.2f} GiB > combined VRAM+RAM budget {combined_budget:.2f} GiB ({vram_total_gib:.2f} GiB VRAM + {host_ram_avail_gib:.2f} GiB RAM - 6.0 GiB)"
            )
            continue
        return art, reasons
    return None, reasons


def select_engine_and_artifact(
    model_alias_or_repo: str,
    *,
    gpu_tier: Optional[str] = None,
    vram_total_gib: Optional[float] = None,
    host_ram_avail_gib: Optional[float] = None,
    disk_free_gib: Optional[float] = None,
    compute_capability: Optional[Union[str, Sequence[int]]] = None,
    engine_preference: Optional[str] = "auto",
    requested_precision: Optional[str] = None,
    gguf_repo_id: Optional[str] = None,
    gguf_file: Optional[str] = None,
    enable_vision: bool = False,
    config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Deterministic coarse Dual-Engine Selection Policy (FS-015 Contract 3 — zero custom KV/layer-split math).

    Selects among `'vllm'`, `'llama.cpp'`, `'diffusion'`, and `'tpu'` purely from declared artifact sizes
    and measured/canonical hardware capacities.
    """
    raw_alias = str(model_alias_or_repo or "qwen-9b").strip()
    inline_prec: Optional[str] = None
    if "@" in raw_alias and not Path(raw_alias).expanduser().exists():
        raw_alias, inline_prec = raw_alias.split("@", 1)
        raw_alias = raw_alias.strip()
        inline_prec = inline_prec.strip() or None
    eff_req_prec = requested_precision or inline_prec

    profile = resolve_model_profile(raw_alias, config=config)
    canonical_alias = str(profile["alias"])
    modality = str(profile.get("modality", "text") or "text")

    if gpu_tier and str(gpu_tier).strip().lower() != "auto":
        tier = normalize_hardware_tier(gpu_tier, allow_auto=False)
    elif vram_total_gib is not None:
        tier = _infer_hardware_tier_from_memory(
            float(vram_total_gib),
            compute_capability=compute_capability,
        )
    else:
        tier = normalize_hardware_tier(str(profile.get("preferred_gpu") or "T4"), allow_auto=False)

    tier_spec = GPU_TIER_SPECS[tier]
    eff_vram = float(vram_total_gib) if vram_total_gib is not None else float(tier_spec["usable_vram_gib"])
    eff_ram = float(host_ram_avail_gib) if host_ram_avail_gib is not None else float(tier_spec["usable_host_ram_gib"])
    eff_disk = float(disk_free_gib) if disk_free_gib is not None else None
    eff_pref_gpu = str(profile.get("preferred_gpu") or "T4")

    eff_engine_pref = normalize_engine_preference(engine_preference)
    raw_low = raw_alias.lower()
    if eff_engine_pref == "auto" and modality != "image":
        if gguf_repo_id or gguf_file or "gguf" in raw_low or raw_low.endswith(".gguf"):
            eff_engine_pref = "llama.cpp"

    # 0. Pre-flight Vision capability gate (FS-025 §3.5 / §3.6 — reject text-only models locally in <1.0s)
    if bool(enable_vision) and modality != "image" and not is_vision_capable_model(profile, config=config):
        vision_models_str = ", ".join(sorted(VISION_CAPABLE_MODEL_ALIASES))
        return {
            "compatible": False,
            "code": "vision_unsupported_model",
            "engine": None,
            "memory_placement": None,
            "alias": canonical_alias,
            "tier": tier,
            "selected_precision": eff_req_prec,
            "selected_repo": profile.get("hf_repo_id"),
            "gpu_weights_gib": float(profile.get("gpu_weights_gib") or profile.get("weights_gb") or 0.0),
            "disk_gib": float(profile.get("disk_gib") or 0.0),
            "ple_host_ram_gib": float(profile.get("ple_host_ram_gib") or 0.0),
            "engram_disk_offload": False,
            "variant": None,
            "gguf_artifact": None,
            "recommended_gpu": eff_pref_gpu,
            "diagnostic": (
                f"Model '{canonical_alias}' is text-only and does not support multimodal Vision (--vision). "
                f"Vision-capable catalog models: {vision_models_str}."
            ),
        }

    # 1. Modality / TPU short-circuits
    if modality == "image" or profile.get("model_type") == "diffusion_image":
        def_prec_map = profile.get("default_precision_by_gpu") or {}
        img_prec = str(eff_req_prec or def_prec_map.get(tier) or "fp8")
        q_repos = profile.get("quantized_repo_ids") or {}
        sel_repo = str(q_repos.get(img_prec) or profile.get("quantized_hf_repo_id") or profile["hf_repo_id"])
        return {
            "compatible": True,
            "code": "ok",
            "engine": "diffusion",
            "memory_placement": "gpu_resident",
            "alias": canonical_alias,
            "tier": tier,
            "selected_precision": img_prec,
            "selected_repo": sel_repo,
            "gpu_weights_gib": float(profile.get("gpu_weights_gib") or profile.get("weights_gb") or 8.0),
            "disk_gib": float(profile.get("disk_gib") or profile.get("weights_gb") or 8.0),
            "ple_host_ram_gib": 0.0,
            "engram_disk_offload": False,
            "variant": None,
            "gguf_artifact": None,
            "recommended_gpu": tier,
            "diagnostic": f"Selected diffusion pipeline for image model '{canonical_alias}' on {tier}.",
        }

    is_q4 = is_qwen4_model(profile, config=config)
    cuda_only = bool(profile.get("cuda_only") or is_q4)
    if tier_spec["accelerator_type"] == "TPU":
        if cuda_only or eff_engine_pref == "llama.cpp":
            valid_tiers = list(profile.get("supported_hardware_tiers") or ["G4", "H100", "A100-80GB"])
            return {
                "compatible": False,
                "code": "unsupported_hardware_tier",
                "engine": None,
                "memory_placement": None,
                "alias": canonical_alias,
                "tier": tier,
                "selected_precision": eff_req_prec,
                "selected_repo": profile.get("hf_repo_id"),
                "gpu_weights_gib": float(profile.get("gpu_weights_gib") or profile.get("weights_gb") or 0.0),
                "disk_gib": float(profile.get("disk_gib") or 0.0),
                "ple_host_ram_gib": float(profile.get("ple_host_ram_gib") or 0.0),
                "engram_disk_offload": False,
                "variant": None,
                "gguf_artifact": None,
                "recommended_gpu": valid_tiers[0] if valid_tiers else eff_pref_gpu,
                "diagnostic": (
                    f"Hardware tier '{tier}' (TPU) is not supported for '{canonical_alias}' "
                    f"(engine_preference='{eff_engine_pref}'). Use an eligible NVIDIA GPU: {valid_tiers}."
                ),
            }
        var_tpu = resolve_model_precision_variant(canonical_alias, precision=eff_req_prec, gpu_tier=tier, config=config)
        tpu_w = float(var_tpu["gpu_weights_gib"])
        if tpu_w <= eff_vram - 1.5 + 1e-6:
            return {
                "compatible": True,
                "code": "ok",
                "engine": "tpu",
                "memory_placement": "gpu_resident",
                "alias": canonical_alias,
                "tier": tier,
                "selected_precision": var_tpu["precision"],
                "selected_repo": var_tpu["hf_repo_id"],
                "gpu_weights_gib": tpu_w,
                "disk_gib": float(var_tpu["disk_gib"]),
                "ple_host_ram_gib": 0.0,
                "engram_disk_offload": False,
                "variant": var_tpu,
                "gguf_artifact": None,
                "recommended_gpu": tier,
                "diagnostic": f"TPU fit passed for '{canonical_alias}@{var_tpu['precision']}' ({tpu_w:.2f} GiB <= {eff_vram:.2f} GiB HBM on {tier}).",
            }
        return {
            "compatible": False,
            "code": "insufficient_vram",
            "engine": None,
            "memory_placement": None,
            "alias": canonical_alias,
            "tier": tier,
            "selected_precision": var_tpu["precision"],
            "selected_repo": var_tpu["hf_repo_id"],
            "gpu_weights_gib": tpu_w,
            "disk_gib": float(var_tpu["disk_gib"]),
            "ple_host_ram_gib": 0.0,
            "engram_disk_offload": False,
            "variant": var_tpu,
            "gguf_artifact": None,
            "recommended_gpu": eff_pref_gpu,
            "diagnostic": f"TPU '{tier}' ({eff_vram:.2f} GiB HBM) cannot hold '{canonical_alias}@{var_tpu['precision']}' ({tpu_w:.2f} GiB weights).",
        }

    # Helper to test a single vLLM precision variant against coarse physical fit rules (Contract 3 §3.3)
    def _check_vllm_variant(var: Mapping[str, Any]) -> Tuple[bool, bool, str]:
        prec_code = str(var.get("precision") or "")
        allowed = var.get("allowed_gpus")
        if isinstance(allowed, (list, tuple)) and allowed and tier not in allowed:
            return False, False, (
                f"vLLM {prec_code} ({var.get('hf_repo_id')}): tier '{tier}' not in allowed_gpus {list(allowed)}"
            )
        gpu_w = float(var.get("gpu_weights_gib", var.get("weights_gb", 0.0)))
        disk_g = float(var.get("disk_gib", gpu_w))
        ple_g = float(var.get("ple_host_ram_gib", 0.0) or 0.0)
        if gpu_w > 0.0 and gpu_w > (eff_vram - 1.5) + 1e-6:
            return False, False, (
                f"vLLM {prec_code} ({var.get('hf_repo_id')}): GPU weights {gpu_w:.2f} GiB > usable VRAM threshold {eff_vram - 1.5:.2f} GiB ({eff_vram:.2f} GiB total)"
            )
        if eff_disk is not None and disk_g > 0.0 and (disk_g + 15.0) > eff_disk + 1e-6:
            return False, False, (
                f"vLLM {prec_code} ({var.get('hf_repo_id')}): disk {disk_g:.2f} GiB + 15.0 GiB safety margin > {eff_disk:.2f} GiB free disk"
            )
        engram_disk = False
        if ple_g > 0.0 and (ple_g + 4.0) > eff_ram + 1e-6:
            # Allow Qwen4 native disk_offload escape hatch if disk can absorb it; else fail
            if eff_disk is None or (disk_g + 15.0) <= eff_disk + 1e-6:
                engram_disk = True
            else:
                return False, False, (
                    f"vLLM {prec_code}: PLE host RAM {ple_g:.2f} GiB + 4.0 GiB margin > {eff_ram:.2f} GiB available host RAM"
                )
        return True, engram_disk, "ok"

    def _build_vllm_success(var: Mapping[str, Any], engram_disk: bool) -> Dict[str, Any]:
        ple_g = float(var.get("ple_host_ram_gib", 0.0) or 0.0)
        placement = "gpu_with_cpu_ple_offload" if (bool(profile.get("ple_offload")) or ple_g > 0.0) else "gpu_resident"
        gpu_w = float(var.get("gpu_weights_gib", var.get("weights_gb", 0.0)))
        disk_g = float(var.get("disk_gib", gpu_w))
        return {
            "compatible": True,
            "code": "ok",
            "engine": "vllm",
            "memory_placement": placement,
            "alias": canonical_alias,
            "tier": tier,
            "selected_precision": str(var["precision"]),
            "selected_repo": str(var["hf_repo_id"]),
            "gpu_weights_gib": gpu_w,
            "disk_gib": disk_g,
            "ple_host_ram_gib": ple_g,
            "engram_disk_offload": engram_disk,
            "variant": dict(var),
            "gguf_artifact": None,
            "recommended_gpu": tier,
            "diagnostic": (
                f"Selected native vLLM for '{canonical_alias}@{var['precision']}' on {tier} "
                f"({gpu_w:.2f} GiB GPU weights <= {eff_vram:.2f} GiB VRAM, placement={placement})."
            ),
        }

    def _build_gguf_success(art: Mapping[str, Any]) -> Dict[str, Any]:
        disk_g = float(art.get("disk_gib") or art.get("estimated_total_gib") or 0.0)
        est_tot = float(art.get("estimated_total_gib") or disk_g)
        is_ple_q4 = bool(profile.get("ple_offload") or is_q4)
        placement = (
            "hybrid_gpu_cpu_offload"
            if (is_ple_q4 or est_tot <= 0.0 or eff_vram <= 0.0 or est_tot > (eff_vram - 2.0) + 1e-6)
            else "gpu_resident"
        )
        return {
            "compatible": True,
            "code": "ok",
            "engine": "llama.cpp",
            "memory_placement": placement,
            "alias": canonical_alias,
            "tier": tier,
            "selected_precision": str(art.get("variant") or "GGUF"),
            "selected_repo": str(art.get("hf_repo_id") or gguf_repo_id or profile["hf_repo_id"]),
            "gpu_weights_gib": est_tot,
            "disk_gib": disk_g,
            "ple_host_ram_gib": 0.0,
            "engram_disk_offload": False,
            "variant": None,
            "gguf_artifact": dict(art),
            "recommended_gpu": tier,
            "diagnostic": (
                f"Selected native llama.cpp (llama-server --fit on) for '{canonical_alias}' "
                f"({art.get('hf_repo_id')} / {art.get('filename') or art.get('pattern') or art.get('variant')}, "
                f"{est_tot:.2f} GiB total, placement={placement}) on {tier} "
                f"({eff_vram:.2f} GiB VRAM + {eff_ram:.2f} GiB host RAM)."
            ),
        }

    def _evaluate_llama_cpp(explicit_only: bool = False) -> Tuple[Optional[Dict[str, Any]], List[str]]:
        if gguf_repo_id or gguf_file:
            explicit_repo = str(gguf_repo_id or profile.get("hf_repo_id") or raw_alias).strip()
            # Inherit verified sizes/mmproj if this matches a declared catalog GGUF artifact
            matched_decl = None
            for cand in (profile.get("gguf_artifacts") or []):
                if str(cand.get("hf_repo_id") or "").lower() == explicit_repo.lower():
                    if not gguf_file or gguf_file == cand.get("filename") or gguf_file == cand.get("pattern"):
                        matched_decl = cand
                        break
            art = {
                "variant": str(eff_req_prec or (matched_decl or {}).get("variant") or "custom"),
                "hf_repo_id": explicit_repo,
                "filename": gguf_file if (gguf_file and "*" not in gguf_file and "?" not in gguf_file) else (matched_decl or {}).get("filename"),
                "pattern": gguf_file if (gguf_file and ("*" in gguf_file or "?" in gguf_file)) else ((matched_decl or {}).get("pattern") or "*.gguf"),
                "mmproj_filename": (matched_decl or {}).get("mmproj_filename") if enable_vision else None,
                "disk_gib": float((matched_decl or {}).get("disk_gib") or 0.0),
                "estimated_total_gib": float((matched_decl or {}).get("estimated_total_gib") or 0.0),
            }
            fit_art, reasons = _match_gguf_artifact(
                [art],
                requested_precision=None,
                vram_total_gib=eff_vram,
                host_ram_avail_gib=eff_ram,
                disk_free_gib=eff_disk,
                require_mmproj=bool(enable_vision and matched_decl is not None),
            )
            if fit_art is not None:
                return _build_gguf_success(fit_art), reasons
            return None, reasons

        decl_ggufs = list(profile.get("gguf_artifacts") or [])
        if not decl_ggufs:
            return None, [f"No GGUF artifact declared for '{canonical_alias}'. Supply --gguf-repo / --gguf-file to run via llama.cpp."]
        # Without explicit --gguf-repo/--gguf-file, respect model's supported_hardware_tiers when strict
        sup_tiers = list(profile.get("supported_hardware_tiers") or [])
        if not explicit_only and (is_q4 or profile.get("strict_precision_variants")) and sup_tiers and tier not in sup_tiers:
            return None, [
                f"Hardware tier '{tier}' is outside supported tiers {sup_tiers} for '{canonical_alias}'."
            ]
        fit_art, reasons = _match_gguf_artifact(
            decl_ggufs,
            requested_precision=eff_req_prec,
            vram_total_gib=eff_vram,
            host_ram_avail_gib=eff_ram,
            disk_free_gib=eff_disk,
            require_mmproj=bool(enable_vision),
        )
        if fit_art is not None:
            return _build_gguf_success(fit_art), reasons
        return None, reasons

    def _ordered_vllm_candidates(*, include_online: bool = True, only_online: bool = False) -> List[Dict[str, Any]]:
        variants = profile.get("precision_variants") or {}
        if not variants:
            var = resolve_model_precision_variant(canonical_alias, precision=eff_req_prec, gpu_tier=tier, config=config)
            is_on = var.get("online_quantization") is not None
            if only_online and not is_on:
                return []
            if not include_online and is_on:
                return []
            return [var]

        if eff_req_prec:
            var = resolve_model_precision_variant(canonical_alias, precision=eff_req_prec, gpu_tier=tier, config=config)
            is_on = var.get("online_quantization") is not None
            if only_online and not is_on:
                return []
            if not include_online and is_on:
                return []
            return [var]

        # Deterministic quality order: tier default first (if declared), then FP8 -> NVFP4 -> Q4 -> BF16 -> MXFP4_ONLINE -> FP8_ONLINE
        def_map = profile.get("default_precision_by_gpu") or {}
        order: List[str] = []
        tier_def = def_map.get(tier)
        if tier_def:
            try:
                norm_def = normalize_precision_code(tier_def)
                if norm_def in variants:
                    order.append(norm_def)
            except ValueError:
                pass
        for code in ("FP8", "NVFP4", "Q4", "BF16", "MXFP4_ONLINE", "FP8_ONLINE"):
            if code in variants and code not in order:
                order.append(code)
        for code in variants.keys():
            if code not in order:
                order.append(code)

        cands: List[Dict[str, Any]] = []
        for code in order:
            var = resolve_model_precision_variant(canonical_alias, precision=code, gpu_tier=tier, config=config)
            is_on = var.get("online_quantization") is not None
            if only_online and not is_on:
                continue
            if not include_online and is_on:
                continue
            cands.append(var)
        return cands

    failure_reasons: List[str] = []

    # Rule 1: Explicit llama.cpp / GGUF
    if eff_engine_pref == "llama.cpp":
        res, reasons = _evaluate_llama_cpp(explicit_only=bool(gguf_repo_id or gguf_file))
        if res is not None:
            return res
        failure_reasons.extend(reasons)
        all_missing_mmproj = bool(
            enable_vision
            and failure_reasons
            and any("mmproj" in str(r).lower() for r in failure_reasons)
            and all("mmproj" in str(r).lower() for r in failure_reasons)
        )
        remedy_text = (
            f"Remedies: omit `--engine llama.cpp` (use `--engine auto` or `--engine vllm` for verified vision-bearing vLLM weights on an eligible GPU such as {eff_pref_gpu}), "
            f"choose a GGUF model with a verified mmproj projector (e.g., qwen3.8-27b, qwen-27b, qwen-35b-moe, qwen-122b-moe, qwen4-cyberfrost-35b), or pass `--no-vision`."
            if all_missing_mmproj
            else f"Remedies: supply a smaller GGUF via --gguf-repo/--gguf-file or select a higher tier (e.g. {eff_pref_gpu})."
        )
        return {
            "compatible": False,
            "code": "missing_mmproj" if all_missing_mmproj else "insufficient_resources",
            "engine": None,
            "memory_placement": None,
            "alias": canonical_alias,
            "tier": tier,
            "selected_precision": eff_req_prec,
            "selected_repo": gguf_repo_id or profile.get("hf_repo_id"),
            "gpu_weights_gib": float(profile.get("gpu_weights_gib") or profile.get("weights_gb") or 0.0),
            "disk_gib": float(profile.get("disk_gib") or 0.0),
            "ple_host_ram_gib": 0.0,
            "engram_disk_offload": False,
            "variant": None,
            "gguf_artifact": None,
            "recommended_gpu": eff_pref_gpu,
            "diagnostic": (
                f"Requested llama.cpp GGUF path cannot run '{canonical_alias}'"
                + (" with Vision ON (--vision)" if enable_vision else "")
                + f" on {tier} "
                f"(VRAM={eff_vram:.2f} GiB, RAM={eff_ram:.2f} GiB"
                + (f", disk_free={eff_disk:.2f} GiB" if eff_disk is not None else "")
                + f"): {'; '.join(failure_reasons)}. "
                f"{remedy_text}"
            ),
        }

    # Rule 2: Explicit vLLM (never silently falls back to llama.cpp or PyTorch)
    if eff_engine_pref == "vllm":
        for var in _ordered_vllm_candidates(include_online=True):
            ok, engram_disk, reason = _check_vllm_variant(var)
            if ok:
                return _build_vllm_success(var, engram_disk)
            failure_reasons.append(reason)
        rec_gpu = eff_pref_gpu
        if eff_req_prec:
            try:
                v_req = resolve_model_precision_variant(canonical_alias, precision=eff_req_prec, gpu_tier=tier, config=config)
                ag = v_req.get("allowed_gpus")
                if isinstance(ag, list) and ag:
                    rec_gpu = str(ag[0])
            except ValueError:
                pass
        return {
            "compatible": False,
            "code": "insufficient_vram",
            "engine": None,
            "memory_placement": None,
            "alias": canonical_alias,
            "tier": tier,
            "selected_precision": eff_req_prec,
            "selected_repo": profile.get("hf_repo_id"),
            "gpu_weights_gib": float(profile.get("gpu_weights_gib") or profile.get("weights_gb") or 0.0),
            "disk_gib": float(profile.get("disk_gib") or 0.0),
            "ple_host_ram_gib": float(profile.get("ple_host_ram_gib") or 0.0),
            "engram_disk_offload": False,
            "variant": None,
            "gguf_artifact": None,
            "recommended_gpu": rec_gpu,
            "diagnostic": (
                f"Requested native vLLM path cannot run '{canonical_alias}'"
                + (f"@{eff_req_prec}" if eff_req_prec else "")
                + f" on {tier} (VRAM={eff_vram:.2f} GiB, RAM={eff_ram:.2f} GiB"
                + (f", disk_free={eff_disk:.2f} GiB" if eff_disk is not None else "")
                + f"): {'; '.join(failure_reasons)}. "
                f"Remedies: select a higher GPU tier (e.g. {rec_gpu}), a smaller quantized variant, or `--engine llama.cpp` with a GGUF artifact."
            ),
        }

    # Rule 3: Automatic engine selection ("auto")
    if eff_req_prec:
        # Check whether explicit precision names a declared GGUF variant (e.g., Q4_K_M / Q8_0) not in precision_variants
        variants = profile.get("precision_variants") or {}
        gguf_var_names = {str(a.get("variant") or "").upper() for a in (profile.get("gguf_artifacts") or [])}
        if eff_req_prec.upper() in gguf_var_names and eff_req_prec.upper() not in variants:
            res, reasons = _evaluate_llama_cpp(explicit_only=False)
            if res is not None:
                return res
            failure_reasons.extend(reasons)
        else:
            # Explicit vLLM precision (e.g. @BF16, @FP8, @NVFP4, @MXFP4_ONLINE): enforce strictly (zero silent swap)
            var = resolve_model_precision_variant(canonical_alias, precision=eff_req_prec, gpu_tier=tier, config=config)
            ok, engram_disk, reason = _check_vllm_variant(var)
            if ok:
                return _build_vllm_success(var, engram_disk)
            failure_reasons.append(reason)
            ag = var.get("allowed_gpus")
            rec_gpu = str(ag[0]) if (isinstance(ag, list) and ag) else eff_pref_gpu
            return {
                "compatible": False,
                "code": "insufficient_vram",
                "engine": None,
                "memory_placement": None,
                "alias": canonical_alias,
                "tier": tier,
                "selected_precision": var["precision"],
                "selected_repo": var["hf_repo_id"],
                "gpu_weights_gib": float(var["gpu_weights_gib"]),
                "disk_gib": float(var["disk_gib"]),
                "ple_host_ram_gib": float(var["ple_host_ram_gib"]),
                "engram_disk_offload": False,
                "variant": var,
                "gguf_artifact": None,
                "recommended_gpu": rec_gpu,
                "diagnostic": (
                    f"Precision '{var['precision']}' for '{canonical_alias}' is incompatible with {tier} "
                    f"(VRAM={eff_vram:.2f} GiB, RAM={eff_ram:.2f} GiB): {reason}. "
                    f"Recommended GPU tier: {rec_gpu}."
                ),
            }
    else:
        # Step 3.1: Pre-quantized / native vLLM variants first (fast VRAM-resident / PLE-offload path)
        for var in _ordered_vllm_candidates(include_online=False):
            ok, engram_disk, reason = _check_vllm_variant(var)
            if ok:
                return _build_vllm_success(var, engram_disk)
            failure_reasons.append(reason)

        # Step 3.2: Declared llama.cpp GGUF artifacts (oversized hybrid GPU + High-RAM CPU offload path)
        res, gguf_reasons = _evaluate_llama_cpp(explicit_only=False)
        if res is not None:
            return res
        failure_reasons.extend(gguf_reasons)

        # Step 3.3: Online-quantized vLLM variants (e.g. MXFP4_ONLINE) if no standalone GGUF fit
        for var in _ordered_vllm_candidates(include_online=True, only_online=True):
            ok, engram_disk, reason = _check_vllm_variant(var)
            if ok:
                return _build_vllm_success(var, engram_disk)
            failure_reasons.append(reason)

    sup_tiers = list(profile.get("supported_hardware_tiers") or [eff_pref_gpu])
    rec_gpu = sup_tiers[0] if sup_tiers else eff_pref_gpu
    return {
        "compatible": False,
        "code": "insufficient_resources",
        "engine": None,
        "memory_placement": None,
        "alias": canonical_alias,
        "tier": tier,
        "selected_precision": eff_req_prec,
        "selected_repo": profile.get("hf_repo_id"),
        "gpu_weights_gib": float(profile.get("gpu_weights_gib") or profile.get("weights_gb") or 0.0),
        "disk_gib": float(profile.get("disk_gib") or 0.0),
        "ple_host_ram_gib": float(profile.get("ple_host_ram_gib") or 0.0),
        "engram_disk_offload": False,
        "variant": None,
        "gguf_artifact": None,
        "recommended_gpu": rec_gpu,
        "diagnostic": (
            f"Neither native vLLM nor llama.cpp can physically fit '{canonical_alias}' on {tier} "
            f"(VRAM={eff_vram:.2f} GiB, host RAM={eff_ram:.2f} GiB"
            + (f", free disk={eff_disk:.2f} GiB" if eff_disk is not None else "")
            + f"): {'; '.join(failure_reasons)}. "
            f"Remedies: supply a GGUF checkpoint via --gguf-repo/--gguf-file, choose a smaller model/variant, "
            f"or request an eligible GPU tier ({', '.join(sup_tiers)})."
        ),
    }


def route_gpu_for_model_alias(
    model_alias: str,
    agent_count: int = 1,
    gpu_override: Optional[str] = None,
    requested_gpu: Optional[str] = None,
    config: Optional[Dict[str, Any]] = None,
    *,
    precision: Optional[str] = None,
    engine_preference: Optional[str] = None,
    enable_vision: bool = False,
) -> Dict[str, Any]:
    """Purely declarative pre-boot GPU tier selection (zero KV/concurrency solver math)."""
    raw_alias = str(model_alias or "qwen-9b").strip()
    inline_prec: Optional[str] = None
    if "@" in raw_alias and not Path(raw_alias).expanduser().exists():
        raw_alias, inline_prec = raw_alias.split("@", 1)
        raw_alias = raw_alias.strip()
        inline_prec = inline_prec.strip() or None
    eff_precision = precision or inline_prec

    profile = resolve_model_profile(raw_alias, config=config)
    preferred_gpu = normalize_hardware_tier(profile.get("preferred_gpu", "T4"), allow_auto=False)
    eff_override = gpu_override or requested_gpu

    if eff_override and str(eff_override).strip().lower() != "auto":
        effective_gpu = normalize_hardware_tier(str(eff_override), allow_auto=False)
    elif eff_precision:
        var_check = resolve_model_precision_variant(profile["alias"], precision=eff_precision, config=config)
        allowed_var_gpus = var_check.get("allowed_gpus")
        req_w = float(var_check["gpu_weights_gib"])
        effective_gpu = preferred_gpu
        if isinstance(allowed_var_gpus, list) and allowed_var_gpus and effective_gpu not in allowed_var_gpus:
            ascending_allowed = sorted(
                [t for t in allowed_var_gpus if t in GPU_TIER_SPECS],
                key=lambda t: (float(GPU_TIER_SPECS[t]["usable_vram_gib"]), int(GPU_TIER_SPECS[t]["rank"])),
            )
            if ascending_allowed:
                effective_gpu = ascending_allowed[0]
        elif float(GPU_TIER_SPECS[effective_gpu]["usable_vram_gib"]) < req_w + 1.5:
            ascending_tiers = sorted(
                ALL_HARDWARE_TIERS,
                key=lambda t: (float(GPU_TIER_SPECS[t]["usable_vram_gib"]), int(GPU_TIER_SPECS[t]["rank"])),
            )
            gpu_candidates = [
                t for t in ascending_tiers
                if GPU_TIER_SPECS[t]["accelerator_type"] == "GPU"
                and float(GPU_TIER_SPECS[t]["usable_vram_gib"]) >= req_w + 1.5
            ]
            if gpu_candidates:
                effective_gpu = gpu_candidates[0]
    else:
        effective_gpu = preferred_gpu

    tier_spec = GPU_TIER_SPECS[effective_gpu]
    selection = select_engine_and_artifact(
        raw_alias,
        gpu_tier=effective_gpu,
        engine_preference=engine_preference or "auto",
        requested_precision=eff_precision,
        enable_vision=bool(enable_vision),
        config=config,
    )
    return {
        "model_alias": profile["alias"],
        "hf_repo_id": profile["hf_repo_id"],
        "resolved_checkpoint_repo_id": selection.get("selected_repo") or profile["hf_repo_id"],
        "gpu_tier": effective_gpu,
        "recommended_gpu": effective_gpu,
        "accelerator_type": tier_spec["accelerator_type"],
        "memory_type": tier_spec["memory_type"],
        "target_vram_gb": float(tier_spec["usable_vram_gib"]),
        "nominal_vram_gb": float(tier_spec["nominal_vram_gb"]),
        "weights_gb": float(selection.get("gpu_weights_gib") or 0.0),
        "gpu_weights_gib": float(selection.get("gpu_weights_gib") or 0.0),
        "engine": selection.get("engine"),
        "memory_placement": selection.get("memory_placement"),
        "precision": selection.get("selected_precision"),
        "normalized_precision": selection.get("selected_precision"),
        "agent_count": max(1, int(agent_count)),
        "storage_uri": profile.get("storage_uri"),
        "template_family": profile.get("template_family", "qwen3_chatml"),
    }


def _check_hardware_tier_and_precision_eligibility(
    profile: Mapping[str, Any],
    variant_info: Optional[Mapping[str, Any]],
    gpu_tier: str,
) -> Optional[str]:
    """Enforces factual hardware tier & precision eligibility (CUDA-only, supported_hardware_tiers, variant allowed_gpus).

    Returns `None` when eligible, or an actionable plain-English failure diagnostic when incompatible.
    """
    if gpu_tier not in GPU_TIER_SPECS:
        return None
    tier_spec = GPU_TIER_SPECS[gpu_tier]
    alias = str(profile.get("alias") or "unknown")
    is_q4 = is_qwen4_model(profile)
    cuda_only = bool(profile.get("cuda_only") or is_q4)
    supported_tiers = list(profile.get("supported_hardware_tiers") or profile.get("supported_gpus") or [])
    allowed_precisions = list((profile.get("precision_variants") or {}).keys())

    if cuda_only and tier_spec.get("accelerator_type") == "TPU":
        valid_str = ", ".join(supported_tiers) if supported_tiers else "G4, H100, A100-80GB"
        return (
            f"Hardware tier '{gpu_tier}' (TPU) is not supported for '{alias}': CUDA-only models require "
            f"an eligible NVIDIA Colab GPU ({valid_str})."
        )

    if (is_q4 or profile.get("strict_precision_variants")) and supported_tiers and gpu_tier not in supported_tiers:
        valid_str = ", ".join(supported_tiers)
        prec_str = ", ".join(allowed_precisions) if allowed_precisions else "default"
        return (
            f"Hardware tier '{gpu_tier}' ({tier_spec['usable_vram_gib']:.2f} GiB {tier_spec['memory_type']}) is incompatible "
            f"with '{alias}'. Valid GPU tier(s): [{valid_str}] (supported precisions: [{prec_str}])."
        )

    if isinstance(variant_info, Mapping):
        allowed_gpus = variant_info.get("allowed_gpus")
        if isinstance(allowed_gpus, (list, tuple)) and allowed_gpus and gpu_tier not in allowed_gpus:
            prec = str(variant_info.get("precision") or "")
            allowed_str = ", ".join(str(g) for g in allowed_gpus)
            hint = ""
            if "G4" in allowed_gpus and len(allowed_gpus) == 1:
                hint = " G4 (96 GB Blackwell) is required for this precision."
            if gpu_tier in supported_tiers and "FP8" in (profile.get("precision_variants") or {}):
                hint += f" Use '{alias}@FP8' to run on {gpu_tier}."
            return (
                f"Precision '{prec}' for '{alias}' is not eligible on '{gpu_tier}' "
                f"({tier_spec['usable_vram_gib']:.2f} GiB). Allowed GPU tier(s) for {prec}: [{allowed_str}].{hint}"
            )
    return None


def verify_vram_compatibility(
    model_alias: str,
    available_vram_gb: float | str = 16.0,
    config: Optional[Dict[str, Any]] = None,
    *,
    active_gpu_tier: Optional[str] = None,
    agent_count: int = 1,
    precision: Optional[str] = None,
    engine_preference: Optional[str] = None,
    gguf_repo_id: Optional[str] = None,
    gguf_file: Optional[str] = None,
    host_ram_avail_gib: Optional[float] = None,
    disk_free_gib: Optional[float] = None,
    compute_capability: Optional[Union[str, Sequence[int]]] = None,
    enable_vision: bool = False,
) -> Dict[str, Any]:
    """Coarse declarative dual-engine pre-flight compatibility check (zero custom KV math, zero precision-stepping loop)."""
    raw_alias = str(model_alias or "qwen-9b").strip()
    inline_prec: Optional[str] = None
    if "@" in raw_alias and not Path(raw_alias).expanduser().exists():
        raw_alias, inline_prec = raw_alias.split("@", 1)
        raw_alias = raw_alias.strip()
        inline_prec = inline_prec.strip() or None
    explicit_precision = precision or inline_prec

    profile = resolve_model_profile(raw_alias, config=config)
    preferred_gpu = str(profile.get("preferred_gpu") or "T4")

    if isinstance(available_vram_gb, str):
        canonical_tier = normalize_hardware_tier(available_vram_gb, allow_auto=False)
        active_gpu_tier = active_gpu_tier or canonical_tier
        avail = float(GPU_TIER_SPECS[canonical_tier]["usable_vram_gib"])
    else:
        avail = float(available_vram_gb)

    if active_gpu_tier:
        try:
            inferred_gpu = normalize_hardware_tier(active_gpu_tier, allow_auto=False)
        except ValueError:
            inferred_gpu = active_gpu_tier.strip().upper()
    else:
        inferred_gpu = _infer_hardware_tier_from_memory(avail, compute_capability=compute_capability)

    tier_spec = GPU_TIER_SPECS.get(inferred_gpu, GPU_TIER_SPECS["T4"])
    sel = select_engine_and_artifact(
        raw_alias,
        gpu_tier=inferred_gpu if inferred_gpu in GPU_TIER_SPECS else None,
        vram_total_gib=avail,
        host_ram_avail_gib=host_ram_avail_gib,
        disk_free_gib=disk_free_gib,
        compute_capability=compute_capability,
        engine_preference=engine_preference or "auto",
        requested_precision=explicit_precision,
        gguf_repo_id=gguf_repo_id,
        gguf_file=gguf_file,
        enable_vision=enable_vision,
        config=config,
    )
    weights_gb = float(sel.get("gpu_weights_gib") or 0.0)
    selected_precision = sel.get("selected_precision")
    selected_repo = str(sel.get("selected_repo") or profile.get("quantized_hf_repo_id") or profile.get("hf_repo_id") or raw_alias)
    compatible = bool(sel.get("compatible"))

    return {
        "compatible": compatible,
        "code": str(sel.get("code") or ("ok" if compatible else "insufficient_resources")),
        "action": "hot_swap_or_load" if compatible else "provision_supported_gpu_tier",
        "active_model": profile["alias"] if compatible else None,
        "requested_alias": profile["alias"],
        "requested_model": profile["alias"],
        "tier": inferred_gpu,
        "inferred_gpu_tier": inferred_gpu,
        "available_vram_gb": avail,
        "required_min_vram_gb": round(weights_gb, 2),
        "weights_gb": weights_gb,
        "gpu_weights_gib": weights_gb,
        "recommended_gpu": str(sel.get("recommended_gpu") or (inferred_gpu if compatible else preferred_gpu)),
        "preferred_gpu": preferred_gpu,
        "accelerator_type": tier_spec["accelerator_type"],
        "memory_type": tier_spec["memory_type"],
        "selected_precision": selected_precision,
        "normalized_precision": selected_precision,
        "selected_repo": selected_repo,
        "quantized_hf_repo_id": str(profile.get("quantized_hf_repo_id") or selected_repo),
        "resolved_checkpoint_repo_id": selected_repo,
        "engine": sel.get("engine"),
        "memory_placement": sel.get("memory_placement"),
        "variant": sel.get("variant"),
        "gguf_artifact": sel.get("gguf_artifact"),
        "agent_count": max(1, int(agent_count)),
        "fallback_alias": None,
        "diagnostic": str(sel.get("diagnostic") or ""),
    }


def validate_model_gpu_compatibility(
    model_alias: str,
    gpu_tier: str = "T4",
    custom_models: Optional[Dict[str, Dict[str, Any]]] = None,
    config: Optional[Dict[str, Any]] = None,
    **kwargs: Any,
) -> Tuple[bool, str]:
    """
    Validates whether `model_alias` can run on `gpu_tier` across all 8 Colab GPU/TPU tiers.
    Returns `(compatible: bool, diagnostic: str)`.
    """
    eff_cfg = config if isinstance(config, dict) else ({"models": {"custom": custom_models}} if custom_models else None)
    norm_gpu = normalize_hardware_tier(gpu_tier or "T4", allow_auto=False)
    res = verify_vram_compatibility(
        model_alias=model_alias,
        available_vram_gb=norm_gpu,
        config=eff_cfg,
        active_gpu_tier=norm_gpu,
        **kwargs,
    )
    return bool(res.get("compatible")), str(res.get("diagnostic") or "")


def select_optimal_gpu_tier(
    model_alias: str,
    requested_gpu: str = "auto",
    custom_models: Optional[Dict[str, Dict[str, Any]]] = None,
    config: Optional[Dict[str, Any]] = None,
    *,
    engine_preference: Optional[str] = None,
    gguf_repo_id: Optional[str] = None,
    gguf_file: Optional[str] = None,
) -> str:
    """
    Selects the optimal Colab hardware tier across all 8 GPU/TPU tiers for `model_alias`.
    Raises `ValueError` if an explicit `requested_gpu` is unrecognized or incompatible.
    """
    eff_cfg = config if isinstance(config, dict) else ({"models": {"custom": custom_models}} if custom_models else None)
    profile = resolve_model_profile(model_alias, eff_cfg)
    norm_gpu = normalize_hardware_tier(requested_gpu, allow_auto=True)
    if norm_gpu == "auto":
        pref = str(profile.get("recommended_gpu_tier") or profile.get("preferred_gpu") or "T4")
        raw_alias = str(model_alias or "").strip()
        if "@" in raw_alias and not Path(raw_alias).expanduser().exists():
            _, inline_prec = raw_alias.split("@", 1)
            if inline_prec.strip():
                var_info = resolve_model_precision_variant(profile["alias"], precision=inline_prec.strip(), config=eff_cfg)
                allowed_gpus = var_info.get("allowed_gpus")
                if isinstance(allowed_gpus, list) and allowed_gpus and pref not in allowed_gpus:
                    return str(allowed_gpus[0])
                req_w = float(var_info.get("gpu_weights_gib", 0.0))
                if pref in GPU_TIER_SPECS and float(GPU_TIER_SPECS[pref]["usable_vram_gib"]) < req_w + 1.5:
                    asc = sorted(
                        ALL_HARDWARE_TIERS,
                        key=lambda t: (float(GPU_TIER_SPECS[t]["usable_vram_gib"]), int(GPU_TIER_SPECS[t]["rank"])),
                    )
                    cands = [
                        t for t in asc
                        if GPU_TIER_SPECS[t]["accelerator_type"] == "GPU"
                        and float(GPU_TIER_SPECS[t]["usable_vram_gib"]) >= req_w + 1.5
                    ]
                    if cands:
                        return cands[0]
        return pref

    ok, diag = validate_model_gpu_compatibility(
        model_alias,
        norm_gpu,
        custom_models=custom_models,
        config=eff_cfg,
        engine_preference=engine_preference,
        gguf_repo_id=gguf_repo_id,
        gguf_file=gguf_file,
    )
    if not ok:
        raise ValueError(diag)
    return norm_gpu


def _resolve_gguf_slot_variant(
    raw_alias_or_spec: str,
    raw_precision: Optional[str],
    *,
    config: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """Resolves a declared GGUF artifact variant (e.g. Q4_K_M, Q8_0, Q8_0_BUNDLED) when it is not a vLLM precision."""
    if not raw_precision:
        return None
    prec_str = str(raw_precision).strip()
    if not prec_str:
        return None
    base_alias = str(raw_alias_or_spec or "").strip()
    if "@" in base_alias and not Path(base_alias).expanduser().exists():
        base_alias, _ = base_alias.split("@", 1)
        base_alias = base_alias.strip()
    profile = resolve_model_profile(base_alias, config=config)
    variants = profile.get("precision_variants") or {}
    prec_up = prec_str.upper()
    if prec_up in variants:
        return None
    for art in profile.get("gguf_artifacts") or []:
        if not isinstance(art, Mapping):
            continue
        art_var = str(art.get("variant") or "").strip()
        if art_var and art_var.upper() == prec_up:
            est_w = round(float(art.get("estimated_total_gib") or art.get("disk_gib") or profile.get("weights_gb") or 0.0), 2)
            return {
                "alias": profile["alias"],
                "precision": art_var,
                "explicit_precision": art_var,
                "hf_repo_id": str(art.get("hf_repo_id") or profile.get("hf_repo_id") or profile["alias"]),
                "quant_method": "gguf",
                "gpu_weights_gib": est_w,
                "weights_gb": est_w,
                "min_vram_gb": est_w,
                "ple_host_ram_gib": 0.0,
                "disk_gib": round(float(art.get("disk_gib") or est_w), 2),
                "template_family": str(profile.get("template_family", "qwen3_chatml")),
                "source": str(profile.get("source", "hf_hub")),
                "storage_uri": profile.get("storage_uri"),
                "allowed_gpus": None,
                "engine": "llama.cpp",
                "gguf_artifact": dict(art),
            }
    return None


def _parse_stack_slot_spec(
    item: str | Dict[str, Any],
    *,
    gpu_tier: Optional[str] = None,
    slot_index: int = 0,
    config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    if isinstance(item, str):
        cleaned = item.strip()
        if not cleaned:
            raise ValueError("Empty model specification in stack.")
        explicit_prec: Optional[str] = None
        if "@" in cleaned and not Path(cleaned).expanduser().exists():
            _, inline_p = cleaned.split("@", 1)
            explicit_prec = inline_p.strip() or None
        role = "primary" if slot_index == 0 else f"slot_{slot_index + 1}"
        gguf_resolved = _resolve_gguf_slot_variant(cleaned, explicit_prec, config=config)
        if gguf_resolved is not None:
            gguf_resolved["role"] = role
            return gguf_resolved
        resolved = resolve_model_precision_variant(cleaned, gpu_tier=gpu_tier, config=config)
        resolved["role"] = role
        resolved["explicit_precision"] = explicit_prec
        return resolved
    if isinstance(item, dict):
        raw_alias = str(item.get("alias") or item.get("model") or item.get("model_alias") or "").strip()
        if not raw_alias:
            raise ValueError(f"Stack model dict missing 'alias': {item}")
        raw_prec = item.get("precision")
        if "explicit_precision" in item:
            explicit_prec = str(item["explicit_precision"]).strip() if item.get("explicit_precision") else None
        elif raw_prec:
            explicit_prec = str(raw_prec).strip() or None
        elif "@" in raw_alias and not Path(raw_alias).expanduser().exists():
            _, inline_p = raw_alias.split("@", 1)
            explicit_prec = inline_p.strip() or None
        else:
            explicit_prec = None
        role = str(item.get("role") or ("primary" if slot_index == 0 else f"slot_{slot_index + 1}"))
        gguf_resolved = _resolve_gguf_slot_variant(raw_alias, str(raw_prec) if raw_prec else explicit_prec, config=config)
        if gguf_resolved is not None:
            if item.get("hf_repo_id"):
                gguf_resolved["hf_repo_id"] = str(item["hf_repo_id"])
            gguf_resolved["role"] = role
            gguf_resolved["explicit_precision"] = explicit_prec
            return gguf_resolved
        resolved = resolve_model_precision_variant(
            raw_alias,
            precision=str(raw_prec) if raw_prec else None,
            gpu_tier=gpu_tier,
            config=config,
        )
        if item.get("hf_repo_id"):
            resolved["hf_repo_id"] = str(item["hf_repo_id"])
        resolved["role"] = role
        resolved["explicit_precision"] = explicit_prec
        return resolved
    raise ValueError(f"Unsupported stack model specification type: {type(item).__name__}")


def _coerce_nonnegative_agent_count(raw_count: Any, context: str = "agent_count") -> int:
    if isinstance(raw_count, bool) or raw_count is None:
        raise ValueError(f"Invalid {context} '{raw_count}': must be an integer >= 0.")
    if isinstance(raw_count, int):
        val = raw_count
    elif isinstance(raw_count, str):
        stripped = raw_count.strip()
        if not stripped or not re.fullmatch(r"[+-]?\d+", stripped):
            raise ValueError(f"Invalid {context} '{raw_count}': must be an integer >= 0.")
        val = int(stripped)
    else:
        raise ValueError(f"Invalid {context} '{raw_count}' ({type(raw_count).__name__}): must be an integer >= 0.")
    if val < 0:
        raise ValueError(f"Negative {context} n_i={val} is invalid: agent_count must satisfy n_i >= 0.")
    return val


def _split_inline_model_and_agent_count(
    raw_token: str,
    *,
    default_agents: int = 1,
) -> Tuple[str, int]:
    cleaned = str(raw_token or "").strip()
    if not cleaned:
        raise ValueError("Empty model specification in multi-model agent allocation.")
    # Support '<model_spec>=<count>' or '<model_spec>:<count>' without breaking URI schemes (gs://, hf://, gdrive://)
    eq_match = re.match(r"^(.+?)=([^=]+)$", cleaned)
    if eq_match:
        lhs, rhs = eq_match.group(1).strip(), eq_match.group(2).strip()
        if not lhs:
            raise ValueError(f"Missing model alias in '{cleaned}'.")
        return lhs, _coerce_nonnegative_agent_count(rhs, context=f"agent count for '{lhs}'")

    # Check trailing ':<token>' where it is not a scheme '://'
    if ":" in cleaned:
        lhs, rhs = cleaned.rsplit(":", 1)
        lhs_s, rhs_s = lhs.strip(), rhs.strip()
        if lhs_s and not lhs_s.endswith("/") and "://" not in f"{lhs_s[-2:] if len(lhs_s) >= 2 else lhs_s}:{rhs_s}":
            # If rhs starts with '//' it was a bare scheme like 'hf://repo' with no trailing ':count'
            if not rhs_s.startswith("//"):
                return lhs_s, _coerce_nonnegative_agent_count(rhs_s, context=f"agent count for '{lhs_s}'")

    return cleaned, _coerce_nonnegative_agent_count(default_agents, context=f"default_agents for '{cleaned}'")


def parse_multi_model_agent_spec(
    model_allocations: Union[
        str,
        Mapping[str, Any],
        Sequence[Union[str, Tuple[str, Any], Mapping[str, Any]]],
    ],
    *,
    default_agents: int = 1,
    gpu_tier: Optional[str] = None,
    config: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Parses `(model_spec, n_i)` allocations from CSV string, mapping, or sequence of dicts/tuples/strings.

    Enforces fail-fast validation (`n_i >= 0`, valid model profiles, non-empty specs).
    """
    if model_allocations is None:
        raise ValueError("model_allocations cannot be None.")

    raw_entries: List[Dict[str, Any]] = []
    if isinstance(model_allocations, str):
        parts = [p.strip() for p in model_allocations.split(",") if p.strip()]
        if not parts:
            raise ValueError("model_allocations string must specify at least 1 model.")
        for part in parts:
            m_spec, count = _split_inline_model_and_agent_count(part, default_agents=default_agents)
            raw_entries.append({"raw_spec": m_spec, "precision": None, "agent_count": count, "hf_repo_id": None})
    elif isinstance(model_allocations, Mapping):
        if not model_allocations:
            raise ValueError("model_allocations mapping must specify at least 1 model.")
        for key, val in model_allocations.items():
            m_spec = str(key or "").strip()
            if not m_spec:
                raise ValueError("Empty model key in model_allocations mapping.")
            if isinstance(val, Mapping):
                raw_cnt = (
                    val["agent_count"]
                    if "agent_count" in val
                    else (val["agents"] if "agents" in val else (val["count"] if "count" in val else default_agents))
                )
                count = _coerce_nonnegative_agent_count(raw_cnt, context=f"agent count for '{m_spec}'")
                raw_entries.append(
                    {
                        "raw_spec": m_spec,
                        "precision": str(val["precision"]).strip() if val.get("precision") else None,
                        "agent_count": count,
                        "hf_repo_id": str(val["hf_repo_id"]).strip() if val.get("hf_repo_id") else None,
                    }
                )
            else:
                count = _coerce_nonnegative_agent_count(val, context=f"agent count for '{m_spec}'")
                raw_entries.append({"raw_spec": m_spec, "precision": None, "agent_count": count, "hf_repo_id": None})
    elif isinstance(model_allocations, Sequence):
        items_list = list(model_allocations)
        if not items_list:
            raise ValueError("model_allocations sequence must specify at least 1 model.")
        for entry in items_list:
            if isinstance(entry, str):
                m_spec, count = _split_inline_model_and_agent_count(entry, default_agents=default_agents)
                raw_entries.append({"raw_spec": m_spec, "precision": None, "agent_count": count, "hf_repo_id": None})
            elif isinstance(entry, tuple) and len(entry) == 2:
                m_spec = str(entry[0] or "").strip()
                if not m_spec:
                    raise ValueError(f"Empty model alias in tuple entry: {entry}")
                count = _coerce_nonnegative_agent_count(entry[1], context=f"agent count for '{m_spec}'")
                raw_entries.append({"raw_spec": m_spec, "precision": None, "agent_count": count, "hf_repo_id": None})
            elif isinstance(entry, Mapping):
                m_spec = str(
                    entry.get("model")
                    or entry.get("alias")
                    or entry.get("model_alias")
                    or entry.get("model_spec")
                    or ""
                ).strip()
                if not m_spec:
                    raise ValueError(f"Allocation dict missing 'model'/'alias': {entry}")
                if ":" in m_spec and "agent_count" not in entry and "agents" not in entry and "count" not in entry:
                    m_spec, count = _split_inline_model_and_agent_count(m_spec, default_agents=default_agents)
                else:
                    raw_cnt = (
                        entry["agent_count"]
                        if "agent_count" in entry
                        else (
                            entry["agents"]
                            if "agents" in entry
                            else (entry["count"] if "count" in entry else default_agents)
                        )
                    )
                    count = _coerce_nonnegative_agent_count(raw_cnt, context=f"agent count for '{m_spec}'")
                raw_entries.append(
                    {
                        "raw_spec": m_spec,
                        "precision": str(entry["precision"]).strip() if entry.get("precision") else None,
                        "agent_count": count,
                        "hf_repo_id": str(entry["hf_repo_id"]).strip() if entry.get("hf_repo_id") else None,
                    }
                )
            else:
                raise ValueError(f"Unsupported model allocation entry type: {type(entry).__name__}")
    else:
        raise ValueError(f"Unsupported model_allocations type: {type(model_allocations).__name__}")

    parsed_list: List[Dict[str, Any]] = []
    for item in raw_entries:
        raw_spec = item["raw_spec"]
        inline_prec: Optional[str] = None
        base_alias_raw = raw_spec
        if "@" in raw_spec and not Path(raw_spec).expanduser().exists():
            base_alias_raw, inline_prec = raw_spec.split("@", 1)
            base_alias_raw = base_alias_raw.strip()
            inline_prec = inline_prec.strip() or None
        if not base_alias_raw:
            raise ValueError(f"Missing model alias in specification '{raw_spec}'.")
        explicit_prec = item["precision"] or inline_prec
        gguf_resolved = _resolve_gguf_slot_variant(base_alias_raw, explicit_prec, config=config)
        if gguf_resolved is not None:
            resolved = gguf_resolved
            norm_explicit_prec: Optional[str] = str(gguf_resolved["precision"])
        else:
            resolved = resolve_model_precision_variant(
                base_alias_raw,
                precision=explicit_prec,
                gpu_tier=gpu_tier if (gpu_tier and str(gpu_tier).strip().lower() != "auto") else None,
                config=config,
            )
            norm_explicit_prec = normalize_precision_code(explicit_prec) if explicit_prec else None
        if item.get("hf_repo_id"):
            resolved["hf_repo_id"] = str(item["hf_repo_id"])
        parsed_list.append(
            {
                "raw_spec": raw_spec,
                "alias": resolved["alias"],
                "explicit_precision": norm_explicit_prec,
                "precision": resolved["precision"],
                "model_spec": f"{resolved['alias']}@{resolved['precision']}",
                "hf_repo_id": resolved["hf_repo_id"],
                "weights_gb": float(resolved.get("gpu_weights_gib", resolved.get("weights_gb", 0.0))),
                "gpu_weights_gib": float(resolved.get("gpu_weights_gib", resolved.get("weights_gb", 0.0))),
                "min_vram_gb": float(resolved.get("min_vram_gb", resolved.get("gpu_weights_gib", resolved.get("weights_gb", 0.0)))),
                "quant_method": resolved["quant_method"],
                "template_family": resolved.get("template_family", "qwen3_chatml"),
                "source": resolved.get("source", "hf_hub"),
                "storage_uri": resolved.get("storage_uri"),
                "agent_count": int(item["agent_count"]),
            }
        )
    return parsed_list


def _lookup_agent_count_for_slot(
    slot: Mapping[str, Any],
    raw_entry: Any,
    agent_counts: Optional[Mapping[str, Any]],
) -> int:
    if isinstance(raw_entry, Mapping):
        for key_name in ("agent_count", "agents", "count"):
            if key_name in raw_entry and raw_entry[key_name] is not None:
                return _coerce_nonnegative_agent_count(raw_entry[key_name], context=f"agent count for '{slot.get('alias')}'")
    if isinstance(raw_entry, str) and ":" in raw_entry:
        try:
            _, inline_cnt = _split_inline_model_and_agent_count(raw_entry, default_agents=1)
            return inline_cnt
        except ValueError:
            raise

    if agent_counts is not None:
        alias = str(slot.get("alias") or "")
        prec = str(slot.get("precision") or "")
        spec_key = f"{alias}@{prec}"
        repo_id = str(slot.get("hf_repo_id") or "")
        raw_str = str(raw_entry).strip() if isinstance(raw_entry, str) else ""
        # Case-exact first, then case-insensitive fallback
        for candidate in (spec_key, alias, raw_str, repo_id):
            if candidate and candidate in agent_counts:
                return _coerce_nonnegative_agent_count(agent_counts[candidate], context=f"agent count for '{candidate}'")
        lower_map = {str(k).strip().lower(): v for k, v in agent_counts.items()}
        for candidate in (spec_key, alias, raw_str, repo_id):
            if candidate and candidate.lower() in lower_map:
                return _coerce_nonnegative_agent_count(
                    lower_map[candidate.lower()],
                    context=f"agent count for '{candidate}'",
                )
    return 1


def verify_stack_vram_compatibility(
    models: Sequence[str | Dict[str, Any]],
    gpu_tier_or_vram: str | float,
    *,
    agent_counts: Optional[Mapping[str, int]] = None,
    custom_models: Optional[Mapping[str, Any]] = None,
    config: Optional[Dict[str, Any]] = None,
    engine_preference: Optional[str] = "auto",
    enable_vision: bool = False,
) -> Dict[str, Any]:
    """Coarse declarative co-resident stack weight check (FS-015 §3.2(4), zero per-agent KV math).

    - Enforces `0 <= x_active <= 3` active slots (`n_i > 0`), deduplicating active weights once per alias
      and excluding `n_i == 0` inactive models (`vram_allocated_gb=0.0`).
    - For solo (`x_active == 1`) checks, delegates eligibility directly to `select_engine_and_artifact`
      so dual-engine `vLLM` + `llama.cpp` hybrid GPU+CPU offload paths share one truthful SSOT.
    - For co-resident stacks (`2 <= x_active <= 3`), enforces factual hardware-tier/precision eligibility
      and coarse weight fit `sum(gpu_weights_gib) <= usable_vram_gib - 1.5`.
    """
    eff_cfg = (
        config
        if isinstance(config, dict)
        else ({"models": {"custom": dict(custom_models)}} if custom_models else None)
    )
    eff_engine_pref = normalize_engine_preference(engine_preference or "auto")
    items = list(models or [])
    has_agent_counts = agent_counts is not None or any(
        (isinstance(it, Mapping) and ("agent_count" in it or "agents" in it or "count" in it))
        or (isinstance(it, str) and ":" in it and not it.strip().startswith(("gs://", "hf://", "gdrive://", "http://", "https://")))
        for it in items
    )

    if not has_agent_counts:
        if not items or len(items) > 3:
            return {
                "compatible": False,
                "code": "invalid_stack_cardinality",
                "model_count": len(items),
                "gpu_tier": str(gpu_tier_or_vram),
                "available_memory_gb": 0.0,
                "nominal_memory_gb": 0.0,
                "estimated_weights_gb": 0.0,
                "remaining_vram_gib": 0.0,
                "models": [],
                "inactive_models": [],
                "diagnostic": f"Stack model count x={len(items)} is outside the supported co-resident range 1 <= x <= 3.",
            }

    if isinstance(gpu_tier_or_vram, str):
        canonical_tier = normalize_hardware_tier(gpu_tier_or_vram, allow_auto=False)
        tier_spec = GPU_TIER_SPECS[canonical_tier]
        avail_mem = float(tier_spec["usable_vram_gib"])
        nominal_mem = float(tier_spec["nominal_vram_gb"])
        memory_type = str(tier_spec["memory_type"])
        accelerator_type = str(tier_spec["accelerator_type"])
    else:
        avail_mem = float(gpu_tier_or_vram)
        canonical_tier = _infer_hardware_tier_from_memory(avail_mem)
        tier_spec = GPU_TIER_SPECS[canonical_tier]
        nominal_mem = avail_mem
        memory_type = str(tier_spec["memory_type"])
        accelerator_type = str(tier_spec["accelerator_type"])

    if not has_agent_counts:
        resolved_slots: List[Dict[str, Any]] = [
            _parse_stack_slot_spec(entry, gpu_tier=canonical_tier, slot_index=idx, config=eff_cfg)
            for idx, entry in enumerate(items)
        ]

        if len(resolved_slots) == 1:
            solo_slot = resolved_slots[0]
            sel = select_engine_and_artifact(
                str(solo_slot["alias"]),
                gpu_tier=canonical_tier,
                vram_total_gib=avail_mem,
                engine_preference=eff_engine_pref,
                requested_precision=solo_slot.get("explicit_precision"),
                enable_vision=enable_vision,
                config=eff_cfg,
            )
            compatible = bool(sel.get("compatible"))
            sel_engine = sel.get("engine")
            sel_placement = sel.get("memory_placement")
            sel_repo = str(sel.get("selected_repo") or solo_slot["hf_repo_id"])
            sel_prec = str(sel.get("selected_precision") or solo_slot["precision"])
            solo_w = round(float(sel.get("gpu_weights_gib") or solo_slot.get("gpu_weights_gib", solo_slot["weights_gb"])), 2)
            solo_slot["engine"] = sel_engine
            solo_slot["memory_placement"] = sel_placement
            solo_slot["gguf_artifact"] = sel.get("gguf_artifact")
            solo_slot["selected_repo"] = sel_repo
            if compatible:
                solo_slot["hf_repo_id"] = sel_repo
                solo_slot["precision"] = sel_prec
                solo_slot["gpu_weights_gib"] = solo_w
                solo_slot["weights_gb"] = solo_w
                if sel_engine == "llama.cpp":
                    solo_slot["quant_method"] = "gguf"
            remaining_vram = (
                round(max(0.0, avail_mem - solo_w), 2)
                if sel_engine == "llama.cpp"
                else round(avail_mem - solo_w, 2)
            )
            fail_code = "ok" if compatible else str(sel.get("code") or "insufficient_vram")
            return {
                "compatible": compatible,
                "code": fail_code,
                "model_count": 1,
                "gpu_tier": canonical_tier,
                "accelerator_type": accelerator_type,
                "memory_type": memory_type,
                "available_memory_gb": avail_mem,
                "nominal_memory_gb": nominal_mem,
                "estimated_weights_gb": solo_w,
                "remaining_vram_gib": remaining_vram,
                "engine": sel_engine,
                "memory_placement": sel_placement,
                "gguf_artifact": sel.get("gguf_artifact"),
                "selected_repo": sel_repo,
                "models": resolved_slots,
                "inactive_models": [],
                "diagnostic": str(sel.get("diagnostic") or ""),
            }

        total_weights_gb = round(sum(float(slot.get("gpu_weights_gib", slot["weights_gb"])) for slot in resolved_slots), 2)
        remaining_vram = round(avail_mem - total_weights_gb, 2)

        hw_reject_diag: Optional[str] = None
        for slot in resolved_slots:
            slot_prof = resolve_model_profile(str(slot["alias"]), config=eff_cfg)
            hw_reject_diag = _check_hardware_tier_and_precision_eligibility(slot_prof, slot, canonical_tier)
            if hw_reject_diag is not None:
                break

        compatible = (hw_reject_diag is None) and (total_weights_gb <= (avail_mem - 1.5) + 1e-6)
        slot_summary = " + ".join(
            f"{s['alias']}@{s['precision']} ({s['gpu_weights_gib']:.1f} GiB)" for s in resolved_slots
        )
        if hw_reject_diag is not None:
            diag = hw_reject_diag
            fail_code = "unsupported_hardware_tier"
        elif compatible:
            diag = (
                f"Stack weight check passed on {canonical_tier} ({avail_mem:.2f} GiB {memory_type}): "
                f"x={len(resolved_slots)} [{slot_summary}] = {total_weights_gb:.2f} GiB weights "
                f"({remaining_vram:.2f} GiB remaining; native engine profiles KV allocation at startup)."
            )
            fail_code = "ok"
        else:
            diag = (
                f"Stack weight check failed on {canonical_tier} ({avail_mem:.2f} GiB {memory_type}): "
                f"x={len(resolved_slots)} [{slot_summary}] = {total_weights_gb:.2f} GiB weights exceeds "
                f"usable {memory_type} capacity ({avail_mem:.2f} GiB)."
            )
            fail_code = "insufficient_vram"

        return {
            "compatible": compatible,
            "code": fail_code,
            "model_count": len(resolved_slots),
            "gpu_tier": canonical_tier,
            "accelerator_type": accelerator_type,
            "memory_type": memory_type,
            "available_memory_gb": avail_mem,
            "nominal_memory_gb": nominal_mem,
            "estimated_weights_gb": total_weights_gb,
            "remaining_vram_gib": remaining_vram,
            "models": resolved_slots,
            "inactive_models": [],
            "diagnostic": diag,
        }

    if not items:
        return {
            "compatible": True,
            "code": "ok",
            "model_count": 0,
            "gpu_tier": canonical_tier,
            "accelerator_type": accelerator_type,
            "memory_type": memory_type,
            "available_memory_gb": avail_mem,
            "nominal_memory_gb": nominal_mem,
            "estimated_weights_gb": 0.0,
            "remaining_vram_gib": avail_mem,
            "models": [],
            "inactive_models": [],
            "agent_counts": {},
            "total_agents": 0,
            "diagnostic": f"0 models configured on {canonical_tier}: 0.0 GiB weights allocated.",
        }

    dedup_by_alias: Dict[str, Dict[str, Any]] = {}
    ordered_aliases: List[str] = []
    for idx, raw_entry in enumerate(items):
        cleaned_entry: str | Dict[str, Any] = raw_entry
        if isinstance(raw_entry, str) and ":" in raw_entry:
            m_part, _ = _split_inline_model_and_agent_count(raw_entry, default_agents=1)
            cleaned_entry = m_part
        slot = _parse_stack_slot_spec(cleaned_entry, gpu_tier=canonical_tier, slot_index=idx, config=eff_cfg)
        cnt = _lookup_agent_count_for_slot(slot, raw_entry, agent_counts)
        alias = str(slot["alias"])
        if alias in dedup_by_alias:
            existing = dedup_by_alias[alias]
            if existing["precision"] != slot["precision"]:
                raise ValueError(
                    f"Conflicting precisions for model '{alias}' on GPU 1: "
                    f"'{existing['precision']}' vs '{slot['precision']}'."
                )
            existing["agent_count"] = int(existing["agent_count"]) + int(cnt)
        else:
            slot_copy = dict(slot)
            slot_copy["agent_count"] = int(cnt)
            slot_copy["catalog_weights_gb"] = float(slot.get("gpu_weights_gib", slot["weights_gb"]))
            dedup_by_alias[alias] = slot_copy
            ordered_aliases.append(alias)

    active_slots: List[Dict[str, Any]] = []
    inactive_slots: List[Dict[str, Any]] = []
    resolved_counts: Dict[str, int] = {}
    for alias in ordered_aliases:
        entry = dedup_by_alias[alias]
        cnt = int(entry["agent_count"])
        resolved_counts[alias] = cnt
        if cnt > 0:
            role = "primary" if len(active_slots) == 0 else f"slot_{len(active_slots) + 1}"
            entry["role"] = role
            entry["active"] = True
            entry["loaded"] = True
            entry["vram_allocated_gb"] = float(entry["catalog_weights_gb"])
            entry["vram_bytes"] = int(round(float(entry["catalog_weights_gb"]) * (1024 ** 3)))
            active_slots.append(entry)
        else:
            entry["role"] = "inactive"
            entry["active"] = False
            entry["loaded"] = False
            entry["vram_allocated_gb"] = 0.0
            entry["vram_bytes"] = 0
            inactive_slots.append(entry)

    if len(active_slots) > 3:
        return {
            "compatible": False,
            "code": "invalid_stack_cardinality",
            "model_count": len(active_slots),
            "configured_model_count": len(ordered_aliases),
            "gpu_tier": canonical_tier,
            "accelerator_type": accelerator_type,
            "memory_type": memory_type,
            "available_memory_gb": avail_mem,
            "nominal_memory_gb": nominal_mem,
            "estimated_weights_gb": 0.0,
            "remaining_vram_gib": 0.0,
            "models": [],
            "inactive_models": inactive_slots,
            "agent_counts": resolved_counts,
            "total_agents": sum(resolved_counts.values()),
            "diagnostic": (
                f"Active model count x_active={len(active_slots)} exceeds the supported co-resident "
                f"ceiling 0 <= x_active <= 3."
            ),
        }

    total_agents = sum(int(s["agent_count"]) for s in active_slots)
    if len(active_slots) == 0:
        return {
            "compatible": True,
            "code": "ok",
            "model_count": 0,
            "configured_model_count": len(ordered_aliases),
            "gpu_tier": canonical_tier,
            "accelerator_type": accelerator_type,
            "memory_type": memory_type,
            "available_memory_gb": avail_mem,
            "nominal_memory_gb": nominal_mem,
            "estimated_weights_gb": 0.0,
            "remaining_vram_gib": avail_mem,
            "models": [],
            "inactive_models": inactive_slots,
            "agent_counts": resolved_counts,
            "total_agents": 0,
            "diagnostic": (
                f"All {len(inactive_slots)} configured model(s) have n_i=0 active agents; "
                f"0 models loaded into {canonical_tier} VRAM (0.0 GiB used, {avail_mem:.2f} GiB free)."
            ),
        }

    if len(active_slots) == 1:
        solo_slot = active_slots[0]
        sel = select_engine_and_artifact(
            str(solo_slot["alias"]),
            gpu_tier=canonical_tier,
            vram_total_gib=avail_mem,
            engine_preference=eff_engine_pref,
            requested_precision=solo_slot.get("explicit_precision"),
            enable_vision=enable_vision,
            config=eff_cfg,
        )
        compatible = bool(sel.get("compatible"))
        sel_engine = sel.get("engine")
        sel_placement = sel.get("memory_placement")
        sel_repo = str(sel.get("selected_repo") or solo_slot["hf_repo_id"])
        sel_prec = str(sel.get("selected_precision") or solo_slot["precision"])
        solo_w = round(float(sel.get("gpu_weights_gib") or solo_slot["catalog_weights_gb"]), 2)
        solo_slot["engine"] = sel_engine
        solo_slot["memory_placement"] = sel_placement
        solo_slot["gguf_artifact"] = sel.get("gguf_artifact")
        solo_slot["selected_repo"] = sel_repo
        if compatible:
            solo_slot["hf_repo_id"] = sel_repo
            solo_slot["precision"] = sel_prec
            solo_slot["gpu_weights_gib"] = solo_w
            solo_slot["weights_gb"] = solo_w
            solo_slot["catalog_weights_gb"] = solo_w
            solo_slot["vram_allocated_gb"] = solo_w
            solo_slot["vram_bytes"] = int(round(solo_w * (1024 ** 3)))
            if sel_engine == "llama.cpp":
                solo_slot["quant_method"] = "gguf"
        remaining_vram = (
            round(max(0.0, avail_mem - solo_w), 2)
            if sel_engine == "llama.cpp"
            else round(avail_mem - solo_w, 2)
        )
        active_code = "ok" if compatible else str(sel.get("code") or "insufficient_vram")
        return {
            "compatible": compatible,
            "code": active_code,
            "model_count": 1,
            "configured_model_count": len(ordered_aliases),
            "gpu_tier": canonical_tier,
            "accelerator_type": accelerator_type,
            "memory_type": memory_type,
            "available_memory_gb": avail_mem,
            "nominal_memory_gb": nominal_mem,
            "estimated_weights_gb": solo_w,
            "remaining_vram_gib": remaining_vram,
            "engine": sel_engine,
            "memory_placement": sel_placement,
            "gguf_artifact": sel.get("gguf_artifact"),
            "selected_repo": sel_repo,
            "models": active_slots,
            "inactive_models": inactive_slots,
            "agent_counts": resolved_counts,
            "total_agents": total_agents,
            "diagnostic": str(sel.get("diagnostic") or ""),
        }

    total_weights_gb = round(sum(float(slot.get("gpu_weights_gib", slot["weights_gb"])) for slot in active_slots), 2)
    remaining_vram = round(avail_mem - total_weights_gb, 2)

    hw_reject_diag_active: Optional[str] = None
    for slot in active_slots:
        slot_prof = resolve_model_profile(str(slot["alias"]), config=eff_cfg)
        hw_reject_diag_active = _check_hardware_tier_and_precision_eligibility(slot_prof, slot, canonical_tier)
        if hw_reject_diag_active is not None:
            break

    compatible = (hw_reject_diag_active is None) and (total_weights_gb <= (avail_mem - 1.5) + 1e-6)
    slot_summary = " + ".join(
        f"{s['alias']}@{s['precision']} (n={s['agent_count']}, {s['weights_gb']:.1f} GiB)" for s in active_slots
    )
    inactive_note = (
        f"; skipped inactive (0 GiB): {[s['alias'] for s in inactive_slots]}" if inactive_slots else ""
    )
    if hw_reject_diag_active is not None:
        diag = hw_reject_diag_active
        active_code = "unsupported_hardware_tier"
    elif compatible:
        diag = (
            f"Active stack weight check passed on {canonical_tier} ({avail_mem:.2f} GiB {memory_type}): "
            f"x_active={len(active_slots)} [{slot_summary}] = {total_weights_gb:.2f} GiB weights "
            f"({remaining_vram:.2f} GiB remaining for {total_agents} agents; native engine manages KV/batching){inactive_note}."
        )
        active_code = "ok"
    else:
        diag = (
            f"Active stack weight check failed on {canonical_tier} ({avail_mem:.2f} GiB {memory_type}): "
            f"x_active={len(active_slots)} [{slot_summary}] requires {total_weights_gb:.2f} GiB weights "
            f"exceeding usable {memory_type} ({avail_mem:.2f} GiB){inactive_note}."
        )
        active_code = "insufficient_vram"

    return {
        "compatible": compatible,
        "code": active_code,
        "model_count": len(active_slots),
        "configured_model_count": len(ordered_aliases),
        "gpu_tier": canonical_tier,
        "accelerator_type": accelerator_type,
        "memory_type": memory_type,
        "available_memory_gb": avail_mem,
        "nominal_memory_gb": nominal_mem,
        "estimated_weights_gb": total_weights_gb,
        "remaining_vram_gib": remaining_vram,
        "models": active_slots,
        "inactive_models": inactive_slots,
        "agent_counts": resolved_counts,
        "total_agents": total_agents,
        "diagnostic": diag,
    }


def resolve_multi_model_agent_allocation(
    model_allocations: Union[
        str,
        Mapping[str, Any],
        Sequence[Union[str, Tuple[str, Any], Mapping[str, Any]]],
    ],
    gpu_tier: str = "auto",
    *,
    hardware_tier: Optional[str] = None,
    custom_models: Optional[Mapping[str, Any]] = None,
    config: Optional[Dict[str, Any]] = None,
    prefer_cuda_gpu: bool = True,
    engine_preference: Optional[str] = "auto",
    enable_vision: bool = False,
) -> Dict[str, Any]:
    """Declarative single-GPU multi-model agent allocation resolver (FS-015 §3.2(4), zero custom KV/batch math).

    - Partitions models into `active_models` (`n_i > 0`, deduplicated once per alias, `0 <= x_active <= 3`)
      and `inactive_models` (`n_i == 0`, unloaded, `0.0 GiB` VRAM).
    - Solo (`x_active == 1`) eligibility delegates directly to `select_engine_and_artifact` so dual-engine
      `vLLM` and `llama.cpp` hybrid GPU+CPU offload paths share one truthful SSOT.
    - Co-resident stacks (`2 <= x_active <= 3`) enforce `sum(gpu_weights_gib) <= usable_vram_gib - 1.5`
      plus factual hardware eligibility.
    """
    eff_cfg = (
        config
        if isinstance(config, dict)
        else ({"models": {"custom": dict(custom_models)}} if custom_models else None)
    )
    eff_engine_pref = normalize_engine_preference(engine_preference or "auto")
    eff_tier_arg = hardware_tier if (hardware_tier is not None and str(hardware_tier).strip()) else gpu_tier
    norm_tier_req = normalize_hardware_tier(eff_tier_arg or "auto", allow_auto=True)
    initial_parsed = parse_multi_model_agent_spec(
        model_allocations,
        default_agents=1,
        gpu_tier=None if norm_tier_req == "auto" else norm_tier_req,
        config=eff_cfg,
    )

    def _evaluate_on_tier(cand_tier: str) -> Dict[str, Any]:
        tier_spec = GPU_TIER_SPECS[cand_tier]
        avail_mem = float(tier_spec["usable_vram_gib"])
        nominal_mem = float(tier_spec["nominal_vram_gb"])
        dedup: Dict[str, Dict[str, Any]] = {}
        order: List[str] = []

        for item in initial_parsed:
            gguf_resolved = _resolve_gguf_slot_variant(item["alias"], item["explicit_precision"], config=eff_cfg)
            if gguf_resolved is not None:
                resolved = gguf_resolved
            else:
                resolved = resolve_model_precision_variant(
                    item["alias"],
                    precision=item["explicit_precision"],
                    gpu_tier=cand_tier,
                    config=eff_cfg,
                )
            if item.get("hf_repo_id") and item["explicit_precision"] is not None:
                resolved["hf_repo_id"] = item["hf_repo_id"]

            alias = str(resolved["alias"])
            prec = str(resolved["precision"])
            cnt = int(item["agent_count"])
            prof = resolve_model_profile(alias, config=eff_cfg)
            if alias in dedup:
                prev = dedup[alias]
                if prev["precision"] != prec:
                    raise ValueError(
                        f"Conflicting precisions for model '{alias}' on GPU 1: "
                        f"'{prev['precision']}' vs '{prec}'."
                    )
                prev["agent_count"] = int(prev["agent_count"]) + cnt
                if item["explicit_precision"] is not None and prev.get("explicit_precision") is None:
                    prev["explicit_precision"] = item["explicit_precision"]
            else:
                dedup[alias] = {
                    "model_spec": f"{alias}@{prec}",
                    "alias": alias,
                    "precision": prec,
                    "explicit_precision": item["explicit_precision"],
                    "hf_repo_id": str(resolved["hf_repo_id"]),
                    "quant_method": str(resolved["quant_method"]),
                    "template_family": str(resolved.get("template_family", "qwen3_chatml")),
                    "source": str(resolved.get("source", "hf_hub")),
                    "storage_uri": resolved.get("storage_uri"),
                    "agent_count": cnt,
                    "catalog_weights_gb": float(resolved["gpu_weights_gib"]),
                    "allowed_gpus": resolved.get("allowed_gpus"),
                    "preferred_gpu": prof.get("preferred_gpu"),
                    "supported_hardware_tiers": prof.get("supported_hardware_tiers") or prof.get("supported_gpus"),
                    "modality": str(prof.get("modality", "text") or "text"),
                }
                order.append(alias)

        total_agents = sum(int(dedup[a]["agent_count"]) for a in order if int(dedup[a]["agent_count"]) > 0)
        active_list: List[Dict[str, Any]] = []
        inactive_list: List[Dict[str, Any]] = []
        all_list: List[Dict[str, Any]] = []
        for alias in order:
            base = dedup[alias]
            if int(base["agent_count"]) > 0:
                active_list.append(base)
            else:
                inactive_list.append(base)
            all_list.append(base)

        if len(active_list) > 3:
            raise ValueError(
                f"invalid_stack_cardinality: Active model count x_active={len(active_list)} exceeds "
                f"supported single-GPU co-resident ceiling 0 <= x_active <= 3."
            )

        tier_violations: List[str] = []
        solo_selection: Optional[Dict[str, Any]] = None
        if len(active_list) == 0:
            total_w = 0.0
            remaining = avail_mem
            vram_fits = True
            compatible = True
        elif len(active_list) == 1:
            solo_m = active_list[0]
            solo_selection = select_engine_and_artifact(
                solo_m["alias"],
                gpu_tier=cand_tier,
                vram_total_gib=avail_mem,
                engine_preference=eff_engine_pref,
                requested_precision=solo_m.get("explicit_precision"),
                enable_vision=enable_vision,
                config=eff_cfg,
            )
            compatible = bool(solo_selection.get("compatible"))
            vram_fits = compatible
            sel_engine = solo_selection.get("engine")
            sel_placement = solo_selection.get("memory_placement")
            sel_repo = str(solo_selection.get("selected_repo") or solo_m["hf_repo_id"])
            sel_prec = str(solo_selection.get("selected_precision") or solo_m["precision"])
            total_w = round(float(solo_selection.get("gpu_weights_gib") or solo_m["catalog_weights_gb"]), 2)
            solo_m["engine"] = sel_engine
            solo_m["memory_placement"] = sel_placement
            solo_m["gguf_artifact"] = solo_selection.get("gguf_artifact")
            solo_m["selected_repo"] = sel_repo
            if compatible:
                solo_m["hf_repo_id"] = sel_repo
                solo_m["precision"] = sel_prec
                solo_m["model_spec"] = f"{solo_m['alias']}@{sel_prec}"
                solo_m["catalog_weights_gb"] = total_w
                if sel_engine == "llama.cpp":
                    solo_m["quant_method"] = "gguf"
            remaining = (
                round(max(0.0, avail_mem - total_w), 2)
                if sel_engine == "llama.cpp"
                else round(avail_mem - total_w, 2)
            )
            if not compatible and solo_selection.get("diagnostic"):
                tier_violations.append(str(solo_selection["diagnostic"]))
        else:
            total_w = round(sum(float(m["catalog_weights_gb"]) for m in active_list), 2)
            remaining = round(avail_mem - total_w, 2)
            for m in active_list:
                prof = resolve_model_profile(m["alias"], config=eff_cfg)
                hw_err = _check_hardware_tier_and_precision_eligibility(prof, m, cand_tier)
                if hw_err is not None:
                    tier_violations.append(hw_err)
            vram_fits = total_w <= (avail_mem - 1.5) + 1e-6
            compatible = vram_fits and (len(tier_violations) == 0)

        enriched_active: List[Dict[str, Any]] = []
        enriched_inactive: List[Dict[str, Any]] = []
        enriched_all: List[Dict[str, Any]] = []
        active_idx = 0
        for base in all_list:
            cnt = int(base["agent_count"])
            entry_out = dict(base)
            if cnt > 0:
                active_idx += 1
                w_gb = float(base["catalog_weights_gb"])
                entry_out.update(
                    {
                        "spec": base["model_spec"],
                        "active": True,
                        "loaded": True,
                        "weights_gb": w_gb,
                        "gpu_weights_gib": w_gb,
                        "vram_gb": w_gb,
                        "vram_allocated_gb": w_gb,
                        "vram_bytes": int(round(w_gb * (1024 ** 3))),
                        "compute_share": round(cnt / total_agents, 4) if total_agents > 0 else 0.0,
                        "role": "primary" if active_idx == 1 else f"slot_{active_idx}",
                    }
                )
                enriched_active.append(entry_out)
            else:
                entry_out.update(
                    {
                        "spec": base["model_spec"],
                        "active": False,
                        "loaded": False,
                        "weights_gb": 0.0,
                        "gpu_weights_gib": 0.0,
                        "vram_gb": 0.0,
                        "vram_allocated_gb": 0.0,
                        "vram_bytes": 0,
                        "compute_share": 0.0,
                        "role": "inactive",
                    }
                )
                enriched_inactive.append(entry_out)
            enriched_all.append(entry_out)

        active_desc = (
            " + ".join(
                f"{m['alias']}@{m['precision']} (n={m['agent_count']}, {m['vram_allocated_gb']:.1f} GiB)"
                for m in enriched_active
            )
            if enriched_active
            else "none (0 active models)"
        )
        inactive_aliases = [m["alias"] for m in enriched_inactive]
        if solo_selection is not None:
            diag = str(solo_selection.get("diagnostic") or "")
        elif compatible:
            diag = (
                f"GPU 1 allocation sized on {cand_tier} ({avail_mem:.2f} GiB {tier_spec['memory_type']}): "
                f"active={len(enriched_active)}/{len(enriched_all)} [{active_desc}] = {total_w:.2f} GiB weights "
                f"({remaining:.2f} GiB remaining) for {total_agents} parallel agents; "
                f"unloaded n_i=0 models (0 GiB VRAM): {inactive_aliases}."
            )
        else:
            cap_msg = (
                f"Insufficient GPU 1 memory on {cand_tier} ({avail_mem:.2f} GiB usable {tier_spec['memory_type']}): "
                f"active models [{active_desc}] require {total_w:.2f} GiB weights."
                if not vram_fits
                else ""
            )
            diag = " ".join(part for part in ("; ".join(tier_violations) if tier_violations else "", cap_msg) if part)

        out: Dict[str, Any] = {
            "compatible": compatible,
            "gpu_tier": cand_tier,
            "hardware_tier": cand_tier,
            "accelerator_type": str(tier_spec["accelerator_type"]),
            "memory_type": str(tier_spec["memory_type"]),
            "available_memory_gb": avail_mem,
            "vram_gb": avail_mem,
            "nominal_memory_gb": nominal_mem,
            "configured_model_count": len(enriched_all),
            "active_model_count": len(enriched_active),
            "inactive_model_count": len(enriched_inactive),
            "stack_mode": (
                "inactive"
                if len(enriched_active) == 0
                else ("solo" if len(enriched_active) == 1 else "stack")
            ),
            "total_agents": total_agents,
            "estimated_weights_gb": total_w,
            "total_weights_gb": total_w,
            "remaining_vram_gib": remaining,
            "agent_counts": {m["alias"]: int(m["agent_count"]) for m in enriched_all},
            "agent_counts_by_spec": {m["model_spec"]: int(m["agent_count"]) for m in enriched_all},
            "loaded_models": [m["alias"] for m in enriched_active],
            "inactive_unloaded_models": inactive_aliases,
            "vram_allocated_by_model": {m["alias"]: float(m["vram_allocated_gb"]) for m in enriched_all},
            "active_models": enriched_active,
            "inactive_models": enriched_inactive,
            "all_models": enriched_all,
            "diagnostic": diag,
        }
        if solo_selection is not None:
            out["engine"] = solo_selection.get("engine")
            out["memory_placement"] = solo_selection.get("memory_placement")
            out["gguf_artifact"] = solo_selection.get("gguf_artifact")
            out["selected_repo"] = solo_selection.get("selected_repo")
        return out

    if norm_tier_req != "auto":
        res = _evaluate_on_tier(norm_tier_req)
        if not res["compatible"]:
            raise ValueError(res["diagnostic"])
        return res

    ordered_tiers = sorted(
        ALL_HARDWARE_TIERS,
        key=lambda t: (int(GPU_TIER_SPECS[t]["rank"]), float(GPU_TIER_SPECS[t]["usable_vram_gib"])),
    )
    candidate_tiers = [
        t for t in ordered_tiers if (not prefer_cuda_gpu or GPU_TIER_SPECS[t]["accelerator_type"] == "GPU")
    ] or ordered_tiers

    compatible_evals: List[Dict[str, Any]] = []
    last_eval: Optional[Dict[str, Any]] = None
    for cand in candidate_tiers:
        ev = _evaluate_on_tier(cand)
        last_eval = ev
        if ev["compatible"]:
            compatible_evals.append(ev)

    if not compatible_evals:
        err_msg = last_eval["diagnostic"] if last_eval else "No compatible hardware tier found."
        raise ValueError(
            f"Multi-model agent allocation exceeds maximum single-accelerator capacity across all tiers: {err_msg}"
        )

    auto_pref_ranks: List[int] = []
    active_aliases_set = {str(m["alias"]) for m in compatible_evals[0]["active_models"]}
    for item in initial_parsed:
        if item["explicit_precision"] is None and item["alias"] in active_aliases_set:
            p_tier = str(resolve_model_profile(item["alias"], config=eff_cfg).get("preferred_gpu") or "").strip()
            if p_tier in GPU_TIER_SPECS:
                auto_pref_ranks.append(int(GPU_TIER_SPECS[p_tier]["rank"]))
    pref_floor_rank = max(auto_pref_ranks, default=0)
    pref_evals = [
        ev for ev in compatible_evals if int(GPU_TIER_SPECS[ev["gpu_tier"]]["rank"]) >= pref_floor_rank
    ]
    pool_evals = pref_evals if pref_evals else compatible_evals
    return pool_evals[0]


def get_stack_presets_for_tier(
    gpu_tier: str,
    config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Returns enriched Solo (`x=1`) options and Multi-Model Stack (`x=2..3`) presets for `gpu_tier`."""
    canonical_tier = normalize_hardware_tier(gpu_tier, allow_auto=False)
    tier_spec = copy.deepcopy(GPU_TIER_SPECS[canonical_tier])
    raw_tier_presets = HARDWARE_STACK_PRESETS[canonical_tier]

    solo_enriched: List[Dict[str, Any]] = []
    for opt in raw_tier_presets["solo_options"]:
        check = verify_stack_vram_compatibility([opt], canonical_tier, config=config)
        slot = check["models"][0]
        solo_enriched.append(
            {
                "alias": slot["alias"],
                "precision": slot["precision"],
                "hf_repo_id": slot["hf_repo_id"],
                "weights_gb": slot["weights_gb"],
                "gpu_weights_gib": slot["gpu_weights_gib"],
                "remaining_vram_gib": check["remaining_vram_gib"],
                "compatible": check["compatible"],
            }
        )

    presets_enriched: Dict[str, Dict[str, Any]] = {}
    for preset_id, p_meta in raw_tier_presets["presets"].items():
        check = verify_stack_vram_compatibility(p_meta["models"], canonical_tier, config=config)
        presets_enriched[preset_id] = {
            "preset_id": preset_id,
            "label": p_meta["label"],
            "description": p_meta["description"],
            "model_count": check["model_count"],
            "estimated_weights_gb": check["estimated_weights_gb"],
            "total_weights_gb": check["estimated_weights_gb"],
            "remaining_vram_gib": check["remaining_vram_gib"],
            "compatible": check["compatible"],
            "models": check["models"],
        }

    return {
        "tier": canonical_tier,
        "hardware": tier_spec,
        "default_solo": copy.deepcopy(raw_tier_presets["default_solo"]),
        "default_stack": raw_tier_presets["default_stack"],
        "solo_options": solo_enriched,
        "presets": presets_enriched,
    }


def resolve_hardware_stack(
    gpu_tier: str,
    *,
    mode: Optional[str] = None,
    model_alias: Optional[str] = None,
    precision: Optional[str] = None,
    stack_preset: Optional[str] = None,
    preset: Optional[str] = None,
    preset_id: Optional[str] = None,
    custom_models: Optional[Sequence[str | Dict[str, Any]]] = None,
    stack_models: Optional[Sequence[str | Dict[str, Any]]] = None,
    models: Optional[Sequence[str | Dict[str, Any]]] = None,
    config: Optional[Dict[str, Any]] = None,
    engine_preference: Optional[str] = "auto",
    enable_vision: bool = False,
) -> Dict[str, Any]:
    """Resolves either a Solo (`x = 1`) model selection or a Co-Resident Multi-Model Stack (`x = 2..3`)
    on `gpu_tier`. Fails fast with `ValueError` if `x < 1`, `x > 3`, an unknown preset is requested,
    or declared active weights exceed usable VRAM.
    """
    eff_engine_pref = normalize_engine_preference(engine_preference or "auto")
    if custom_models is None:
        if stack_models is not None:
            custom_models = stack_models
        elif models is not None:
            custom_models = models
    if stack_preset is None:
        stack_preset = preset if preset is not None else preset_id
    canonical_tier = normalize_hardware_tier(gpu_tier, allow_auto=False)
    tier_presets = HARDWARE_STACK_PRESETS[canonical_tier]

    eff_mode = (mode or "").strip().lower() or None
    eff_preset = (stack_preset or "").strip() or None

    raw_slots: List[str | Dict[str, Any]] = []
    resolved_preset_id: Optional[str] = None

    if custom_models is not None:
        raw_slots = list(custom_models)
        eff_mode = "solo" if len(raw_slots) == 1 else "stack"
    elif eff_preset and eff_preset.lower() != "solo":
        if "," in eff_preset:
            raw_slots = [part.strip() for part in eff_preset.split(",") if part.strip()]
            eff_mode = "solo" if len(raw_slots) == 1 else "stack"
        else:
            preset_key = eff_preset.lower()
            presets_map = tier_presets["presets"]
            if preset_key == "default":
                preset_key = str(tier_presets["default_stack"])
            if preset_key in presets_map:
                resolved_preset_id = preset_key
                raw_slots = copy.deepcopy(presets_map[preset_key]["models"])
                eff_mode = "stack"
            elif "@" in eff_preset or eff_preset in BUILTIN_MODEL_CATALOG:
                raw_slots = [eff_preset]
                eff_mode = "solo"
            else:
                valid_presets = ["solo", *presets_map.keys()]
                raise ValueError(
                    f"Unknown stack preset '{eff_preset}' for hardware tier '{canonical_tier}'. "
                    f"Valid presets on {canonical_tier}: {valid_presets}"
                )
    elif eff_mode == "stack":
        resolved_preset_id = str(tier_presets["default_stack"])
        raw_slots = copy.deepcopy(tier_presets["presets"][resolved_preset_id]["models"])
    else:
        eff_mode = "solo"
        resolved_preset_id = "solo"
        if model_alias:
            if precision:
                raw_slots = [{"alias": model_alias, "precision": precision, "explicit_precision": precision, "role": "primary"}]
            else:
                matched_solo = (
                    next(
                        (
                            opt
                            for opt in tier_presets["solo_options"]
                            if opt["alias"].lower() == str(model_alias).strip().lower()
                        ),
                        None,
                    )
                    if eff_engine_pref != "llama.cpp"
                    else None
                )
                if matched_solo and "@" not in str(model_alias):
                    raw_slots = [
                        {
                            "alias": matched_solo["alias"],
                            "precision": matched_solo["precision"],
                            "explicit_precision": None,
                            "role": "primary",
                        }
                    ]
                else:
                    raw_slots = [model_alias]
        else:
            default_solo = tier_presets["default_solo"]
            raw_slots = [
                {
                    "alias": default_solo["alias"],
                    "precision": precision or default_solo["precision"],
                    "explicit_precision": precision,
                    "role": "primary",
                }
            ]

    if not (1 <= len(raw_slots) <= 3):
        raise ValueError(
            f"Invalid model stack cardinality x={len(raw_slots)}: must satisfy 1 <= x <= 3."
        )

    check = verify_stack_vram_compatibility(
        raw_slots,
        canonical_tier,
        config=config,
        engine_preference=eff_engine_pref,
        enable_vision=enable_vision,
    )
    if not check["compatible"]:
        raise ValueError(check["diagnostic"])

    tier_spec = GPU_TIER_SPECS[canonical_tier]
    primary_slot = check["models"][0]
    res: Dict[str, Any] = {
        "gpu_tier": canonical_tier,
        "accelerator_type": tier_spec["accelerator_type"],
        "memory_type": tier_spec["memory_type"],
        "stack_mode": "solo" if check["model_count"] == 1 else "stack",
        "stack_preset": resolved_preset_id,
        "model_count": check["model_count"],
        "primary_model": primary_slot["alias"],
        "primary_precision": primary_slot["precision"],
        "primary_hf_repo_id": primary_slot["hf_repo_id"],
        "available_memory_gb": check["available_memory_gb"],
        "nominal_memory_gb": check["nominal_memory_gb"],
        "estimated_weights_gb": check["estimated_weights_gb"],
        "total_weights_gb": check["estimated_weights_gb"],
        "remaining_vram_gib": check["remaining_vram_gib"],
        "models": check["models"],
        "diagnostic": check["diagnostic"],
    }
    if check.get("engine") is not None:
        res["engine"] = check.get("engine")
        res["memory_placement"] = check.get("memory_placement")
        res["gguf_artifact"] = check.get("gguf_artifact")
        res["selected_repo"] = check.get("selected_repo")
    return res


QUANT_METHOD_REQUIRED_PACKAGES: Dict[str, List[str]] = {
    "gptq": [
        "vllm==0.33.0",
        "fastsafetensors",
    ],
    "gptq_4bit": [
        "vllm==0.33.0",
        "fastsafetensors",
    ],
    "awq": [
        "vllm==0.33.0",
        "fastsafetensors",
    ],
    "awq_4bit": [
        "vllm==0.33.0",
        "fastsafetensors",
    ],
    "nvfp4": ["fastsafetensors"],
    "mxfp4": ["fastsafetensors"],
    "fp8": ["vllm==0.33.0", "compressed-tensors==0.17.0", "fastsafetensors"],
    "fp8_per_block": ["vllm==0.33.0", "compressed-tensors==0.17.0", "fastsafetensors"],
    "compressed-tensors": ["vllm==0.33.0", "compressed-tensors==0.17.0", "fastsafetensors"],
    "gguf": ["huggingface_hub[hf_transfer]", "hf_transfer"],
    "diffusion": ["diffusers", "accelerate>=0.34.0"],
    "diffusion_pipeline": ["diffusers", "accelerate>=0.34.0"],
    "bfloat16": ["vllm==0.33.0", "fastsafetensors", "accelerate>=0.34.0", "transformers>=4.49.0"],
    "float16": ["vllm==0.33.0", "fastsafetensors", "accelerate>=0.34.0", "transformers>=4.49.0"],
}

COLAB_SERVING_REQUIRED_PACKAGES: List[str] = [
    "uv",
    "huggingface_hub[hf_transfer]",
    "hf_transfer",
    "requests",
    "pyngrok",
]

CUDA_ONLY_PACKAGES: Tuple[str, ...] = (
    "vllm",
    "sglang",
    "fastsafetensors",
    "flash-linear-attention",
    "gptqmodel",
    "autoawq",
    "auto-gptq",
    "ninja",
    "defuser",
    "tokenicer",
    "device-smi",
    "logbar",
    "pypcre",
)

TPU_SAFE_SERVING_PACKAGES: List[str] = [
    "huggingface_hub[hf_transfer]",
    "hf_transfer",
    "google-cloud-storage",
    "accelerate>=0.34.0",
    "transformers>=4.49.0",
    "optimum",
    "compressed-tensors",
    "diffusers",
    "sentencepiece",
    "protobuf",
    "requests",
    "pyngrok",
]


def resolve_compute_dtype_for_hardware(
    gpu_tier: Optional[str] = None,
    compute_capability: Optional[Tuple[int, int]] = None,
) -> str:
    """Selects compute datatype (`'float16'` vs `'bfloat16'`) based on GPU microarchitecture or hardware tier.

    - Turing / pre-Ampere GPUs (`sm_75`, e.g. NVIDIA T4) lack native hardware BF16 tensor-core instructions
      and MUST use `'float16'`.
    - Ampere / Ada / Hopper / Blackwell GPUs (`sm_80+`: L4, A100, A100-80GB, H100, G4) and Cloud TPUs (`v5e-1`, `v6e-1`)
      support native BF16 and use `'bfloat16'`.
    """
    if compute_capability is not None:
        try:
            major = int(compute_capability[0])
            if major < 8:
                return "float16"
            return "bfloat16"
        except (IndexError, TypeError, ValueError):
            pass

    if gpu_tier and str(gpu_tier).strip().lower() != "auto":
        try:
            canonical = normalize_hardware_tier(gpu_tier, allow_auto=False)
        except ValueError:
            canonical = str(gpu_tier).strip().upper()
        if canonical == "T4":
            return "float16"
        return "bfloat16"

    return "bfloat16"


def resolve_required_runtime_packages(
    model_alias_or_stack: Any = None,
    *,
    precision: Optional[str] = None,
    gpu_tier: Optional[str] = None,
    engine: Optional[str] = None,
    config: Optional[Dict[str, Any]] = None,
) -> List[str]:
    """Resolves minimal Python packages required for the active serving engine (0s vLLM overhead on llama.cpp)."""
    is_tpu = False
    canonical_tier: Optional[str] = None
    if gpu_tier and str(gpu_tier).strip().lower() != "auto":
        try:
            canonical_tier = normalize_hardware_tier(gpu_tier, allow_auto=False)
            is_tpu = GPU_TIER_SPECS[canonical_tier].get("accelerator_type") == "TPU"
        except ValueError:
            is_tpu = str(gpu_tier).strip().lower() in ("v5e-1", "v6e-1", "tpu")

    if is_tpu:
        return list(TPU_SAFE_SERVING_PACKAGES)

    eff_engine = str(engine or "").strip().lower()
    if eff_engine in ("llama.cpp", "llama_cpp", "llamacpp", "gguf"):
        return list(COLAB_SERVING_REQUIRED_PACKAGES)

    if model_alias_or_stack is None:
        return list(COLAB_SERVING_REQUIRED_PACKAGES)

    items: List[Any]
    if isinstance(model_alias_or_stack, (str, Mapping)):
        items = [model_alias_or_stack]
    elif isinstance(model_alias_or_stack, Sequence):
        items = list(model_alias_or_stack)
    else:
        items = [str(model_alias_or_stack)]

    required: List[str] = list(COLAB_SERVING_REQUIRED_PACKAGES)

    def _add_pkg(pkg: str) -> None:
        if pkg not in required:
            required.append(pkg)

    catalog = get_model_catalog(config)
    has_qwen4_item = False
    has_non_qwen4_llm = False
    for item in items:
        raw_alias = str(item.get("alias") or item.get("model") or "") if isinstance(item, Mapping) else str(item or "")
        item_prec = (item.get("precision") if isinstance(item, Mapping) else None) or precision
        if "@" in raw_alias and not Path(raw_alias).expanduser().exists():
            raw_alias, inline_p = raw_alias.split("@", 1)
            item_prec = item_prec or inline_p.strip()
        raw_alias = raw_alias.strip()
        prof = catalog.get(raw_alias) or resolve_model_profile(raw_alias, config=config)

        is_image = prof.get("modality") == "image" or prof.get("model_type") == "diffusion_image"
        item_is_qwen4 = (not is_image) and is_qwen4_model(prof, config=config)
        if item_is_qwen4:
            has_qwen4_item = True
            _add_pkg(os.environ.get("PLATODOOM_QWEN4_VLLM_WHEEL") or QWEN4_VLLM_WHEEL_SPEC)
            for q4_pkg in QWEN4_RUNTIME_PACKAGES:
                _add_pkg(q4_pkg)
            continue

        if is_image:
            _add_pkg("diffusers")
            _add_pkg("accelerate>=0.34.0")
        else:
            has_non_qwen4_llm = True
            _add_pkg(VLLM_STANDARD_RUNTIME["vllm_spec"])
            _add_pkg("fastsafetensors")

        try:
            var_info = resolve_model_precision_variant(
                prof["alias"],
                precision=item_prec,
                gpu_tier=canonical_tier,
                config=config,
            )
            q_method = str(var_info.get("quant_method") or "").lower()
            repo_id_low = str(var_info.get("hf_repo_id") or "").lower()
        except Exception:
            q_method = ""
            repo_id_low = str(prof.get("quantized_hf_repo_id") or prof.get("hf_repo_id") or "").lower()

        for q_key, pkgs in QUANT_METHOD_REQUIRED_PACKAGES.items():
            if q_key == q_method or (q_key in ("gptq", "awq", "fp8", "compressed-tensors") and q_key in repo_id_low):
                for p in pkgs:
                    _add_pkg(p)

    if has_qwen4_item and not has_non_qwen4_llm:
        required = [p for p in required if p != "transformers>=4.49.0" and not p.startswith("vllm==0.33.")]

    return required


def _is_mtp_tensor_name(tensor_name: str) -> bool:
    """Returns True iff tensor belongs to Multi-Token Prediction (`mtp.*` / `model.mtp.*`) weights."""
    t_low = str(tensor_name or "").strip().lower()
    return t_low.startswith(("mtp.", "model.mtp."))


def checkpoint_has_mtp_weights(checkpoint_dir: Union[str, Path, None]) -> bool:
    """O(1) safetensors index/header scan checking whether a staged checkpoint contains `mtp.*` / `model.mtp.*` tensors."""
    if not checkpoint_dir:
        return False
    try:
        ckpt_path = Path(str(checkpoint_dir)).expanduser()
        if not ckpt_path.exists() or not ckpt_path.is_dir():
            return False
    except Exception:
        return False

    index_file = ckpt_path / "model.safetensors.index.json"
    if index_file.is_file():
        try:
            idx_data = json.loads(index_file.read_text(encoding="utf-8"))
            weight_map = idx_data.get("weight_map") if isinstance(idx_data, Mapping) else None
            if isinstance(weight_map, Mapping):
                return any(_is_mtp_tensor_name(str(k)) for k in weight_map.keys())
        except Exception:
            pass

    for sp in sorted(p for p in ckpt_path.glob("*.safetensors") if p.is_file()):
        try:
            with sp.open("rb") as fh:
                raw_len = fh.read(8)
                if len(raw_len) != 8:
                    continue
                (hdr_len,) = struct.unpack("<Q", raw_len)
                if hdr_len <= 0 or hdr_len > 64 * 1024 * 1024:
                    continue
                hdr_obj = json.loads(fh.read(hdr_len).decode("utf-8"))
            if isinstance(hdr_obj, Mapping) and any(_is_mtp_tensor_name(str(k)) for k in hdr_obj.keys()):
                return True
        except Exception:
            continue
    return False


def resolve_vllm_model_parser_spec(
    model_alias_or_arch: str,
    *,
    tokenizer_meta: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Resolves exact `vllm serve` `--reasoning-parser`, `--tool-call-parser`, `--enable-auto-tool-choice`,
    hybrid Mamba/GDN flags, and `enable_thinking` support for each model family in `[01]`–`[14]` (Spec 869 §3.3).
    """
    raw = str(model_alias_or_arch or "").strip()
    if "@" in raw and not Path(raw).expanduser().exists():
        raw = raw.split("@", 1)[0].strip()
    low = raw.lower()

    prof = BUILTIN_MODEL_CATALOG.get(raw) or BUILTIN_MODEL_CATALOG.get(low)
    model_type = str((prof or {}).get("model_type") or "").lower()
    alias = str((prof or {}).get("alias") or low)

    if not model_type:
        mod_cfg, tok_cfg, _, _ = _load_local_or_cached_metadata(raw)
        fam = classify_model_family_neutral(
            raw,
            model_config=mod_cfg or None,
            tokenizer_config=dict(tokenizer_meta) if isinstance(tokenizer_meta, Mapping) else (tok_cfg or None),
        )
        model_type = str(fam.get("architecture_family") or fam.get("model_type") or "").lower()

    is_qwen4 = (
        model_type in ("qwen4_moe", "qwen4_moe_text", "qwen4")
        or alias in QWEN4_MODEL_ALIASES
        or is_qwen4_model(raw)
    )
    is_qwen3_coder = (
        alias == "qwen-coder-30b-moe"
        or "qwen3-coder" in low
        or "qwen-coder-30b" in low
    )
    is_qwen35 = (
        not is_qwen4
        and (
            model_type in ("qwen3_5", "qwen3_5_moe")
            or alias in ("qwen-9b", "qwen-27b", "qwen3.8-27b", "qwen-27b-38", "qwen-35b-moe", "qwen-122b-moe")
            or any(t in low for t in ("qwen3.5", "qwen3_5", "qwen3.6", "qwen3_6", "qwen3.8", "qwen3_8"))
        )
    )
    is_r1 = (
        model_type == "deepseek_r1"
        or alias in ("r1-7b", "r1-14b", "r1-32b")
        or "deepseek-r1" in low
        or "r1-distill" in low
    )
    is_deepseek_v2 = (
        model_type in ("deepseek_v2", "deepseek_v3")
        or alias == "deepseek-v2-lite"
        or "deepseek-v2" in low
    )
    is_qwen3 = (
        not is_qwen4
        and not is_qwen35
        and not is_qwen3_coder
        and (
            model_type in ("qwen3", "qwen3_moe")
            or alias in ("qwen-4b", "qwen-8b", "qwen-14b", "qwen-30b-moe")
            or bool(re.search(r"qwen[-_]?3(?![._]?[568])", low))
        )
    )

    if is_qwen4:
        return {
            "family": "qwen4_moe",
            "reasoning_parser": "qwen4",
            "tool_call_parser": "qwen4",
            "enable_auto_tool_choice": True,
            "mamba_ssm_cache_dtype": "auto",
            "language_model_only": True,
            "supports_enable_thinking": True,
            "client_prompt_tool_fallback": False,
        }
    if is_qwen35:
        return {
            "family": "qwen3_5",
            "reasoning_parser": "qwen3",
            "tool_call_parser": "qwen3_coder",
            "enable_auto_tool_choice": True,
            "mamba_ssm_cache_dtype": "auto",
            "language_model_only": True,
            "supports_enable_thinking": True,
            "client_prompt_tool_fallback": False,
        }
    if is_qwen3_coder:
        # [08] Qwen3-Coder-30B-A3B-Instruct has NO `<think>` block in chat_template — NEVER pass `--reasoning-parser`!
        return {
            "family": "qwen3_coder",
            "reasoning_parser": None,
            "tool_call_parser": "qwen3_coder",
            "enable_auto_tool_choice": True,
            "mamba_ssm_cache_dtype": None,
            "language_model_only": False,
            "supports_enable_thinking": False,
            "client_prompt_tool_fallback": False,
        }
    if is_qwen3:
        return {
            "family": "qwen3",
            "reasoning_parser": "qwen3",
            "tool_call_parser": "hermes",
            "enable_auto_tool_choice": True,
            "mamba_ssm_cache_dtype": None,
            "language_model_only": False,
            "supports_enable_thinking": True,
            "client_prompt_tool_fallback": False,
        }
    if is_r1:
        return {
            "family": "deepseek_r1_distill",
            "reasoning_parser": "deepseek_r1",
            "tool_call_parser": None,
            "enable_auto_tool_choice": False,
            "mamba_ssm_cache_dtype": None,
            "language_model_only": False,
            "supports_enable_thinking": False,
            "client_prompt_tool_fallback": True,
        }
    if is_deepseek_v2:
        return {
            "family": "deepseek_v2_lite",
            "reasoning_parser": None,
            "tool_call_parser": None,
            "enable_auto_tool_choice": False,
            "mamba_ssm_cache_dtype": None,
            "language_model_only": False,
            "supports_enable_thinking": False,
            "client_prompt_tool_fallback": True,
        }
    return {
        "family": model_type or "generic_causal_lm",
        "reasoning_parser": None,
        "tool_call_parser": None,
        "enable_auto_tool_choice": False,
        "mamba_ssm_cache_dtype": None,
        "language_model_only": False,
        "supports_enable_thinking": False,
        "client_prompt_tool_fallback": True,
    }


def resolve_omp_model_compat(
    model_alias_or_arch: str,
    *,
    tokenizer_meta: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Resolves `omp` (`models.yml`) reasoning flag and OpenAI-completions `compat` fields from catalog/protocol metadata."""
    parser_spec = resolve_vllm_model_parser_spec(model_alias_or_arch, tokenizer_meta=tokenizer_meta)
    family = str(parser_spec.get("family") or "").strip().lower()
    has_reasoning = bool(parser_spec.get("reasoning_parser") is not None)
    supports_enable_thinking = bool(parser_spec.get("supports_enable_thinking", False))

    if not has_reasoning and family not in (
        "qwen4_moe",
        "qwen3_5",
        "qwen3_coder",
        "qwen3",
        "deepseek_r1_distill",
        "deepseek_v2_lite",
    ):
        try:
            proto = introspect_model_protocol(str(model_alias_or_arch or "").strip(), allow_remote=False)
            if proto.get("forces_think_prefix") or proto.get("default_enable_thinking"):
                has_reasoning = True
                if proto.get("supports_enable_thinking_kwarg"):
                    supports_enable_thinking = True
        except Exception:
            pass

    compat: Dict[str, Any] = {
        "supportsStore": False,
        "supportsDeveloperRole": False,
        "maxTokensField": "max_tokens",
        "reasoningContentField": "reasoning_content",
        "streamMarkupHealingPattern": "qwen" if family in ("qwen4_moe", "qwen3_5", "qwen3", "qwen3_coder") else "thinking",
    }
    if has_reasoning:
        if supports_enable_thinking or family in ("qwen4_moe", "qwen3_5", "qwen3"):
            compat["thinkingFormat"] = "qwen-chat-template"
        elif family == "deepseek_r1_distill":
            compat["thinkingFormat"] = "openai"
    else:
        compat["supportsReasoningParams"] = False

    return {
        "family": family,
        "reasoning": bool(has_reasoning),
        "supportsTools": True,
        "compat": compat,
    }


OMP_DEFAULT_SYSTEM_OVERHEAD_TOKENS: int = 2300
OMP_FULL_TOOLSET_OVERHEAD_TOKENS: int = 5200
OMP_PER_TOOL_SCHEMA_TOKENS: int = 460
OMP_COMPACT_CODING_TOOLS: Tuple[str, ...] = (
    "read",
    "write",
    "edit",
    "bash",
    "grep",
    "glob",
    "todo",
)

_CLASS_C_LARGE_REASONING_MODELS = frozenset(
    {
        "qwen-27b",
        "qwen-27b-36",
        "qwen3.8-27b",
        "qwen-27b-38",
        "qwen-35b-moe",
        "qwen-30b-moe",
        "qwen-122b-moe",
        "qwen4-35b-official",
        "qwen4-cyberfrost-35b",
        "qwen4-obliteratus-35b",
    }
)
_CLASS_B_NON_REASONING_MODELS = frozenset(
    {
        "deepseek-v2-lite",
        "qwen-coder-30b-moe",
    }
)


def resolve_model_context_profile(
    model_alias_or_id: str,
    *,
    context_window: int,
    active_tools: Optional[Sequence[str]] = None,
    compact_tools: bool = False,
    requested_max_tokens: Optional[int] = None,
    config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Resolves model-family context-engineering budgets, compaction overlay, and feasibility gates (Spec 874 §3 & §4.3-4.4).

    Covers all 14 `PRIORITY_TEXT_MODELS` (Classes A/B/C/D) plus custom HF repositories.
    """
    raw_id = str(model_alias_or_id or "").strip()
    clean_id = raw_id.split("@", 1)[0].strip() if ("@" in raw_id and not Path(raw_id).expanduser().exists()) else raw_id

    profile: Dict[str, Any] = {}
    canonical_alias = clean_id
    if clean_id:
        try:
            profile = resolve_model_profile(clean_id, config=config)
            canonical_alias = str(profile.get("alias") or profile.get("model_alias") or clean_id)
        except ValueError:
            profile = {}

    compat_info = resolve_omp_model_compat(canonical_alias or clean_id)
    reasoning = bool(compat_info.get("reasoning", False))

    eff_window = max(1024, int(context_window or 16384))
    low_id = f"{canonical_alias} {clean_id}".lower()

    if canonical_alias == "r1-32b" or "r1-distill-qwen-32b" in low_id:
        profile_class = "class_d_heavy_reasoning"
        reasoning = True
    elif canonical_alias in _CLASS_B_NON_REASONING_MODELS or not reasoning:
        profile_class = "class_b_non_reasoning"
        reasoning = False
    elif canonical_alias in _CLASS_C_LARGE_REASONING_MODELS or eff_window >= 24576:
        profile_class = "class_c_large_reasoning"
    else:
        profile_class = "class_a_compact_reasoning"

    if eff_window <= 16384:
        recommended_max_write_lines = 150
    elif eff_window <= 32768:
        recommended_max_write_lines = 220
    else:
        recommended_max_write_lines = 500

    append_system_prompt: Optional[str] = None
    if eff_window <= 32768:
        append_system_prompt = (
            f"Context discipline ({eff_window}-token window): "
            "1) Use targeted ranged reads via inline path selectors (`read` with `path=\"file:start-end\"`, never bare full-file reads of large docs) and `grep`. "
            "2) Keep bash outputs bounded (head/tail/filtered) so verbose logs never overflow context. "
            f"3) Split large file writes (> {recommended_max_write_lines} lines) into an initial write plus incremental edits to avoid stop=length truncation."
        )

    addendum_tokens = math.ceil(len(append_system_prompt) / 3.0) if append_system_prompt else 0

    if active_tools is not None:
        norm_tools = [str(t).strip() for t in active_tools if str(t).strip()]
        tool_overhead = min(OMP_FULL_TOOLSET_OVERHEAD_TOKENS, len(norm_tools) * OMP_PER_TOOL_SCHEMA_TOKENS)
    elif compact_tools:
        tool_overhead = min(OMP_FULL_TOOLSET_OVERHEAD_TOKENS, len(OMP_COMPACT_CODING_TOOLS) * OMP_PER_TOOL_SCHEMA_TOKENS)
    else:
        tool_overhead = OMP_FULL_TOOLSET_OVERHEAD_TOKENS

    omp_overhead_tokens = OMP_DEFAULT_SYSTEM_OVERHEAD_TOKENS + tool_overhead + addendum_tokens

    # Window-tiered target output reserve (R_out) and class Turn-0 prompt ceiling
    if profile_class == "class_d_heavy_reasoning":
        if eff_window >= 262144:
            baseline_r_out, class_cap = 12288, int(eff_window * 0.50)
        elif eff_window >= 65536:
            baseline_r_out, class_cap = 12288, 16000
        elif eff_window >= 24576:
            baseline_r_out, class_cap = 8192, 5500
        else:
            baseline_r_out, class_cap = 8192, 2048
    elif profile_class == "class_b_non_reasoning":
        if eff_window >= 262144:
            baseline_r_out, class_cap = 8192, int(eff_window * 0.50)
        elif eff_window >= 65536:
            baseline_r_out, class_cap = 8192, 20000
        elif eff_window >= 24576:
            baseline_r_out, class_cap = 4096, 8000
        else:
            baseline_r_out, class_cap = 3072, 3500
    else:
        if eff_window >= 262144:
            baseline_r_out, class_cap = 8192, int(eff_window * 0.50)
        elif eff_window >= 65536:
            baseline_r_out, class_cap = 8192, 18000
        elif eff_window >= 24576:
            baseline_r_out, class_cap = 6144, 6500
        else:
            baseline_r_out, class_cap = 4096, 2500

    target_r_out = (
        int(requested_max_tokens)
        if (isinstance(requested_max_tokens, (int, float)) and not isinstance(requested_max_tokens, bool) and int(requested_max_tokens) > 0)
        else baseline_r_out
    )

    # First-principles feasibility & proportional maxTokens clamp gate (Spec 874 §3.2 & §4.3.4)
    feasible = True
    budget_warning: Optional[str] = None
    window_out_cap = (4096 if reasoning else 3072) if eff_window <= 16384 else target_r_out
    net_raw = eff_window - omp_overhead_tokens - target_r_out
    if net_raw < 4096 or (eff_window <= 16384 and target_r_out > window_out_cap):
        raw_clamped = max(2048, min(target_r_out, window_out_cap, eff_window - omp_overhead_tokens - 4096))
        clamped_r_out = max(2048, (raw_clamped // 256) * 256)
        net_after_clamp = eff_window - omp_overhead_tokens - clamped_r_out
        if net_after_clamp >= 4096:
            eff_r_out = clamped_r_out
            budget_warning = (
                f"Proportional maxTokens clamp for '{canonical_alias}' at context_window={eff_window}: "
                f"reduced output reserve {target_r_out} -> {eff_r_out} "
                f"(omp_overhead={omp_overhead_tokens}, net_working={net_after_clamp}) to preserve >= 4096 working tokens."
            )
        else:
            net_min_floor = eff_window - omp_overhead_tokens - 2048
            eff_r_out = 2048
            if net_min_floor >= 2048:
                budget_warning = (
                    f"Tight context window warning for '{canonical_alias}' at context_window={eff_window}: "
                    f"clamped output reserve {target_r_out} -> 2048 "
                    f"(omp_overhead={omp_overhead_tokens}, net_working={net_min_floor})."
                )
            else:
                feasible = False
                budget_warning = (
                    f"Unfeasible context budget for '{canonical_alias}': "
                    f"context_window={eff_window} - omp_overhead={omp_overhead_tokens} - min_output_reserve=2048 "
                    f"= {net_min_floor} (< 2048 minimum viable working window)."
                )
    else:
        eff_r_out = target_r_out

    net_working = eff_window - omp_overhead_tokens - eff_r_out
    turn0_alpha = 0.50
    if feasible:
        raw_turn0 = int(math.floor(net_working * turn0_alpha))
        safe_ceiling = max(1024, net_working - 1024)
        max_turn0 = max(1024, min(class_cap, raw_turn0, safe_ceiling))
    else:
        max_turn0 = 0

    # Dynamic native `omp` compaction overlay calibrated to live window tier (Spec 874 §4.4)
    if eff_window <= 16384:
        comp_threshold = 72
        comp_reserve = 4096 if reasoning else 3584
        comp_keep_recent = min(2500, max(1024, net_working - 1024)) if feasible else 1024
        comp_v2_budget = 4096
        comp_async = False
    elif eff_window <= 32768:
        comp_threshold = 78
        comp_reserve = 6144 if profile_class == "class_d_heavy_reasoning" else 5120
        comp_keep_recent = 6000
        comp_v2_budget = 10240
        comp_async = False
    else:
        comp_threshold = 82
        comp_reserve = 8192
        comp_keep_recent = 14000
        comp_v2_budget = 24576
        comp_async = True

    return {
        "canonical_alias": canonical_alias,
        "profile_class": profile_class,
        "reasoning": reasoning,
        "context_window": eff_window,
        "chars_per_token": 3.0,
        "omp_overhead_tokens": omp_overhead_tokens,
        "output_reserve_tokens": eff_r_out,
        "baseline_output_tokens": baseline_r_out,
        "net_working_budget_tokens": net_working,
        "turn0_alpha": turn0_alpha,
        "max_turn0_prompt_tokens": max_turn0,
        "feasible": feasible,
        "budget_warning": budget_warning,
        "compaction_overlay": {
            "enabled": True,
            "thresholdPercent": comp_threshold,
            "reserveTokens": comp_reserve,
            "keepRecentTokens": comp_keep_recent,
            "v2RetainedMessageBudget": comp_v2_budget,
            "asyncEnabled": comp_async,
        },
        "append_system_prompt": append_system_prompt,
        "recommended_max_write_lines": recommended_max_write_lines,
    }


def resolve_download_ignore_patterns(
    model_alias_or_repo: str = "",
    *,
    precision: Optional[str] = None,
    quant_method: Optional[str] = None,
    engine: Optional[str] = None,
    config: Optional[Dict[str, Any]] = None,
) -> List[str]:
    """Strict single-format staging filter (FS-015 Contract 4 / §3.4(3)):
    - When `engine` is `'llama.cpp'`/`'gguf'` or a GGUF artifact is targeted, excludes `'*.safetensors'`
      and `'*.safetensors.index.json'` so bundled repos never download unused safetensors shards.
    - Otherwise (`'vllm'`), excludes `'*.gguf'` and `'gguf/*'`.
    """
    raw = str(model_alias_or_repo or "").strip()
    inline_prec: Optional[str] = None
    if "@" in raw and not Path(raw).expanduser().exists():
        raw, inline_prec = raw.split("@", 1)
        raw = raw.strip()
        inline_prec = inline_prec.strip() or None
    eff_prec = (precision or inline_prec or "").strip()
    eff_qmethod = (quant_method or "").strip().lower()
    eff_engine = (engine or "").strip().lower()

    if eff_engine in ("llama.cpp", "llama_cpp", "llamacpp", "gguf"):
        is_gguf = True
    elif eff_engine == "vllm":
        is_gguf = False
    else:
        is_gguf = "gguf" in raw.lower() or "gguf" in eff_prec.lower() or "gguf" in eff_qmethod
        if not is_gguf and raw:
            catalog = get_model_catalog(config)
            prof = catalog.get(raw)
            if prof is not None:
                q_repo = str(prof.get("quantized_hf_repo_id") or "")
                q_map = prof.get("quantized_repo_ids") or {}
                def_precs = prof.get("default_precision_by_gpu") or {}
                if "gguf" in q_repo.lower() and (not eff_prec or eff_prec.upper() in ("Q4", "GGUF") or "gguf" in def_precs.values()):
                    if eff_prec.upper() != "BF16" and eff_prec.lower() != "bfloat16":
                        is_gguf = True
                elif eff_prec and "gguf" in str(q_map.get(eff_prec, "")).lower():
                    is_gguf = True

    if is_gguf:
        return [
            "*.safetensors",
            "*.safetensors.index.json",
            "*.bin",
            "original/*",
            "*.msgpack",
            "*.h5",
            "*.pth",
            "consolidated*",
        ]
    return ["*.gguf", "gguf/*", "*.bin", "original/*", "*.msgpack", "*.h5", "*.pth", "consolidated*"]


def export_colab_catalog_payload(config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Exports the authoritative declarative SSOT catalog payload (`schema_version = 2`) for Colab Cells 1-4.

    Zero custom serving math or KV/concurrency estimator keys appear anywhere in this payload.
    """
    catalog = get_model_catalog(config)
    models_export: Dict[str, Any] = {}
    for alias, prof in catalog.items():
        is_q4 = bool(prof.get("is_qwen4_family", False) or is_qwen4_model(prof))
        is_image = prof.get("modality", "text") == "image"
        raw_variants = prof.get("precision_variants") or {}
        clean_variants: Dict[str, Any] = {}
        for v_code, v_meta in raw_variants.items():
            if not isinstance(v_meta, Mapping):
                continue
            gpu_w = float(v_meta.get("gpu_weights_gib", v_meta.get("weights_gb", 0.0)))
            v_out: Dict[str, Any] = {
                "precision": str(v_meta.get("precision") or v_code),
                "hf_repo_id": str(v_meta.get("hf_repo_id") or prof.get("hf_repo_id") or alias),
                "quant_method": str(v_meta.get("quant_method") or "bfloat16"),
                "online_quantization": v_meta.get("online_quantization"),
                "online_quantization_config": copy.deepcopy(v_meta.get("online_quantization_config")),
                "gpu_weights_gib": gpu_w,
                "weights_gb": gpu_w,
                "ple_host_ram_gib": float(v_meta.get("ple_host_ram_gib", 0.0) or 0.0),
                "vision_weights_gib": float(v_meta.get("vision_weights_gib", 0.0) or 0.0),
                "mtp_weights_gib": float(v_meta.get("mtp_weights_gib", 0.0) or 0.0),
                "disk_gib": float(v_meta.get("disk_gib", gpu_w)),
                "has_mtp": bool(v_meta.get("has_mtp", False)),
            }
            if isinstance(v_meta.get("allowed_gpus"), (list, tuple)):
                v_out["allowed_gpus"] = [str(g) for g in v_meta["allowed_gpus"]]
            clean_variants[str(v_code)] = v_out

        models_export[alias] = {
            "alias": alias,
            "family": prof.get("family", "qwen"),
            "modality": prof.get("modality", "text"),
            "source": prof.get("source", "hf_hub"),
            "storage_uri": prof.get("storage_uri"),
            "hf_repo_id": prof.get("hf_repo_id"),
            "base_hf_repo_id": prof.get("base_hf_repo_id") or prof.get("hf_repo_id"),
            "quantized_hf_repo_id": prof.get("quantized_hf_repo_id"),
            "fallback_hf_repo_id": prof.get("fallback_hf_repo_id") or prof.get("hf_repo_id"),
            "preferred_gpu": prof.get("preferred_gpu", "T4"),
            "supported_hardware_tiers": list(prof.get("supported_hardware_tiers") or prof.get("supported_gpus") or []),
            "supports_vision": bool(prof.get("supports_vision", is_vision_capable_model(alias))),
            "vision_capable": bool(prof.get("vision_capable", is_vision_capable_model(alias))),
            "trust_remote_code": bool(prof.get("trust_remote_code", False)),
            "cuda_only": bool(prof.get("cuda_only", is_q4)),
            "is_qwen4_family": is_q4,
            "is_qwen35_family": bool(prof.get("is_qwen35_family", False)),
            "requires_qwen4_vllm": bool(prof.get("requires_qwen4_vllm", is_q4)),
            "ple_offload": bool(prof.get("ple_offload", False)),
            "has_mtp": bool(prof.get("has_mtp", False)),
            "architecture": prof.get("architecture"),
            "model_type": prof.get("model_type"),
            "loader_kind": prof.get("loader_kind", "causal_lm"),
            "loader_class_name": prof.get("loader_class_name", "AutoModelForCausalLM"),
            "template_family": prof.get("template_family"),
            "stop_token_ids": list(prof.get("stop_token_ids") or []),
            "native_max_position_embeddings": int(
                prof.get("native_max_position_embeddings") or prof.get("max_model_len") or 32768
            ),
            "max_output_tokens": int(prof.get("max_output_tokens") or 8192),
            "vllm_parser_spec": (
                resolve_vllm_model_parser_spec(alias)
                if not is_image
                else None
            ),
            "default_precision_by_gpu": copy.deepcopy(prof.get("default_precision_by_gpu") or {}),
            "precision_variants": clean_variants,
            "gguf_artifacts": copy.deepcopy(list(prof.get("gguf_artifacts") or [])),
        }

    tier_specs = get_hardware_tier_specs()
    compute_dtype_by_gpu = {
        tier: resolve_compute_dtype_for_hardware(tier) for tier in ALL_HARDWARE_TIERS
    }
    gdrive_models_dir = str(
        ((config or {}).get("storage") or {}).get("gdrive_models_dir")
        or "/content/drive/MyDrive/platodoom_models"
    ).strip() or "/content/drive/MyDrive/platodoom_models"
    return {
        "schema_version": 2,
        "gdrive_models_dir": gdrive_models_dir,
        "all_hardware_tiers": list(ALL_HARDWARE_TIERS),
        "priority_text_models": list(PRIORITY_TEXT_MODELS),
        "qwen4_model_aliases": list(QWEN4_MODEL_ALIASES),
        "qwen4_runtime": {
            "venv_dir": QWEN4_VLLM_VENV_DIR,
            "vllm_bin": QWEN4_VLLM_BIN,
            "wheel_index_url": QWEN4_VLLM_WHEEL_INDEX_URL,
            "wheel_spec": QWEN4_VLLM_WHEEL_SPEC,
            "runtime_packages": list(QWEN4_RUNTIME_PACKAGES),
        },
        "vllm_standard_runtime": copy.deepcopy(VLLM_STANDARD_RUNTIME),
        "llama_cpp_runtime": copy.deepcopy(LLAMA_CPP_RUNTIME),
        "gpu_tier_specs": tier_specs,
        "hardware_tiers": copy.deepcopy(tier_specs),
        "compute_dtype_by_gpu": compute_dtype_by_gpu,
        "colab_serving_required_packages": list(COLAB_SERVING_REQUIRED_PACKAGES),
        "tpu_safe_serving_packages": list(TPU_SAFE_SERVING_PACKAGES),
        "models": models_export,
        "hardware_stack_presets": copy.deepcopy(HARDWARE_STACK_PRESETS),
    }


def verify_cross_stage_model_contract(
    model_alias: str,
    gpu_tier: Optional[str] = None,
    *,
    precision: Optional[str] = None,
    engine_preference: Optional[str] = None,
    config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Verifies end-to-end declarative cross-stage contract closure across catalog, runtime packages,
    compute dtype, single-format download ignore filters, and dual-engine compatibility (FS-015).
    """
    profile = resolve_model_profile(model_alias, config=config)
    canonical_alias = str(profile["alias"])
    modality = str(profile.get("modality", "text"))
    eff_tier = normalize_hardware_tier(
        gpu_tier or str(profile.get("preferred_gpu") or "T4"),
        allow_auto=False,
    )
    tier_spec = GPU_TIER_SPECS[eff_tier]
    accelerator_type = str(tier_spec["accelerator_type"])
    compute_dtype = resolve_compute_dtype_for_hardware(eff_tier)

    sel = select_engine_and_artifact(
        canonical_alias,
        gpu_tier=eff_tier,
        engine_preference=engine_preference or "auto",
        requested_precision=precision,
        config=config,
    )
    engine = str(sel.get("engine") or ("diffusion" if modality == "image" else "vllm"))
    resolved_repo = str(sel.get("selected_repo") or profile["hf_repo_id"])
    norm_prec = str(sel.get("selected_precision") or "BF16")
    weights_gb = float(sel.get("gpu_weights_gib") or 0.0)
    if engine == "llama.cpp":
        quant_method = "gguf"
    elif isinstance(sel.get("variant"), Mapping):
        quant_method = str(sel["variant"].get("quant_method") or "bfloat16")
    else:
        quant_method = "gguf" if "gguf" in resolved_repo.lower() else ("fp8" if norm_prec.lower() == "fp8" else "bfloat16")

    mod_cfg, _, _, _ = _load_local_or_cached_metadata(resolved_repo)
    ckpt_quant_cfg = mod_cfg.get("quantization_config") if isinstance(mod_cfg, dict) else None

    required_pkgs = resolve_required_runtime_packages(
        canonical_alias,
        precision=precision or norm_prec,
        gpu_tier=eff_tier,
        engine=engine,
        config=config,
    )
    ignore_patterns = resolve_download_ignore_patterns(
        canonical_alias,
        precision=precision or norm_prec,
        quant_method=quant_method,
        engine=engine if engine in ("vllm", "llama.cpp") else None,
        config=config,
    )

    is_gguf_repo = engine == "llama.cpp" or "gguf" in resolved_repo.lower() or quant_method == "gguf"
    if is_gguf_repo:
        filter_safe = ("*.gguf" not in ignore_patterns) and ("*.safetensors" in ignore_patterns)
    else:
        filter_safe = "*.gguf" in ignore_patterns
    no_bnb = not any("bitsandbytes" in str(p).lower() for p in required_pkgs)
    tpu_safe = (
        not any(any(p.startswith(c_pkg) for c_pkg in CUDA_ONLY_PACKAGES) for p in required_pkgs)
        if accelerator_type == "TPU"
        else True
    )

    avail_vram_gb = float(tier_spec["usable_vram_gib"])
    vram_compatible = bool(sel.get("compatible"))

    return {
        "valid": bool(filter_safe and tpu_safe and no_bnb),
        "model_alias": canonical_alias,
        "modality": modality,
        "gpu_tier": eff_tier,
        "accelerator_type": accelerator_type,
        "compute_dtype": compute_dtype,
        "engine": engine,
        "memory_placement": sel.get("memory_placement"),
        "requested_precision": str(precision or norm_prec),
        "normalized_precision": norm_prec,
        "quant_method": quant_method,
        "base_hf_repo_id": str(profile.get("base_hf_repo_id") or profile["hf_repo_id"]),
        "quantized_hf_repo_id": str(profile.get("quantized_hf_repo_id") or profile["hf_repo_id"]),
        "resolved_checkpoint_repo_id": resolved_repo,
        "checkpoint_quantization_config": ckpt_quant_cfg,
        "required_packages": required_pkgs,
        "ignore_patterns": ignore_patterns,
        "filter_safe": filter_safe,
        "tpu_safe": tpu_safe,
        "loader_kind": str(profile.get("loader_kind", "causal_lm")),
        "loader_class_name": str(profile.get("loader_class_name", "AutoModelForCausalLM")),
        "is_qwen35_family": bool(profile.get("is_qwen35_family", False)),
        "is_qwen4_family": bool(profile.get("is_qwen4_family", False) or is_qwen4_model(profile)),
        "available_vram_gb": avail_vram_gb,
        "required_min_vram_gb": round(weights_gb, 2),
        "weights_gb": weights_gb,
        "vram_compatible": vram_compatible,
    }


def verify_all_catalog_cross_stage_contracts(config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Audits every catalog model across its preferred and supported hardware tiers (Spec 868 §5)."""
    catalog = get_model_catalog(config)
    results: Dict[str, Dict[str, Any]] = {}
    violations: List[str] = []
    all_valid = True
    for alias, prof in catalog.items():
        preferred_tier = str(prof.get("preferred_gpu") or "T4")
        contract = verify_cross_stage_model_contract(alias, preferred_tier, config=config)
        results[alias] = contract
        if not contract["valid"] or not contract["vram_compatible"]:
            all_valid = False
            violations.append(f"{alias}@{preferred_tier}: valid={contract['valid']}, vram_compatible={contract['vram_compatible']}")
    return {
        "ok": all_valid,
        "all_valid": all_valid,
        "model_count": len(results),
        "models_checked": len(results),
        "tiers_checked": list(ALL_HARDWARE_TIERS),
        "violations": violations,
        "contracts": results,
    }


def _extract_token_str(token_entry: Any) -> Optional[str]:
    if token_entry is None:
        return None
    if isinstance(token_entry, str):
        return token_entry
    if isinstance(token_entry, dict):
        return token_entry.get("content")
    return str(token_entry)


def introspect_model_protocol(
    hf_repo_id_or_local_dir: str,
    token: Optional[str] = None,
    tokenizer_config: Optional[Dict[str, Any]] = None,
    model_config: Optional[Dict[str, Any]] = None,
    generation_config: Optional[Dict[str, Any]] = None,
    chat_template_override: Optional[str] = None,
    *,
    local_dir: Optional[str | Path] = None,
    config: Optional[Dict[str, Any]] = None,
    allow_remote: bool = False,
    allow_network: Optional[bool] = None,
) -> Dict[str, Any]:
    """
    Deterministically inspects tokenizer_config.json, chat_template.jinja, config.json, and
    generation_config.json to produce an architecture-neutral ModelProtocolProfile (FR-3.3, AC-6, Spec 862).
    """
    if allow_network is not None:
        allow_remote = bool(allow_network)
    target = (hf_repo_id_or_local_dir or "Qwen/Qwen3.5-9B").strip()
    custom_entry: Dict[str, Any] = {}
    if isinstance(config, dict):
        custom_map = (config.get("models") or {}).get("custom") or {}
        if isinstance(custom_map, dict) and target in custom_map and isinstance(custom_map[target], dict):
            custom_entry = custom_map[target]

    effective_repo = str(custom_entry.get("hf_repo_id") or target)
    canonical_key = _REPO_METADATA_ALIASES.get(
        effective_repo,
        _REPO_METADATA_ALIASES.get(effective_repo.lower(), effective_repo),
    )

    eff_local_arg = local_dir or custom_entry.get("local_dir")
    local_path = Path(eff_local_arg).expanduser() if eff_local_arg else Path(target).expanduser()
    is_local_dir = False if (not eff_local_arg and target in BUILTIN_MODEL_CATALOG) else local_path.is_dir()
    local_mtime_ns = 0
    if is_local_dir:
        for fname in ("config.json", "tokenizer_config.json", "generation_config.json", "chat_template.jinja"):
            fp = local_path / fname
            if fp.is_file():
                try:
                    local_mtime_ns = max(local_mtime_ns, fp.stat().st_mtime_ns)
                except OSError:
                    pass

    can_cache = (
        tokenizer_config is None
        and model_config is None
        and generation_config is None
        and chat_template_override is None
        and not custom_entry
    )
    hf_cache_env_sig = f"{os.environ.get('HF_HUB_CACHE', '')}|{os.environ.get('HF_HOME', '')}"
    cache_key = (target, str(eff_local_arg or ""), bool(allow_remote), local_mtime_ns, hf_cache_env_sig)
    if can_cache:
        with _PROTOCOL_CACHE_LOCK:
            cached_prof = _PROTOCOL_INTROSPECTION_CACHE.get(cache_key)
            if cached_prof is not None:
                return copy.deepcopy(cached_prof)

    tok_cfg: Dict[str, Any] = dict(tokenizer_config) if isinstance(tokenizer_config, dict) else {}
    mod_cfg: Dict[str, Any] = dict(model_config) if isinstance(model_config, dict) else {}
    gen_cfg: Dict[str, Any] = dict(generation_config) if isinstance(generation_config, dict) else {}
    jinja_text: str = chat_template_override or ""

    # Tier 1: Local directory on disk
    if is_local_dir:
        if not tok_cfg:
            tok_file = local_path / "tokenizer_config.json"
            if tok_file.is_file():
                try:
                    tok_cfg = json.loads(tok_file.read_text(encoding="utf-8"))
                except Exception:
                    tok_cfg = {}
        if not mod_cfg:
            cfg_file = local_path / "config.json"
            if cfg_file.is_file():
                try:
                    mod_cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
                except Exception:
                    mod_cfg = {}
        if not gen_cfg:
            gen_file = local_path / "generation_config.json"
            if gen_file.is_file():
                try:
                    gen_cfg = json.loads(gen_file.read_text(encoding="utf-8"))
                except Exception:
                    gen_cfg = {}
        jinja_file = local_path / "chat_template.jinja"
        if not jinja_text and jinja_file.is_file():
            try:
                jinja_text = jinja_file.read_text(encoding="utf-8")
            except Exception:
                jinja_text = ""

    # Tier 2: Local HuggingFace cache snapshot (single snapshot dir stat per repo candidate, zero network)
    if not (tok_cfg and mod_cfg) and not is_local_dir:
        for repo_cand in dict.fromkeys([canonical_key, effective_repo]):
            if "/" in repo_cand and not repo_cand.startswith((".", "/")):
                snap_dir = _find_local_hf_snapshot_dir(repo_cand)
                if snap_dir is None:
                    continue
                if not tok_cfg:
                    tok_snap = snap_dir / "tokenizer_config.json"
                    if tok_snap.is_file():
                        try:
                            tok_cfg = json.loads(tok_snap.read_text(encoding="utf-8"))
                        except Exception:
                            tok_cfg = {}
                if not mod_cfg:
                    cfg_snap = snap_dir / "config.json"
                    if cfg_snap.is_file():
                        try:
                            mod_cfg = json.loads(cfg_snap.read_text(encoding="utf-8"))
                        except Exception:
                            mod_cfg = {}
                if not gen_cfg:
                    gen_snap = snap_dir / "generation_config.json"
                    if gen_snap.is_file():
                        try:
                            gen_cfg = json.loads(gen_snap.read_text(encoding="utf-8"))
                        except Exception:
                            gen_cfg = {}
                if not jinja_text:
                    jinja_snap = snap_dir / "chat_template.jinja"
                    if jinja_snap.is_file():
                        try:
                            jinja_text = jinja_snap.read_text(encoding="utf-8")
                        except Exception:
                            jinja_text = ""
                if tok_cfg or mod_cfg:
                    break

    # Tier 3: Bundled ground-truth metadata snapshot (< 0.1 ms offline fast-path)
    bundled_entry = BUNDLED_MODEL_METADATA.get(canonical_key)
    if bundled_entry is None:
        for b_key, b_val in BUNDLED_MODEL_METADATA.items():
            if b_key.lower() == canonical_key.lower():
                bundled_entry = b_val
                break
    if bundled_entry is not None:
        if not tok_cfg:
            tok_cfg = dict(bundled_entry.get("tokenizer_config", {}))
        if not mod_cfg:
            mod_cfg = dict(bundled_entry.get("model_config", {}))
        if not gen_cfg:
            gen_cfg = dict(bundled_entry.get("generation_config", {}))

    # Tier 4: Optional remote HuggingFace Hub download only when explicitly allowed
    if allow_remote and not tok_cfg and not mod_cfg and "/" in effective_repo and not is_local_dir:
        try:
            import huggingface_hub

            eff_token = token or os.environ.get("PLATODOOM_HF_TOKEN") or os.environ.get("HF_TOKEN")
            for fname, dest in (
                ("tokenizer_config.json", tok_cfg),
                ("config.json", mod_cfg),
                ("generation_config.json", gen_cfg),
            ):
                try:
                    dl_path = huggingface_hub.hf_hub_download(
                        repo_id=effective_repo,
                        filename=fname,
                        token=eff_token,
                        etag_timeout=5,
                    )
                    dest.update(json.loads(Path(dl_path).read_text(encoding="utf-8")))
                except Exception:
                    pass
            if not jinja_text and not tok_cfg.get("chat_template"):
                try:
                    dl_jinja = huggingface_hub.hf_hub_download(
                        repo_id=effective_repo,
                        filename="chat_template.jinja",
                        token=eff_token,
                        etag_timeout=5,
                    )
                    jinja_text = Path(dl_jinja).read_text(encoding="utf-8")
                except Exception:
                    pass
        except Exception:
            pass

    if custom_entry:
        if custom_entry.get("model_type") and not mod_cfg.get("model_type"):
            mod_cfg["model_type"] = custom_entry["model_type"]
        if custom_entry.get("architecture") and not mod_cfg.get("architectures"):
            mod_cfg["architectures"] = [custom_entry["architecture"]]

    effective_tok_cfg = dict(tok_cfg)
    if jinja_text and not effective_tok_cfg.get("chat_template"):
        effective_tok_cfg["chat_template"] = jinja_text

    family_info = classify_model_family_neutral(
        canonical_key,
        model_config=mod_cfg or None,
        tokenizer_config=effective_tok_cfg or None,
    )
    architecture_family = str(family_info["architecture_family"])
    architecture = str(family_info["architecture"])
    model_type = str(family_info["model_type"])
    loader_kind = str(family_info["loader_kind"])
    loader_class_name = str(family_info["loader_class_name"])
    is_qwen35_family = bool(family_info["is_qwen35_family"])
    vocab_size = family_info["vocab_size"]
    quantization_config = (
        copy.deepcopy(mod_cfg["quantization_config"])
        if isinstance(mod_cfg.get("quantization_config"), dict)
        else None
    )

    chat_template = jinja_text or str(tok_cfg.get("chat_template") or "")
    bos_token = _extract_token_str(tok_cfg.get("bos_token")) or family_info["bos_token"]
    eos_token = _extract_token_str(tok_cfg.get("eos_token")) or family_info["eos_token"]
    pad_token = _extract_token_str(tok_cfg.get("pad_token")) or family_info["pad_token"]
    template_family = str(custom_entry.get("template_family") or family_info["template_family"])
    target_lower = f"{target} {canonical_key}".lower()

    raw_eos = gen_cfg.get("eos_token_id") if gen_cfg.get("eos_token_id") is not None else mod_cfg.get("eos_token_id")

    if template_family == "deepseek_r1_distill":
        if not chat_template:
            chat_template = DEEPSEEK_R1_DISTILL_CHAT_TEMPLATE_JINJA
        if not bos_token:
            bos_token = "<｜begin▁of▁sentence｜>"
        if not eos_token:
            eos_token = "<｜end▁of▁sentence｜>"

        native_jinja_tools = bool(
            ("if tools" in chat_template or "for tool in tools" in chat_template)
            and "<tools>" in chat_template
        )
        requires_dict_tool_arguments = "arguments|items" in chat_template
        serialize_tools_in_system_prompt = not native_jinja_tools
        # DeepSeek-R1-Distill template ends with `{% if add_generation_prompt and not ns.is_tool %}<｜Assistant｜><think>\n{% endif %}`
        # so role=="tool" leaves ns.is_tool=True and omits `<｜Assistant｜><think>\n` unless serialized as user `<tool_response>`!
        serialize_tool_role_as_user_xml = (
            "not ns.is_tool" in chat_template
            or (
                'role == "tool"' not in chat_template
                and "role == 'tool'" not in chat_template
                and "['role'] == 'tool'" not in chat_template
            )
        )
        supports_enable_thinking_kwarg = "enable_thinking" in chat_template
        forces_think_prefix = ("<think>" in chat_template and not supports_enable_thinking_kwarg) or True
        if isinstance(raw_eos, int):
            eos_token_ids = [raw_eos]
        elif isinstance(raw_eos, list) and raw_eos:
            eos_token_ids = [int(x) for x in raw_eos]
        else:
            eos_token_ids = list(family_info["eos_token_ids"])

        temp = float(gen_cfg.get("temperature", 0.6))
        if temp <= 0.0:
            temp = 0.6
        top_p = float(gen_cfg.get("top_p", 0.95))
        recommended_sampling: Dict[str, Any] = {
            "do_sample": True,
            "temperature": temp,
            "top_p": top_p,
            "max_tokens": 8192,
            "thinking": {"do_sample": True, "temperature": temp, "top_p": top_p, "max_tokens": 8192},
            "non_thinking": {"do_sample": True, "temperature": temp, "top_p": top_p, "max_tokens": 8192},
        }
        emitted_tool_formats = [
            "qwen_json_tag",
            "deepseek_native_tool_call",
            "qwen_xml_function",
            "openai_tool_calls",
        ]
    elif template_family in ("qwen3_chatml", "qwen2_chatml"):
        if not chat_template and template_family == "qwen3_chatml":
            chat_template = QWEN35_CHAT_TEMPLATE_JINJA
        if not eos_token:
            eos_token = "<|im_end|>"
        if not pad_token:
            pad_token = "<|endoftext|>"

        native_jinja_tools = bool(
            ("tools" in chat_template)
            and ("<tools>" in chat_template or "tool_call" in chat_template)
        )
        requires_dict_tool_arguments = ("arguments|items" in chat_template) or (template_family == "qwen3_chatml")
        serialize_tools_in_system_prompt = not native_jinja_tools
        supports_tool_role_in_jinja = (
            'message.role == "tool"' in chat_template
            or "message.role == 'tool'" in chat_template
            or 'message["role"] == "tool"' in chat_template
            or "message['role'] == 'tool'" in chat_template
        )
        serialize_tool_role_as_user_xml = not supports_tool_role_in_jinja if chat_template else False
        supports_enable_thinking_kwarg = (
            ("enable_thinking" in chat_template) or (template_family == "qwen3_chatml")
        )
        forces_think_prefix = "<think>" in chat_template and not supports_enable_thinking_kwarg

        if isinstance(raw_eos, list) and raw_eos:
            eos_token_ids = [int(x) for x in raw_eos]
        elif isinstance(raw_eos, int):
            eos_token_ids = [raw_eos]
        else:
            eos_token_ids = list(family_info["eos_token_ids"])

        default_temp = 1.0 if ("35b" in target_lower or "3.6" in target_lower) else (0.2 if template_family == "qwen2_chatml" else 0.6)
        think_temp = float(gen_cfg.get("temperature", default_temp))
        top_p = float(gen_cfg.get("top_p", 0.8 if template_family == "qwen2_chatml" else 0.95))
        top_k = int(gen_cfg.get("top_k", 20))
        recommended_sampling = {
            "do_sample": bool(gen_cfg.get("do_sample", True)),
            "temperature": think_temp,
            "top_p": top_p,
            "top_k": top_k,
            "thinking": {
                "do_sample": True,
                "temperature": think_temp,
                "top_p": top_p,
                "top_k": top_k,
            },
            "non_thinking": {
                "do_sample": False,
                "temperature": 0.0,
                "top_p": 1.0,
                "top_k": 1,
            },
        }
        emitted_tool_formats = [
            "qwen_xml_function",
            "qwen_json_tag",
            "openai_tool_calls",
        ]
    else:
        # Neutral DeepSeek-V2/V3, Llama, Mistral, or unknown standard causal_lm family:
        # zero Qwen3.5 template, architecture, or 248046/248044 token assumptions.
        native_jinja_tools = bool(
            ("tools" in chat_template)
            and ("<tools>" in chat_template or "tool_call" in chat_template)
        )
        requires_dict_tool_arguments = "arguments|items" in chat_template
        serialize_tools_in_system_prompt = not native_jinja_tools
        supports_tool_role_in_jinja = any(
            marker in chat_template
            for marker in (
                'message.role == "tool"',
                "message.role == 'tool'",
                'message["role"] == "tool"',
                "message['role'] == 'tool'",
                'role == "tool"',
                "role == 'tool'",
            )
        )
        serialize_tool_role_as_user_xml = not supports_tool_role_in_jinja
        supports_enable_thinking_kwarg = "enable_thinking" in chat_template
        forces_think_prefix = "<think>" in chat_template and not supports_enable_thinking_kwarg

        if isinstance(raw_eos, list) and raw_eos:
            eos_token_ids = [int(x) for x in raw_eos]
        elif isinstance(raw_eos, int):
            eos_token_ids = [raw_eos]
        else:
            eos_token_ids = list(family_info["eos_token_ids"])

        temp = float(gen_cfg.get("temperature", 0.3))
        top_p = float(gen_cfg.get("top_p", 0.95))
        top_k = int(gen_cfg.get("top_k", 20))
        recommended_sampling = {
            "do_sample": bool(gen_cfg.get("do_sample", temp > 0.0)),
            "temperature": temp,
            "top_p": top_p,
            "top_k": top_k,
            "thinking": {"do_sample": True, "temperature": max(temp, 0.6), "top_p": top_p, "top_k": top_k},
            "non_thinking": {"do_sample": False, "temperature": 0.0, "top_p": 1.0, "top_k": 1},
        }
        emitted_tool_formats = [
            "qwen_json_tag",
            "openai_tool_calls",
        ]

    if isinstance(vocab_size, int) and vocab_size > 0:
        eos_token_ids = [tid for tid in eos_token_ids if isinstance(tid, int) and 0 <= tid < vocab_size]

    raw_pad_id = gen_cfg.get("pad_token_id") if gen_cfg.get("pad_token_id") is not None else mod_cfg.get("pad_token_id")
    pad_token_id: Optional[int] = None
    if isinstance(raw_pad_id, int) and not isinstance(raw_pad_id, bool):
        if raw_pad_id >= 0 and (not isinstance(vocab_size, int) or vocab_size <= 0 or raw_pad_id < vocab_size):
            pad_token_id = raw_pad_id
    if pad_token_id is None and eos_token_ids:
        pad_token_id = eos_token_ids[0]

    default_enable_thinking = bool(template_family == "deepseek_r1_distill" or forces_think_prefix)

    supports_system_role = (
        "system" in chat_template
        or template_family in ("qwen3_chatml", "qwen2_chatml", "deepseek_r1_distill", "deepseek_v2_chat", "generic_chat")
    )
    default_tok_cls = "Qwen2Tokenizer" if architecture_family.startswith("qwen") else "PreTrainedTokenizerFast"

    result = {
        "model_alias": target if target in BUILTIN_MODEL_CATALOG else canonical_key,
        "model_id": canonical_key,
        "hf_repo_id": canonical_key,
        "architecture": architecture,
        "model_type": model_type,
        "architecture_family": architecture_family,
        "loader_kind": loader_kind,
        "loader_class_name": loader_class_name,
        "is_qwen35_family": is_qwen35_family,
        "vocab_size": vocab_size,
        "quantization_config": quantization_config,
        "tokenizer_class": tok_cfg.get("tokenizer_class", default_tok_cls),
        "template_family": template_family,
        "native_jinja_tools": native_jinja_tools,
        "requires_dict_tool_arguments": requires_dict_tool_arguments,
        "serialize_tools_in_system_prompt": serialize_tools_in_system_prompt,
        "serialize_tool_role_as_user_xml": serialize_tool_role_as_user_xml,
        "supports_tool_role": not serialize_tool_role_as_user_xml,
        "supports_system_role": supports_system_role,
        "supports_enable_thinking_kwarg": supports_enable_thinking_kwarg,
        "forces_think_prefix": forces_think_prefix,
        "default_enable_thinking": default_enable_thinking,
        "tool_result_serialization": (
            "user_turn_tool_response_xml" if serialize_tool_role_as_user_xml else "native_tool_role"
        ),
        "emitted_tool_formats": emitted_tool_formats,
        "bos_token": bos_token,
        "eos_token": eos_token,
        "pad_token": pad_token,
        "pad_token_id": pad_token_id,
        "eos_token_ids": eos_token_ids,
        "stop_token_ids": eos_token_ids,
        "stop_strings": [eos_token] if eos_token else [],
        "recommended_sampling": recommended_sampling,
        "sampling_defaults": {
            "temperature": recommended_sampling.get("temperature", 0.6),
            "top_p": recommended_sampling.get("top_p", 0.95),
            "top_k": recommended_sampling.get("top_k", 20),
            "eos_token_id": eos_token_ids,
        },
        "chat_template": chat_template,
    }
    if can_cache:
        with _PROTOCOL_CACHE_LOCK:
            _PROTOCOL_INTROSPECTION_CACHE[cache_key] = copy.deepcopy(result)
    return result


# ---------------------------------------------------------------------------
# Thinking Trace & Multi-Turn Prompt Compilation (FR-3.3, FR-3.4, AC-6)
# ---------------------------------------------------------------------------

THINK_BLOCK_RE = re.compile(r"<think>[\s\S]*?</think>\s*", re.IGNORECASE)


def strip_prior_turn_thinking(text: Optional[str]) -> str:
    """
    Strips completed <think>...</think> blocks (or implicit leading reasoning before </think>)
    from prior assistant turns so reasoning traces do not bloat subsequent turn prompts (FR-3.4).
    """
    if not text:
        return ""
    cleaned = THINK_BLOCK_RE.sub("", text)
    if "</think>" in cleaned:
        cleaned = cleaned.split("</think>", 1)[-1]
    return cleaned.strip()


def split_thinking_and_content(
    raw_text: str,
    forces_think_prefix: bool = False,
) -> Tuple[Optional[str], str]:
    """
    Extracts `<think>...</think>` (or implicit leading thinking before `</think>` when the
    generation prompt already ended with `<think>\\n`) into `(reasoning_content, clean_content)`.
    """
    if not raw_text:
        return None, ""

    explicit_matches = re.findall(r"<think>([\s\S]*?)</think>", raw_text, flags=re.IGNORECASE)
    if explicit_matches:
        reasoning = "\n\n".join(m.strip() for m in explicit_matches if m.strip())
        remainder = THINK_BLOCK_RE.sub("", raw_text).strip()
        return (reasoning or None), remainder

    if "</think>" in raw_text:
        think_part, rest = raw_text.split("</think>", 1)
        think_part = re.sub(r"^\s*<think>\s*", "", think_part, flags=re.IGNORECASE).strip()
        return (think_part or None), rest.strip()

    if raw_text.lstrip().startswith("<think>"):
        # Unclosed <think> block (e.g. truncated output or streaming in-progress)
        think_part = re.sub(r"^\s*<think>\s*", "", raw_text.lstrip(), flags=re.IGNORECASE).strip()
        return (think_part or None), ""

    return None, raw_text


def _normalize_tool_arguments_dict(raw_args: Any) -> Dict[str, Any]:
    if isinstance(raw_args, dict):
        return raw_args
    if isinstance(raw_args, str):
        stripped = raw_args.strip()
        if not stripped:
            return {}
        try:
            parsed = json.loads(stripped)
            if isinstance(parsed, dict):
                return parsed
            return {"value": parsed}
        except Exception:
            return {"raw": raw_args}
    return {}


def compile_model_chat_messages(
    messages: List[Dict[str, Any]],
    tools: Optional[List[Dict[str, Any]]] = None,
    protocol_profile: Optional[Dict[str, Any]] = None,
    enable_thinking: Optional[bool] = None,
    *,
    protocol: Optional[Dict[str, Any]] = None,
    custom_sampling: Optional[Dict[str, Any]] = None,
    output_format: str = "openai_http",
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Compiles OpenAI-format multi-turn messages + tools into a normalized message list
    and request kwargs that render deterministically without Jinja crashes or dropped tool
    outputs across both Qwen3.5/3.6 ChatML and DeepSeek-R1-Distill-Qwen models (FR-3.3, AC-6).

    - `output_format="openai_http"` (default for vLLM / OpenAI HTTP servers): emits standard OpenAI
      `tool_calls[].function.arguments` as a JSON-encoded `str` and omits extra top-level `arguments`/`name`
      keys so Pydantic request validation never fails with `HTTP 422`.
    - `output_format="hf_jinja"`: emits `dict` `arguments` + top-level `arguments`/`name` for direct local
      HuggingFace Jinja `QWEN35_CHAT_TEMPLATE_JINJA` rendering (`tool_call.arguments|items`).
    """
    # Support positional caller passing `(messages, protocol_dict, tools=...)` as well as `(messages, tools_list, protocol_profile)`
    if (
        isinstance(tools, dict)
        and protocol_profile is None
        and protocol is None
        and ("template_family" in tools or "model_id" in tools or "hf_repo_id" in tools)
    ):
        protocol_profile = tools
        tools = None

    profile = protocol_profile or protocol or introspect_model_protocol("qwen-9b")
    family = profile.get("template_family", "qwen3_chatml")
    use_jinja_dict_args = str(output_format or "openai_http").strip().lower() == "hf_jinja"
    inject_tools_in_prompt = bool(profile.get("serialize_tools_in_system_prompt", False))
    tool_as_user_xml = bool(profile.get("serialize_tool_role_as_user_xml", False))

    normalized: List[Dict[str, Any]] = []
    total_msgs = len(messages)

    for idx, msg in enumerate(messages):
        role = str(msg.get("role", "user"))
        content = msg.get("content")
        is_prior_assistant = role == "assistant" and idx < total_msgs - 1

        if role == "assistant" and isinstance(content, str):
            content = strip_prior_turn_thinking(content) if is_prior_assistant else strip_prior_turn_thinking(content)
            # Also strip duplicate BOS tokens if accidentally included inside content
            bos_tok = profile.get("bos_token")
            if bos_tok and isinstance(bos_tok, str) and bos_tok in content:
                content = content.replace(bos_tok, "").strip()

        if role == "assistant" and msg.get("tool_calls"):
            raw_calls = msg.get("tool_calls") or []
            if family == "deepseek_r1_distill" or inject_tools_in_prompt:
                # Defect 2 Remediation: serialize assistant tool_calls directly into content
                # as <tool_call>\n{"name": ..., "arguments": ...}\n</tool_call> and omit raw tool_calls key.
                serialized_calls: List[str] = []
                for tc in raw_calls:
                    fn = tc.get("function") if isinstance(tc, dict) else None
                    fn = fn if isinstance(fn, dict) else {}
                    name = fn.get("name") or (tc.get("name") if isinstance(tc, dict) else None) or "unknown"
                    args_dict = _normalize_tool_arguments_dict(
                        fn.get("arguments", tc.get("arguments", {}) if isinstance(tc, dict) else {})
                    )
                    call_json = json.dumps({"name": name, "arguments": args_dict}, ensure_ascii=False)
                    serialized_calls.append(f"<tool_call>\n{call_json}\n</tool_call>")
                combined_content = "\n".join(filter(None, [content or "", *serialized_calls])).strip()
                normalized.append({"role": "assistant", "content": combined_content})
            else:
                norm_calls: List[Dict[str, Any]] = []
                for tc_idx, tc in enumerate(raw_calls):
                    tc_copy = dict(tc) if isinstance(tc, dict) else {}
                    fn_copy = dict(tc_copy.get("function") or {})
                    name = fn_copy.get("name") or tc_copy.get("name") or "unknown"
                    raw_args = fn_copy.get("arguments", tc_copy.get("arguments", {}))
                    args_dict = _normalize_tool_arguments_dict(raw_args)
                    call_id = str(tc_copy.get("id") or f"call_{idx}_{tc_idx}")
                    if use_jinja_dict_args:
                        fn_copy["name"] = name
                        fn_copy["arguments"] = args_dict
                        tc_copy["id"] = call_id
                        tc_copy["type"] = "function"
                        tc_copy["name"] = name
                        tc_copy["function"] = fn_copy
                        tc_copy["arguments"] = args_dict
                        norm_calls.append(tc_copy)
                    else:
                        if isinstance(raw_args, str):
                            try:
                                json.loads(raw_args)
                                args_json = raw_args
                            except Exception:
                                args_json = json.dumps(args_dict, ensure_ascii=False)
                        else:
                            args_json = json.dumps(args_dict, ensure_ascii=False)
                        norm_calls.append(
                            {
                                "id": call_id,
                                "type": "function",
                                "function": {
                                    "name": str(name),
                                    "arguments": args_json,
                                },
                            }
                        )
                normalized.append(
                    {
                        "role": "assistant",
                        "content": content or "",
                        "tool_calls": norm_calls,
                    }
                )
        elif role == "tool" and tool_as_user_xml:
            # Defect 3 Remediation for DeepSeek-R1-Distill: convert role=="tool" into role=="user"
            # wrapped in <tool_response>...</tool_response> (merging consecutive tool responses)
            # so ns.is_tool is False and `<｜Assistant｜><think>\n` is always emitted!
            tool_name = msg.get("name") or msg.get("tool_call_id") or ""
            header = f"[tool={tool_name}]\n" if tool_name else ""
            wrapped = f"<tool_response>\n{header}{content if content is not None else ''}\n</tool_response>"
            if (
                normalized
                and normalized[-1].get("role") == "user"
                and "<tool_response>" in str(normalized[-1].get("content", ""))
            ):
                normalized[-1]["content"] = f"{normalized[-1]['content']}\n{wrapped}"
            else:
                normalized.append({"role": "user", "content": wrapped})
        else:
            entry = dict(msg)
            clean_c = content if content is not None else ""
            bos_tok = profile.get("bos_token")
            if bos_tok and isinstance(bos_tok, str) and isinstance(clean_c, str) and bos_tok in clean_c:
                clean_c = clean_c.replace(bos_tok, "").strip()
            entry["content"] = clean_c
            if role == "assistant" and "reasoning_content" in entry and is_prior_assistant:
                entry.pop("reasoning_content", None)
            normalized.append(entry)

    # Consolidate multiple system messages into a single leading system message (and prepend
    # `### System Instructions` header on deepseek_r1_distill when multiple system blocks are merged)
    system_contents: List[str] = []
    non_system_msgs: List[Dict[str, Any]] = []
    for m in normalized:
        if m.get("role") == "system":
            c_txt = str(m.get("content") or "").strip()
            if c_txt:
                system_contents.append(c_txt)
        else:
            non_system_msgs.append(m)

    if system_contents:
        merged_sys = "\n\n".join(system_contents)
        if len(system_contents) > 1 and "### System Instructions" not in merged_sys:
            merged_sys = f"### System Instructions\n{merged_sys}"
        normalized = [{"role": "system", "content": merged_sys}, *non_system_msgs]
    else:
        normalized = non_system_msgs

    # Defect 1 Remediation for DeepSeek-R1-Distill: deterministically inject <tools> block into system prompt
    if tools and inject_tools_in_prompt:
        tools_json_lines = "\n".join(json.dumps(t, ensure_ascii=False) for t in tools)
        tool_prompt_block = (
            "\n\n# Tools\n\nYou may call one or more functions to assist with the user query.\n"
            "You are provided with function signatures within <tools></tools> XML tags:\n"
            f"<tools>\n{tools_json_lines}\n</tools>\n\n"
            "For each function call, return a json object with function name and arguments within <tool_call></tool_call> XML tags:\n"
            "<tool_call>\n{\"name\": <function-name>, \"arguments\": <args-json-object>}\n</tool_call>"
        )
        if normalized and normalized[0].get("role") == "system":
            if "<tools>" not in str(normalized[0].get("content", "")):
                normalized[0]["content"] = str(normalized[0].get("content", "")).rstrip() + tool_prompt_block
        else:
            normalized.insert(0, {"role": "system", "content": tool_prompt_block.strip()})

    # Fold system message if a template lacks system role support
    if not profile.get("supports_system_role", True) and normalized and normalized[0].get("role") == "system":
        sys_text = str(normalized.pop(0).get("content", "")).strip()
        if sys_text:
            if normalized and normalized[0].get("role") == "user":
                normalized[0]["content"] = f"{sys_text}\n\n{normalized[0].get('content', '')}"
            else:
                normalized.insert(0, {"role": "user", "content": sys_text})

    # Ensure Qwen3.5/3.6 Jinja invariant: at least one real user query (not purely <tool_response>) exists
    has_real_user_query = any(
        m.get("role") == "user"
        and not (
            str(m.get("content", "")).strip().startswith("<tool_response>")
            and str(m.get("content", "")).strip().endswith("</tool_response>")
        )
        for m in normalized
    )
    if not has_real_user_query and normalized:
        insert_idx = 1 if normalized[0].get("role") == "system" else 0
        normalized.insert(insert_idx, {"role": "user", "content": "Continue with the task."})

    # Build sampling & template kwargs envelope (strictly bounded by vocab_size, zero cross-vocab IDs)
    rec_sampling = profile.get("recommended_sampling") or {}
    raw_profile_stops = profile.get("eos_token_ids")
    vocab_bound = profile.get("vocab_size")
    resolved_stops: List[int] = []
    if isinstance(raw_profile_stops, list):
        for tid in raw_profile_stops:
            if isinstance(tid, int) and not isinstance(tid, bool) and tid >= 0:
                if not isinstance(vocab_bound, int) or vocab_bound <= 0 or tid < vocab_bound:
                    resolved_stops.append(tid)
    extra_kwargs: Dict[str, Any] = {
        "stop_token_ids": resolved_stops,
    }

    default_thinking = bool(
        profile.get("default_enable_thinking", family == "deepseek_r1_distill" or profile.get("forces_think_prefix", False))
    )
    effective_thinking = default_thinking if enable_thinking is None else bool(enable_thinking)

    if profile.get("forces_think_prefix") or family == "deepseek_r1_distill":
        if enable_thinking is not None:
            extra_kwargs["chat_template_kwargs"] = {"enable_thinking": effective_thinking}
        # Never force greedy temperature=0.0 on DeepSeek-R1-Distill when <think> is active
        temp = float(rec_sampling.get("temperature", 0.6))
        if temp <= 0.0:
            temp = 0.6
        extra_kwargs["temperature"] = temp
        extra_kwargs["top_p"] = float(rec_sampling.get("top_p", 0.95))
        extra_kwargs["do_sample"] = True
        extra_kwargs["max_tokens"] = int(rec_sampling.get("max_tokens", 8192))
    elif profile.get("supports_enable_thinking_kwarg") or enable_thinking is not None:
        extra_kwargs["chat_template_kwargs"] = {"enable_thinking": effective_thinking}
        if effective_thinking:
            think_cfg = rec_sampling.get("thinking") or rec_sampling
            extra_kwargs["temperature"] = float(think_cfg.get("temperature", 0.6))
            extra_kwargs["top_p"] = float(think_cfg.get("top_p", 0.95))
            extra_kwargs["top_k"] = int(think_cfg.get("top_k", 20))
            extra_kwargs["do_sample"] = True
        else:
            non_think_cfg = rec_sampling.get("non_thinking") or {}
            extra_kwargs["temperature"] = float(non_think_cfg.get("temperature", 0.0))
            extra_kwargs["top_p"] = float(non_think_cfg.get("top_p", 1.0))
            extra_kwargs["do_sample"] = False

    if isinstance(custom_sampling, dict) and custom_sampling:
        for k, v in custom_sampling.items():
            if v is not None:
                extra_kwargs[k] = v

    return normalized, extra_kwargs


# ---------------------------------------------------------------------------
# Universal 4-Format Tool-Call Response Parser (FR-3.3, FR-4.4, AC-6)
# ---------------------------------------------------------------------------

QWEN_XML_TOOL_RE = re.compile(
    r"<tool_call>\s*<function=([^>\n]+)>\s*([\s\S]*?)\s*</function>\s*</tool_call>",
    re.IGNORECASE,
)
QWEN_XML_PARAM_RE = re.compile(
    r"<parameter=([^>\n]+)>\n?([\s\S]*?)\n?</parameter>",
    re.IGNORECASE,
)
JSON_TOOL_TAG_RE = re.compile(
    r"<tool_call>\s*(\{[\s\S]*?\})\s*</tool_call>",
    re.IGNORECASE,
)
DEEPSEEK_TOOL_CALL_RE = re.compile(
    r"<｜tool▁call▁begin｜>(?:function<｜tool▁sep｜>)?([^\n<]+)\n(?:```(?:json)?\n)?([\s\S]*?)(?:\n```)?<｜tool▁call▁end｜>"
)
DEEPSEEK_TOOL_WRAPPER_RE = re.compile(r"</?｜tool▁calls▁(?:begin|end)｜>")
FENCED_TOOL_BLOCK_RE = re.compile(
    r"```(?:tool_call|json)\s*\n(\{\s*\"name\"\s*:\s*\"[^\"]+\"\s*,\s*\"arguments\"\s*:[\s\S]*?\})\s*\n```",
    re.IGNORECASE,
)


def _coerce_xml_param_value(raw_val: str) -> Any:
    trimmed = raw_val.strip()
    if not trimmed:
        return ""
    if trimmed in ("true", "false", "null") or (
        (trimmed[0] in "[{\"" or trimmed[0].isdigit() or (trimmed[0] == "-" and len(trimmed) > 1 and trimmed[1].isdigit()))
    ):
        try:
            return json.loads(trimmed)
        except Exception:
            pass
    return raw_val.strip("\n")


def parse_universal_tool_calls(
    text: str,
    openai_tool_calls: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Parses tool calls across all 4 model output syntaxes into canonical dictionaries:
      {
        "id": "call_...",
        "type": "function",
        "name": "<fn_name>",
        "arguments": {...},
        "raw_arguments": "<json_str>",
        "function": {"name": "<fn_name>", "arguments": "<json_str>"},
        "malformed_error": Optional[str],
      }
    Returns (cleaned_text_without_tool_tags_or_think, normalized_tool_calls).
    """
    _, cleaned = split_thinking_and_content(text or "")
    parsed_calls: List[Dict[str, Any]] = []

    def _build_entry(
        name: str,
        args_dict: Dict[str, Any],
        call_id: Optional[str] = None,
        malformed_error: Optional[str] = None,
    ) -> Dict[str, Any]:
        cid = call_id or f"call_{uuid.uuid4().hex[:8]}_{len(parsed_calls)}"
        raw_json = json.dumps(args_dict, ensure_ascii=False)
        return {
            "id": cid,
            "type": "function",
            "name": name,
            "arguments": args_dict,
            "raw_arguments": raw_json,
            "function": {
                "name": name,
                "arguments": raw_json,
            },
            "malformed_error": malformed_error,
        }

    # Format 1: OpenAI native tool_calls array
    if openai_tool_calls:
        for tc in openai_tool_calls:
            if not isinstance(tc, dict):
                continue
            fn = tc.get("function") if isinstance(tc.get("function"), dict) else {}
            name = str(fn.get("name") or tc.get("name") or "").strip()
            if not name:
                continue
            raw_args = fn.get("arguments", tc.get("arguments", {}))
            malformed: Optional[str] = None
            if isinstance(raw_args, dict):
                args_dict = raw_args
            elif isinstance(raw_args, str):
                try:
                    loaded = json.loads(raw_args) if raw_args.strip() else {}
                    args_dict = loaded if isinstance(loaded, dict) else {"value": loaded}
                except Exception as exc:
                    args_dict = {"raw": raw_args}
                    malformed = f"Malformed JSON in tool arguments for '{name}': {exc}"
            else:
                args_dict = {}
            parsed_calls.append(_build_entry(name, args_dict, call_id=tc.get("id"), malformed_error=malformed))

    # Format 2: Qwen3.5 / Qwen3.6 native XML `<tool_call><function=NAME><parameter=KEY>VAL</parameter></function></tool_call>`
    def _replace_qwen_xml(match: re.Match[str]) -> str:
        fn_name = match.group(1).strip()
        body = match.group(2)
        args_dict: Dict[str, Any] = {}
        for p_match in QWEN_XML_PARAM_RE.finditer(body):
            p_key = p_match.group(1).strip()
            p_val = _coerce_xml_param_value(p_match.group(2))
            args_dict[p_key] = p_val
        parsed_calls.append(_build_entry(fn_name, args_dict))
        return ""

    cleaned = QWEN_XML_TOOL_RE.sub(_replace_qwen_xml, cleaned)

    # Format 3: Qwen / Hermes / R1 prompt-injected JSON `<tool_call>{"name": ..., "arguments": ...}</tool_call>`
    def _replace_json_tag(match: re.Match[str]) -> str:
        raw_json = match.group(1).strip()
        try:
            payload = json.loads(raw_json)
            if isinstance(payload, dict) and payload.get("name"):
                name = str(payload["name"]).strip()
                raw_args = payload.get("arguments", payload.get("parameters", {}))
                args_dict = _normalize_tool_arguments_dict(raw_args)
                parsed_calls.append(_build_entry(name, args_dict))
                return ""
        except Exception as exc:
            name_m = re.search(r'"name"\s*:\s*"([^"]+)"', raw_json)
            fn_name = name_m.group(1) if name_m else "malformed_tool_call"
            parsed_calls.append(
                _build_entry(
                    fn_name,
                    {"raw": raw_json},
                    malformed_error=f"Malformed JSON inside <tool_call>: {exc}",
                )
            )
            return ""
        return match.group(0)

    cleaned = JSON_TOOL_TAG_RE.sub(_replace_json_tag, cleaned)

    # Format 4A: DeepSeek native `<｜tool▁call▁begin｜>function<｜tool▁sep｜>NAME\n```json\n{...}\n```<｜tool▁call▁end｜>`
    def _replace_deepseek_tag(match: re.Match[str]) -> str:
        fn_name = match.group(1).strip()
        raw_args = match.group(2).strip()
        try:
            loaded = json.loads(raw_args) if raw_args else {}
            args_dict = loaded if isinstance(loaded, dict) else {"value": loaded}
            parsed_calls.append(_build_entry(fn_name, args_dict))
        except Exception as exc:
            parsed_calls.append(
                _build_entry(
                    fn_name,
                    {"raw": raw_args},
                    malformed_error=f"Malformed JSON in DeepSeek tool call '{fn_name}': {exc}",
                )
            )
        return ""

    cleaned = DEEPSEEK_TOOL_CALL_RE.sub(_replace_deepseek_tag, cleaned)
    cleaned = DEEPSEEK_TOOL_WRAPPER_RE.sub("", cleaned)

    # Format 4B: Fenced ```tool_call / ```json blocks with {"name": ..., "arguments": ...}
    if not parsed_calls:
        def _replace_fenced(match: re.Match[str]) -> str:
            raw_json = match.group(1).strip()
            try:
                payload = json.loads(raw_json)
                if isinstance(payload, dict) and payload.get("name") and "arguments" in payload:
                    name = str(payload["name"]).strip()
                    args_dict = _normalize_tool_arguments_dict(payload.get("arguments"))
                    parsed_calls.append(_build_entry(name, args_dict))
                    return ""
            except Exception:
                pass
            return match.group(0)

        cleaned = FENCED_TOOL_BLOCK_RE.sub(_replace_fenced, cleaned)

    return cleaned.strip(), parsed_calls


# ---------------------------------------------------------------------------
# Context Window Compaction at 80% Watermark (FR-3.4)
# ---------------------------------------------------------------------------

def _estimate_message_tokens(msg: Dict[str, Any]) -> int:
    content = str(msg.get("content") or "")
    reasoning = str(msg.get("reasoning_content") or "")
    tool_calls = msg.get("tool_calls")
    tc_chars = len(json.dumps(tool_calls, ensure_ascii=False)) if tool_calls else 0
    return max(1, (len(content) + len(reasoning) + tc_chars) // 4 + 4)


def estimate_messages_tokens(
    messages: List[Dict[str, Any]],
    tools: Optional[List[Dict[str, Any]]] = None,
) -> int:
    """Estimates total token count across a conversation message array and optional tools schema."""
    total = sum(_estimate_message_tokens(m) for m in (messages or []) if isinstance(m, dict))
    if tools:
        try:
            total += max(1, len(json.dumps(tools, ensure_ascii=False)) // 4)
        except Exception:
            pass
    return total


def compact_conversation_messages(
    messages: List[Dict[str, Any]],
    max_model_len: int = 16384,
    threshold_ratio: float = 0.80,
    keep_recent_turns: int = 6,
) -> List[Dict[str, Any]]:
    """
    1. Strips completed <think>...</think> blocks from all prior assistant messages.
    2. When estimated prompt tokens exceed `threshold_ratio * max_model_len` (default 80%),
       deterministically compacts older tool outputs and intermediate assistant turns while
       preserving the system prompt (Zero-Turn Workspace Compass) and the most recent turns (FR-3.4).
    """
    if not messages:
        return []

    budget_tokens = max(512, int(max_model_len * threshold_ratio))
    compacted: List[Dict[str, Any]] = []
    last_idx = len(messages) - 1

    for idx, msg in enumerate(messages):
        m_copy = copy.deepcopy(msg)
        if m_copy.get("role") == "assistant" and isinstance(m_copy.get("content"), str) and idx < last_idx:
            m_copy["content"] = strip_prior_turn_thinking(m_copy["content"])
            m_copy.pop("reasoning_content", None)
        compacted.append(m_copy)

    def _total_tokens(msgs: List[Dict[str, Any]]) -> int:
        return sum(_estimate_message_tokens(m) for m in msgs)

    if _total_tokens(compacted) <= budget_tokens:
        return compacted

    # Pass 1: Truncate older tool outputs (preserving the last `keep_recent_turns` messages intact)
    protected_tail = min(max(1, int(keep_recent_turns)), len(compacted))
    cutoff_idx = max(1, len(compacted) - protected_tail)

    for idx in range(1, cutoff_idx):
        if _total_tokens(compacted) <= budget_tokens:
            break
        role = compacted[idx].get("role")
        content = str(compacted[idx].get("content") or "")
        is_tool_msg = role == "tool" or (role == "user" and "<tool_response>" in content)
        if is_tool_msg and len(content) > 320:
            head = content[:180].rstrip()
            tail = content[-80:].lstrip()
            compacted[idx]["content"] = (
                f"{head}\n...[COMPACTED {len(content)} CHARS OF HISTORICAL TOOL OUTPUT FOR CONTEXT BUDGET]...\n{tail}"
            )

    # Pass 2: Truncate older verbose assistant/user messages if still above budget
    for idx in range(1, cutoff_idx):
        if _total_tokens(compacted) <= budget_tokens:
            break
        content = str(compacted[idx].get("content") or "")
        if len(content) > 400:
            compacted[idx]["content"] = (
                content[:240].rstrip()
                + f"\n...[COMPACTED {len(content)} CHARS OF HISTORICAL TURN]..."
            )

    # Pass 3: Summarize oldest middle turns into a compact summary message if still over budget
    if _total_tokens(compacted) > budget_tokens and len(compacted) > protected_tail + 1:
        has_system = compacted[0].get("role") == "system"
        head_msgs = [compacted[0]] if has_system else []
        start_mid = 1 if has_system else 0
        tail_keep = compacted[-protected_tail:]
        middle_msgs = compacted[start_mid:-protected_tail]
        summary_lines = [
            f"[COMPACTED HISTORY SUMMARY ({len(middle_msgs)} earlier turns compacted at 80% of {max_model_len} window)]"
        ]
        for m in middle_msgs[:8]:
            r = m.get("role", "user")
            snippet = str(m.get("content") or "").replace("\n", " ")[:80]
            summary_lines.append(f"- {r}: {snippet}")
        summary_msg = {"role": "user", "content": "\n".join(summary_lines)}
        compacted = head_msgs + [summary_msg] + tail_keep

    return compacted
